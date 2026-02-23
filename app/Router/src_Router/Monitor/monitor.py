import logging
import time

from .checker import check_connectivity
from .writer import write_ovpn


class Monitor:
    def __init__(
        self,
        db,
        docker_handler,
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
        self.proxies = {
            "http": f"socks5h://{socks_host}",
            "https": f"socks5h://{socks_host}",
        }
        self.current_key = None
        self.fail_streak = 0
        self.unhealthy_until = {}

    def run(self):
        self._ensure_current_proxy()
        while True:
            ok = check_connectivity(self.test_url, self.proxies, self.check_timeout)
            if ok:
                self.fail_streak = 0
            else:
                self.fail_streak += 1
                logging.warning("Connectivity failure count: %d", self.fail_streak)
                if self.fail_streak >= self.fail_threshold:
                    try:
                        self._failover()
                    except Exception:
                        logging.exception("Failover failed")
                    self.fail_streak = 0
            time.sleep(self.check_interval)

    def _ensure_current_proxy(self):
        while True:
            candidate = self._pick_initial()
            if candidate:
                try:
                    self._apply_candidate(candidate)
                    return
                except Exception:
                    logging.exception("Initial proxy apply failed")
            logging.warning("No usable candidate available, waiting...")
            time.sleep(5)

    def _failover(self):
        if self.current_key:
            self.unhealthy_until[self.current_key] = time.monotonic() + self.cool_down

        candidate = self._pick_next()
        if not candidate:
            logging.error("No available candidate for failover")
            return
        self._apply_candidate(candidate)

    def _apply_candidate(self, candidate):
        write_ovpn(self.ovpn_path, candidate["ovpn_config"])
        self.docker_handler.restart_gluetun()
        self.current_key = candidate["node_key"]
        self.db.set_current_node(candidate)
        logging.info("Switched to new proxy: %s", candidate["ip"])
        time.sleep(self.cool_down)

    def _pick_initial(self):
        current = self.db.get_current_node()
        if current:
            enabled = self.db.get_node_by_key("enabled_nodes", current["node_key"])
            if enabled:
                return enabled
        backup = self._first_backup()
        if backup:
            return backup
        enabled = self._first_enabled()
        return enabled

    def _pick_next(self):
        backup = self._first_backup()
        if backup:
            return backup
        return self._first_enabled()

    def _first_backup(self):
        for node in self.db.list_backup_nodes():
            if node.get("slot") == 0:
                continue
            if node.get("node_key") and not self._is_in_cool_down(node.get("node_key")):
                return node
        return None

    def _first_enabled(self):
        enabled = self.db.list_enabled_nodes()
        if not enabled:
            return None
        for node in enabled:
            key = node.get("node_key")
            if key and not self._is_in_cool_down(key):
                return node
        return None

    def _is_in_cool_down(self, node_key: str | None) -> bool:
        if not node_key:
            return False
        until = self.unhealthy_until.get(node_key)
        if not until:
            return False
        now = time.monotonic()
        if now >= until:
            self.unhealthy_until.pop(node_key, None)
            return False
        return True
