import sqlite3
import threading
from datetime import datetime


ALLOWED_NODE_TABLES = {"all_nodes", "enabled_nodes", "backup_nodes"}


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
                    session_order TEXT NOT NULL,
                    exclude_official INTEGER DEFAULT 0
                )
                """
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO standby_policy (id, region, session_order, exclude_official)
                VALUES (1, '', 'asc', 0)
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
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_all_nodes_country ON all_nodes(country);"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_enabled_nodes_country ON enabled_nodes(country);"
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
            self._ensure_columns(
                cur,
                "standby_policy",
                {
                    "exclude_official": "INTEGER",
                },
            )
            self.conn.commit()

    def _ensure_columns(self, cur, table: str, columns):
        cur.execute(f"PRAGMA table_info({table});")
        existing = {row[1] for row in cur.fetchall()}
        for name, col_type in columns.items():
            if name not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {col_type};")

    def replace_all_nodes(self, nodes):
        if not nodes:
            raise RuntimeError("No nodes provided for ALL_NODES")
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM all_nodes;")
            cur.executemany(
                """
                INSERT OR REPLACE INTO all_nodes (
                    node_key, ip, port, score, country, sessions, operator, ovpn_config, raw_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        n["node_key"],
                        n.get("ip"),
                        n.get("port"),
                        n.get("score"),
                        n.get("country"),
                        n.get("sessions"),
                        n.get("operator"),
                        n.get("ovpn_config"),
                        n.get("raw_json"),
                        datetime.utcnow().isoformat(),
                    )
                    for n in nodes
                ],
            )
            self.conn.commit()

    def replace_enabled_nodes(self, nodes):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM enabled_nodes;")
            cur.executemany(
                """
                INSERT OR REPLACE INTO enabled_nodes (
                    node_key, ip, port, score, country, sessions, operator, ovpn_config, checked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        n["node_key"],
                        n.get("ip"),
                        n.get("port"),
                        n.get("score"),
                        n.get("country"),
                        n.get("sessions"),
                        n.get("operator"),
                        n.get("ovpn_config"),
                        datetime.utcnow().isoformat(),
                    )
                    for n in nodes
                ],
            )
            self.conn.commit()

    def list_all_nodes(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT node_key, ip, port, score, country, sessions, operator, ovpn_config, raw_json, updated_at
                FROM all_nodes
                """
            )
            return [dict(row) for row in cur.fetchall()]

    def list_enabled_nodes(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT node_key, ip, port, score, country, sessions, operator, ovpn_config, checked_at
                FROM enabled_nodes
                """
            )
            return [dict(row) for row in cur.fetchall()]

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
                        n["slot"],
                        n.get("node_key"),
                        n.get("ip"),
                        n.get("port"),
                        n.get("score"),
                        n.get("country"),
                        n.get("sessions"),
                        n.get("operator"),
                        n.get("ovpn_config"),
                        datetime.utcnow().isoformat(),
                    )
                    for n in nodes
                ],
            )
            self.conn.commit()

    def get_current_node(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT slot, node_key, ip, port, score, country, sessions, operator, ovpn_config
                FROM backup_nodes
                WHERE slot = 0
                """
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

    def remove_backup_node(self, node_key: str):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM backup_nodes WHERE node_key = ?", (node_key,))
            self.conn.commit()

    def get_standby_policy(self):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT region, session_order, exclude_official FROM standby_policy WHERE id = 1;"
            )
            row = cur.fetchone()
            if not row:
                return {"region": "", "session_order": "asc", "exclude_official": False}
            return {
                "region": row[0] or "",
                "session_order": row[1] or "asc",
                "exclude_official": bool(row[2] or 0),
            }

    def list_regions_enabled(self):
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

    def remove_enabled_node(self, node_key: str):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM enabled_nodes WHERE node_key = ?", (node_key,))
            self.conn.commit()
