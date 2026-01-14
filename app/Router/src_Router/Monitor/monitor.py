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
        self.current_ip = None
        self.fail_streak = 0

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

    def _failover(self):
        if self.current_ip:
            self.db.mark_fail(self.current_ip)

        candidate = self.db.get_best_candidate(exclude_ip=self.current_ip)
        if not candidate:
            raise RuntimeError("No available candidate for failover")
        self._apply_candidate(candidate)

    def _apply_candidate(self, candidate):
        write_ovpn(self.ovpn_path, candidate["ovpn_config"])
        self.docker_handler.restart_gluetun()
        self.current_ip = candidate["ip"]
        logging.info("Switched to new proxy: %s", self.current_ip)
        time.sleep(self.cool_down)
