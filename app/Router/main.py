import base64
import io
import logging
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime

import docker
import pandas as pd
import requests
from dotenv import load_dotenv
from docker.errors import APIError, NotFound

BLACKLIST_OPERATORS = ["Daiyuu Nobori", "University of Tsukuba"]


def setup_logging(log_dir: str) -> None:
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "manager.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(threadName)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_path),
        ],
    )


def get_env_int(key: str, default: int) -> int:
    value = os.getenv(key, str(default)).strip()
    try:
        return int(value)
    except ValueError:
        raise RuntimeError(f"Invalid int for {key}: {value}")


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
                    for p in proxies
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


class Fetcher:
    def __init__(self, db: DBManager, url: str, interval: int, top_n: int):
        self.db = db
        self.url = url
        self.interval = interval
        self.top_n = top_n

    def run(self):
        while True:
            proxies = self.fetch_and_parse()
            logging.info("Fetched %d valid proxies", len(proxies))
            self.db.replace_proxies(proxies)
            logging.info("Database updated with top %d proxies", len(proxies))
            time.sleep(self.interval)

    def fetch_and_parse(self):
        response = requests.get(self.url, timeout=15)
        if response.status_code != 200:
            raise RuntimeError(f"Failed to fetch CSV: {response.status_code}")
        text = response.text
        csv_text = self._filter_csv_text(text)
        df = pd.read_csv(
            io.StringIO(csv_text),
            on_bad_lines="skip",
            encoding="utf-8-sig",
        )
        if "OpenVPN_ConfigData_Base64" not in df.columns or "IP" not in df.columns:
            raise RuntimeError("CSV missing required columns")

        proxies = []
        for _, row in df.iterrows():
            proxy = self._row_to_proxy(row)
            if proxy:
                proxies.append(proxy)

        proxies.sort(key=lambda p: p["score"], reverse=True)
        top = proxies[: self.top_n]
        if not top:
            raise RuntimeError("No valid proxies parsed from CSV")
        return top

    def _filter_csv_text(self, text: str) -> str:
        lines = []
        for line in text.splitlines():
            if not line.strip():
                continue
            if line.startswith("#") or line.startswith("*"):
                continue
            lines.append(line)
        if not lines:
            raise RuntimeError("CSV content is empty after filtering")
        return "\n".join(lines)

    def _row_to_proxy(self, row):
        ip = normalize_text(row.get("IP", ""))
        if not ip:
            return None

        operator = normalize_text(row.get("Operator", ""))
        if self._is_blacklisted(operator):
            return None

        b64 = normalize_text(row.get("OpenVPN_ConfigData_Base64", ""))
        if not b64:
            return None

        ovpn_config = decode_base64_ovpn(b64)
        if not ovpn_config:
            return None

        score = safe_int(row.get("Score", 0))
        port = safe_int(row.get("OpenVPN_Port", row.get("Port", 0)))
        return {
            "ip": ip,
            "port": port,
            "score": score,
            "operator": operator,
            "ovpn_config": ovpn_config,
        }

    def _is_blacklisted(self, operator: str) -> bool:
        low = operator.lower()
        for blocked in BLACKLIST_OPERATORS:
            if blocked.lower() in low:
                return True
        return False


class DockerHandler:
    def __init__(self, container_name: str):
        self.container_name = container_name
        self.client = docker.from_env()

    def restart_gluetun(self):
        for attempt in range(3):
            try:
                container = self.client.containers.get(self.container_name)
                container.restart()
                return
            except NotFound as exc:
                raise RuntimeError(f"Gluetun container not found: {self.container_name}") from exc
            except APIError as exc:
                logging.warning("Docker API error on restart (attempt %d): %s", attempt + 1, exc)
                time.sleep(2 ** attempt)
        raise RuntimeError("Failed to restart gluetun after retries")


