import sqlite3
import threading
from datetime import datetime


ALLOWED_NODE_TABLES = {"all_nodes", "enabled_nodes", "backup_nodes"}


class WebDB:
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
                CREATE TABLE IF NOT EXISTS all_nodes (
                    node_key TEXT PRIMARY KEY,
                    ip TEXT,
                    port INTEGER,
                    score INTEGER,
                    country TEXT,
                    sessions INTEGER,
                    operator TEXT,
                    ovpn_config TEXT,
                    raw_json TEXT,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS enabled_nodes (
                    node_key TEXT PRIMARY KEY,
                    ip TEXT,
                    port INTEGER,
                    score INTEGER,
                    country TEXT,
                    sessions INTEGER,
                    operator TEXT,
                    ovpn_config TEXT,
                    checked_at TEXT
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS backup_nodes (
                    slot INTEGER PRIMARY KEY,
                    node_key TEXT,
                    ip TEXT,
                    port INTEGER,
                    score INTEGER,
                    country TEXT,
                    sessions INTEGER,
                    operator TEXT,
                    ovpn_config TEXT,
                    updated_at TEXT
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS standby_policy (
                    id INTEGER PRIMARY KEY,
                    region TEXT,
                    session_order TEXT NOT NULL,
                    exclude_official INTEGER DEFAULT 0
                )
                """
            )
            cur.execute("PRAGMA table_info(standby_policy);")
            existing = {row[1] for row in cur.fetchall()}
            if "exclude_official" not in existing:
                cur.execute(
                    "ALTER TABLE standby_policy ADD COLUMN exclude_official INTEGER DEFAULT 0;"
                )
            cur.execute(
                """
                INSERT OR IGNORE INTO standby_policy (id, region, session_order, exclude_official)
                VALUES (1, '', 'asc', 0)
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ss_settings (
                    id INTEGER PRIMARY KEY,
                    cipher TEXT NOT NULL,
                    password TEXT NOT NULL,
                    port INTEGER NOT NULL
                )
                """
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO ss_settings (id, cipher, password, port)
                VALUES (1, 'chacha20-ietf-poly1305', 'vpngate', 8388)
                """
            )
            self.conn.commit()

    def list_all_nodes(self, limit: int | None = None):
        with self.lock:
            cur = self.conn.cursor()
            sql = """
                SELECT a.node_key, a.ip, a.port, a.score, a.country, a.sessions, a.operator, a.ovpn_config, a.updated_at,
                       CASE WHEN e.node_key IS NULL THEN 0 ELSE 1 END AS enabled
                FROM all_nodes a
                LEFT JOIN enabled_nodes e ON a.node_key = e.node_key
            """
            if limit is not None:
                sql += " LIMIT ?"
                cur.execute(sql, (limit,))
            else:
                cur.execute(sql)
            return [dict(row) for row in cur.fetchall()]

    def count_all_nodes(self) -> int:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT COUNT(1) FROM all_nodes")
            return cur.fetchone()[0]

    def list_enabled_nodes(self, limit: int | None = None):
        with self.lock:
            cur = self.conn.cursor()
            sql = """
                SELECT node_key, ip, port, score, country, sessions, operator, ovpn_config, checked_at, 1 AS enabled
                FROM enabled_nodes
            """
            if limit is not None:
                sql += " LIMIT ?"
                cur.execute(sql, (limit,))
            else:
                cur.execute(sql)
            return [dict(row) for row in cur.fetchall()]

    def count_enabled_nodes(self) -> int:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT COUNT(1) FROM enabled_nodes")
            return cur.fetchone()[0]

    def list_backup_nodes(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT slot, node_key, ip, port, score, country, sessions, operator, ovpn_config, updated_at
                FROM backup_nodes
                ORDER BY slot ASC
                """
            )
            return [dict(row) for row in cur.fetchall()]

    def replace_backup_nodes(self, nodes):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM backup_nodes;")
            cur.executemany(
                """
                INSERT INTO backup_nodes (
                    slot, node_key, ip, port, score, country, sessions, operator, ovpn_config, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        node["slot"],
                        node.get("node_key"),
                        node.get("ip"),
                        node.get("port"),
                        node.get("score"),
                        node.get("country"),
                        node.get("sessions"),
                        node.get("operator"),
                        node.get("ovpn_config"),
                        datetime.utcnow().isoformat(),
                    )
                    for node in nodes
                ],
            )
            self.conn.commit()

    def get_current_node(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT slot, node_key, ip, port, score, country, sessions, operator, ovpn_config, updated_at
                FROM backup_nodes
                WHERE slot = 0
                """
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def update_backup_order(self, ordered_keys):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT node_key, ip, port, score, country, sessions, operator, ovpn_config FROM backup_nodes WHERE slot != 0"
            )
            rows = [dict(row) for row in cur.fetchall()]
            row_map = {row["node_key"]: row for row in rows if row.get("node_key")}
            new_rows = []
            for slot, key in enumerate(ordered_keys, start=1):
                if slot > 10:
                    break
                if key in row_map:
                    row = row_map[key]
                    row["slot"] = slot
                    new_rows.append(row)
            cur.execute("DELETE FROM backup_nodes WHERE slot != 0")
            cur.executemany(
                """
                INSERT INTO backup_nodes (
                    slot, node_key, ip, port, score, country, sessions, operator, ovpn_config, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row["slot"],
                        row["node_key"],
                        row.get("ip"),
                        row.get("port"),
                        row.get("score"),
                        row.get("country"),
                        row.get("sessions"),
                        row.get("operator"),
                        row.get("ovpn_config"),
                        datetime.utcnow().isoformat(),
                    )
                    for row in new_rows
                ],
            )
            self.conn.commit()

    def get_standby_policy(self) -> dict:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT region, session_order, exclude_official FROM standby_policy WHERE id = 1"
            )
            row = cur.fetchone()
            if not row:
                return {
                    "region": "",
                    "session_order": "asc",
                    "exclude_official": False,
                }
            return {
                "region": row[0] or "",
                "session_order": row[1] or "asc",
                "exclude_official": bool(row[2] or 0),
            }

    def set_standby_policy(self, region: str, session_order: str, exclude_official: bool) -> None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE standby_policy SET region = ?, session_order = ?, exclude_official = ? WHERE id = 1",
                (region, session_order, 1 if exclude_official else 0),
            )
            self.conn.commit()

    def get_ss_settings(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT cipher, password, port FROM ss_settings WHERE id = 1")
            row = cur.fetchone()
            if not row:
                return {"cipher": "", "password": "", "port": 0}
            return {"cipher": row[0], "password": row[1], "port": row[2]}

    def set_ss_settings(self, cipher: str, password: str, port: int):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE ss_settings SET cipher = ?, password = ?, port = ? WHERE id = 1",
                (cipher, password, port),
            )
            self.conn.commit()

    def get_node_by_key(self, table: str, node_key: str):
        if table not in ALLOWED_NODE_TABLES:
            raise ValueError(f"Unsupported table: {table}")
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                f"""
                SELECT node_key, ip, port, score, country, sessions, operator, ovpn_config
                FROM {table}
                WHERE node_key = ?
                """,
                (node_key,),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def set_current_node(self, node):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT OR REPLACE INTO backup_nodes (
                    slot, node_key, ip, port, score, country, sessions, operator, ovpn_config, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    0,
                    node.get("node_key"),
                    node.get("ip"),
                    node.get("port"),
                    node.get("score"),
                    node.get("country"),
                    node.get("sessions"),
                    node.get("operator"),
                    node.get("ovpn_config"),
                    datetime.utcnow().isoformat(),
                ),
            )
            self.conn.commit()

    def list_regions(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT DISTINCT country FROM enabled_nodes
                WHERE country IS NOT NULL AND country != ''
                ORDER BY country ASC
                """
            )
            return [row[0] for row in cur.fetchall()]
