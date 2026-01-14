import sqlite3
import threading
from datetime import datetime


class DBManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.lock = threading.Lock()
        self.conn = self._connect()
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA temp_store=MEMORY;")
            cur.execute("PRAGMA busy_timeout=30000;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS proxies (
                    ip TEXT PRIMARY KEY,
                    port INTEGER,
                    score INTEGER,
                    country TEXT,
                    sessions INTEGER,
                    operator TEXT,
                    ovpn_config TEXT,
                    fail_count INTEGER DEFAULT 0,
                    last_fail_at TEXT,
                    status INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS manual_nodes (
                    ip TEXT PRIMARY KEY,
                    port INTEGER,
                    score INTEGER,
                    country TEXT,
                    sessions INTEGER,
                    operator TEXT,
                    ovpn_config TEXT,
                    fail_count INTEGER DEFAULT 0,
                    last_fail_at TEXT,
                    status INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ha_policy (
                    id INTEGER PRIMARY KEY,
                    strategy TEXT NOT NULL
                )
                """
            )
            cur.execute(
                "INSERT OR IGNORE INTO ha_policy (id, strategy) VALUES (1, 'auto_first');"
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS standby_policy (
                    id INTEGER PRIMARY KEY,
                    region TEXT,
                    session_order TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO standby_policy (id, region, session_order)
                VALUES (1, '', 'asc')
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_proxies_status ON proxies(status);")
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_proxies_created_at ON proxies(created_at);"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_manual_status ON manual_nodes(status);"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_manual_created_at ON manual_nodes(created_at);"
            )
            self._ensure_columns(
                cur,
                "proxies",
                {
                    "country": "TEXT",
                    "sessions": "INTEGER",
                },
            )
            self._ensure_columns(
                cur,
                "manual_nodes",
                {
                    "country": "TEXT",
                    "sessions": "INTEGER",
                },
            )
            self.conn.commit()

    def _ensure_columns(self, cur, table: str, columns):
        cur.execute(f"PRAGMA table_info({table});")
        existing = {row[1] for row in cur.fetchall()}
        for name, col_type in columns.items():
            if name not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {col_type};")

    def replace_proxies(self, proxies):
        deduped = []
        seen = set()
        for proxy in proxies:
            ip = proxy["ip"]
            if ip in seen:
                continue
            seen.add(ip)
            deduped.append(proxy)
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM proxies;")
            cur.executemany(
                """
                INSERT INTO proxies (
                    ip, port, score, country, sessions, operator, ovpn_config, fail_count, last_fail_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL, 1)
                """,
                [
                    (
                        p["ip"],
                        p["port"],
                        p["score"],
                        p.get("country"),
                        p.get("sessions"),
                        p["operator"],
                        p["ovpn_config"],
                    )
                    for p in deduped
                ],
            )
            self.conn.commit()

    def get_best_candidate(self, exclude_ip=None):
        with self.lock:
            cur = self.conn.cursor()
            strategy = self._get_strategy(cur)
            region, session_order = self._get_standby_policy(cur)
            candidate = None
            if strategy == "manual_first":
                candidate = self._select_candidate(
                    cur, "manual_nodes", exclude_ip, region, session_order
                )
                if not candidate:
                    candidate = self._select_candidate(
                        cur, "proxies", exclude_ip, region, session_order
                    )
            elif strategy == "mixed":
                candidate = self._select_mixed(cur, exclude_ip, region, session_order)
            else:
                candidate = self._select_candidate(
                    cur, "proxies", exclude_ip, region, session_order
                )
                if not candidate:
                    candidate = self._select_candidate(
                        cur, "manual_nodes", exclude_ip, region, session_order
                    )
            return candidate

    def _get_strategy(self, cur) -> str:
        cur.execute("SELECT strategy FROM ha_policy WHERE id = 1;")
        row = cur.fetchone()
        if not row:
            return "auto_first"
        return row[0] or "auto_first"

    def _get_standby_policy(self, cur):
        cur.execute("SELECT region, session_order FROM standby_policy WHERE id = 1;")
        row = cur.fetchone()
        if not row:
            return "", "asc"
        region = row[0] or ""
        order = row[1] or "asc"
        return region, order

    def _select_candidate(self, cur, table: str, exclude_ip, region: str, order: str):
        direction = "DESC" if order == "desc" else "ASC"
        session_expr = (
            "COALESCE(sessions, -1)" if direction == "DESC" else "COALESCE(sessions, 999999)"
        )
        where = "fail_count < 5 AND status = 1"
        params = []
        if region:
            where += " AND country = ?"
            params.append(region)
        if exclude_ip:
            where += " AND ip != ?"
            params.append(exclude_ip)
        cur.execute(
            f"""
            SELECT ip, port, score, country, sessions, operator, ovpn_config, fail_count, last_fail_at, status
            FROM {table}
            WHERE {where}
            ORDER BY {session_expr} {direction}, score DESC
            LIMIT 1
            """,
            params,
        )
        row = cur.fetchone()
        if row:
            return dict(row)
        if region:
            return self._select_candidate(cur, table, exclude_ip, "", order)
        return None

    def _select_mixed(self, cur, exclude_ip, region: str, order: str):
        direction = "DESC" if order == "desc" else "ASC"
        session_expr = (
            "COALESCE(sessions, -1)" if direction == "DESC" else "COALESCE(sessions, 999999)"
        )
        params = ()
        extra = ""
        region_filter = ""
        if exclude_ip:
            extra = "AND ip != ?"
            params = (exclude_ip,)
        if region:
            region_filter = "AND country = ?"
            params = params + (region,)
        cur.execute(
            f"""
            SELECT ip, port, score, country, sessions, operator, ovpn_config, fail_count, last_fail_at, status
            FROM (
                SELECT ip, port, score, country, sessions, operator, ovpn_config, fail_count, last_fail_at, status, 0 AS source_rank
                FROM manual_nodes
                UNION ALL
                SELECT ip, port, score, country, sessions, operator, ovpn_config, fail_count, last_fail_at, status, 1 AS source_rank
                FROM proxies
            )
            WHERE fail_count < 5 AND status = 1 {extra} {region_filter}
            ORDER BY {session_expr} {direction}, score DESC, source_rank ASC
            LIMIT 1
            """,
            params,
        )
        row = cur.fetchone()
        if row:
            return dict(row)
        if region:
            return self._select_mixed(cur, exclude_ip, "", order)
        return None

    def mark_fail(self, ip: str):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                UPDATE proxies
                SET fail_count = fail_count + 1,
                    last_fail_at = ?,
                    status = 0
                WHERE ip = ?
                """,
                (datetime.utcnow().isoformat(), ip),
            )
            if cur.rowcount == 0:
                cur.execute(
                    """
                    UPDATE manual_nodes
                    SET fail_count = fail_count + 1,
                        last_fail_at = ?,
                        status = 0
                    WHERE ip = ?
                    """,
                    (datetime.utcnow().isoformat(), ip),
                )
            self.conn.commit()