class Monitor:
    def __init__(
        self,
        db: DBManager,
        docker_handler: DockerHandler,
        ovpn_path: str,
        test_url: str,
        socks_host: str,
        check_interval: int,
        check_timeout: int,
        fail_threshold: int,
        cool_down: int,
    ):
        self.db = db
        self.docker_handler = docker_handler
        self.ovpn_path = ovpn_path
        self.test_url = test_url
        self.check_interval = check_interval
        self.check_timeout = check_timeout
        self.fail_threshold = fail_threshold
        self.cool_down = cool_down
        self.socks_host = socks_host
        self.proxies = {
            "http": f"socks5h://{self.socks_host}",
            "https": f"socks5h://{self.socks_host}",
        }
        self.current_ip = None
        self.fail_streak = 0

    def run(self):
        self._ensure_current_proxy()
        while True:
            ok = self._check_connectivity()
            if ok:
                self.fail_streak = 0
            else:
                self.fail_streak += 1
                logging.warning("Connectivity failure count: %d", self.fail_streak)
                if self.fail_streak >= self.fail_threshold:
                    self._failover()
                    self.fail_streak = 0
            time.sleep(self.check_interval)

    def _ensure_current_proxy(self):
        while True:
            candidate = self.db.get_best_candidate(exclude_ip=None)
            if candidate:
                self._apply_candidate(candidate)
                return
            logging.warning("No candidate available, waiting...")
            time.sleep(5)

    def _check_connectivity(self) -> bool:
        try:
            resp = requests.get(
                self.test_url,
                proxies=self.proxies,
                timeout=self.check_timeout,
            )
            return resp.status_code in (200, 204)
        except requests.RequestException as exc:
            logging.warning("Connectivity check failed: %s", exc)
            return False

    def _failover(self):
        if self.current_ip:
            self.db.mark_fail(self.current_ip)

        candidate = self.db.get_best_candidate(exclude_ip=self.current_ip)
        if not candidate:
            raise RuntimeError("No available candidate for failover")
        self._apply_candidate(candidate)

    def _apply_candidate(self, candidate):
        self._write_ovpn(candidate["ovpn_config"])
        self.docker_handler.restart_gluetun()
        self.current_ip = candidate["ip"]
        logging.info("Switched to new proxy: %s", self.current_ip)
        time.sleep(self.cool_down)

    def _write_ovpn(self, ovpn_config: str):
        directory = os.path.dirname(self.ovpn_path)
        os.makedirs(directory, exist_ok=True)
        tmp_path = f"{self.ovpn_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            handle.write(ovpn_config)
        os.replace(tmp_path, self.ovpn_path)


def decode_base64_ovpn(b64_text: str) -> str:
    clean_b64 = "".join(b64_text.split())
    try:
        decoded = base64.b64decode(clean_b64)
    except (ValueError, base64.binascii.Error):
        return ""
    text = decoded.decode("utf-8", errors="ignore").replace("\r\n", "\n").strip()
    return text + "\n" if text else ""


def safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def normalize_text(value) -> str:
    if value is None:
        return ""
    if pd.isna(value):
        return ""
    return str(value).strip()


def run_thread(name: str, target):
    def runner():
        try:
            target()
        except Exception:
            logging.exception("Fatal error in %s", name)
            os._exit(1)

    thread = threading.Thread(target=runner, name=name, daemon=True)
    thread.start()
    return thread


def main():
    load_dotenv()

    setup_logging(os.getenv("LOG_DIR", "/app/Router/logs"))

    db_path = os.getenv("DB_PATH", "/config/proxies.db")
    ovpn_path = os.getenv("OVPN_PATH", "/config/client.ovpn")
    vpngate_url = os.getenv("VPNGATE_URL", "https://www.vpngate.net/api/iphone/")
    test_url = os.getenv("TEST_URL", "http://www.google.com/generate_204")
    socks_host = os.getenv("SOCKS_HOST", "gluetun:1080")
    fetch_interval = get_env_int("FETCH_INTERVAL", 3600)
    check_interval = get_env_int("CHECK_INTERVAL", 10)
    check_timeout = get_env_int("CHECK_TIMEOUT", 5)
    fail_threshold = get_env_int("FAIL_THRESHOLD", 3)
    cool_down = get_env_int("COOL_DOWN", 20)
    top_n = get_env_int("TOP_N", 100)
    gluetun_container = os.getenv("GLUETUN_CONTAINER_NAME", "gluetun")

    db = DBManager(db_path)
    docker_handler = DockerHandler(gluetun_container)
    fetcher = Fetcher(db, vpngate_url, fetch_interval, top_n)
    monitor = Monitor(
        db,
        docker_handler,
        ovpn_path,
        test_url,
        socks_host,
        check_interval,
        check_timeout,
        fail_threshold,
        cool_down,
    )

    run_thread("Fetcher", fetcher.run)
    monitor.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Fatal error in main")
        raise
