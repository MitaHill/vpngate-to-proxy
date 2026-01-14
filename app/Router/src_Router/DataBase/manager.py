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
                    operator TEXT,
                    ovpn_config TEXT,
                    fail_count INTEGER DEFAULT 0,
                    last_fail_at TEXT,
                    status INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_proxies_status ON proxies(status);")
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_proxies_created_at ON proxies(created_at);"
            )
            self.conn.commit()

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
                    ip, port, score, operator, ovpn_config, fail_count, last_fail_at, status
                ) VALUES (?, ?, ?, ?, ?, 0, NULL, 1)
                """,
                [
                    (
                        p["ip"],
                        p["port"],
                        p["score"],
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
            if exclude_ip:
                cur.execute(
                    """
                    SELECT ip, port, score, operator, ovpn_config, fail_count, last_fail_at, status
                    FROM proxies
                    WHERE fail_count < 5 AND status = 1 AND ip != ?
                    ORDER BY score DESC
                    LIMIT 1
                    """,
                    (exclude_ip,),
                )
            else:
                cur.execute(
                    """
                    SELECT ip, port, score, operator, ovpn_config, fail_count, last_fail_at, status
                    FROM proxies
                    WHERE fail_count < 5 AND status = 1
                    ORDER BY score DESC
                    LIMIT 1
                    """
                )
            row = cur.fetchone()
            return dict(row) if row else None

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
            self.conn.commit()
