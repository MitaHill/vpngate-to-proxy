import sqlite3
import threading
from datetime import datetime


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

    def list_nodes(self, source: str):
        with self.lock:
            cur = self.conn.cursor()
            if source == "manual":
                cur.execute(
                    """
                    SELECT ip, port, score, country, sessions, operator, fail_count, status, created_at, 'manual' AS source
                    FROM manual_nodes
                    ORDER BY sessions ASC, score DESC
                    """
                )
            elif source == "auto":
                cur.execute(
                    """
                    SELECT ip, port, score, country, sessions, operator, fail_count, status, created_at, 'auto' AS source
                    FROM proxies
                    ORDER BY sessions ASC, score DESC
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT ip, port, score, country, sessions, operator, fail_count, status, created_at, 'manual' AS source
                    FROM manual_nodes
                    UNION ALL
                    SELECT ip, port, score, country, sessions, operator, fail_count, status, created_at, 'auto' AS source
                    FROM proxies
                    ORDER BY sessions ASC, score DESC
                    """
                )
            return [dict(row) for row in cur.fetchall()]

    def list_regions(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT DISTINCT country FROM (
                    SELECT country FROM proxies WHERE country IS NOT NULL AND country != ''
                    UNION ALL
                    SELECT country FROM manual_nodes WHERE country IS NOT NULL AND country != ''
                )
                ORDER BY country ASC
                """
            )
            return [row[0] for row in cur.fetchall()]

    def add_manual_node(self, node):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT OR REPLACE INTO manual_nodes (
                    ip, port, score, country, sessions, operator, ovpn_config,
                    fail_count, last_fail_at, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL, 1, ?)
                """,
                (
                    node["ip"],
                    node["port"],
                    node.get("score"),
                    node.get("country"),
                    node.get("sessions"),
                    node.get("operator", "manual"),
                    node["ovpn_config"],
                    datetime.utcnow().isoformat(),
                ),
            )
            self.conn.commit()

    def delete_manual_node(self, ip: str):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM manual_nodes WHERE ip = ?", (ip,))
            self.conn.commit()

    def get_policy(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT strategy FROM ha_policy WHERE id = 1")
            row = cur.fetchone()
            return row[0] if row else "auto_first"

    def set_policy(self, strategy: str):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE ha_policy SET strategy = ? WHERE id = 1",
                (strategy,),
            )
            self.conn.commit()

    def get_standby_policy(self) -> dict:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT region, session_order FROM standby_policy WHERE id = 1")
            row = cur.fetchone()
            if not row:
                return {"region": "", "session_order": "asc"}
            return {"region": row[0] or "", "session_order": row[1] or "asc"}

    def set_standby_policy(self, region: str, session_order: str) -> None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE standby_policy SET region = ?, session_order = ? WHERE id = 1",
                (region, session_order),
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

    def get_node_with_config(self, ip: str):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT ip, port, score, country, sessions, operator, ovpn_config, fail_count, status, 'auto' AS source
                FROM proxies
                WHERE ip = ?
                """,
                (ip,),
            )
            row = cur.fetchone()
            if row:
                return dict(row)
            cur.execute(
                """
                SELECT ip, port, score, country, sessions, operator, ovpn_config, fail_count, status, 'manual' AS source
                FROM manual_nodes
                WHERE ip = ?
                """,
                (ip,),
            )
            row = cur.fetchone()
            return dict(row) if row else None
