import threading
import time

from .fetch import fetch_nodes


class VpngateCache:
    def __init__(self):
        self.lock = threading.Lock()
        self.last_fetch = 0.0
        self.nodes = []
        self.configs = {}
        self.probe_status = {}

    def get_nodes(self, url: str, ttl: int, limit: int | None = None):
        self._ensure_fresh(url, ttl)
        with self.lock:
            total = len(self.nodes)
            slice_nodes = self.nodes if not limit else self.nodes[:limit]
            items = [self._attach_probe(node) for node in slice_nodes]
        return items, total

    def refresh(self, url: str):
        nodes, configs = fetch_nodes(url)
        with self.lock:
            self.nodes = nodes
            self.configs = configs
            self.probe_status = {}
            self.last_fetch = time.time()

    def get_config(self, ip: str):
        with self.lock:
            return self.configs.get(ip)

    def next_probe_candidate(self, url: str, ttl: int, limit: int | None = None):
        self._ensure_fresh(url, ttl)
        with self.lock:
            slice_nodes = self.nodes if not limit else self.nodes[:limit]
            total = len(slice_nodes)
            for node in slice_nodes:
                key = self._key(node)
                if key in self.probe_status:
                    if self.probe_status[key] is None:
                        continue
                    continue
                if not node.get("port"):
                    self.probe_status[key] = False
                    continue
                self.probe_status[key] = None
                return dict(node), key, total
            return None, None, total

    def set_probe_result(self, key: str, ok: bool) -> None:
        with self.lock:
            self.probe_status[key] = ok

    def remaining_unprobed(self, limit: int | None = None) -> int:
        with self.lock:
            slice_nodes = self.nodes if not limit else self.nodes[:limit]
            remaining = 0
            for node in slice_nodes:
                key = self._key(node)
                if key not in self.probe_status or self.probe_status[key] is None:
                    remaining += 1
            return remaining

    def _attach_probe(self, node):
        data = dict(node)
        key = self._key(node)
        if key in self.probe_status:
            data["probe_ok"] = self.probe_status[key]
        return data

    def _ensure_fresh(self, url: str, ttl: int):
        now = time.time()
        if now - self.last_fetch > ttl or not self.nodes:
            self.refresh(url)

    @staticmethod
    def _key(node) -> str:
        return f"{node.get('ip')}:{node.get('port')}"
