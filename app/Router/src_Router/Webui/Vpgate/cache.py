import threading
import time

from .fetch import fetch_nodes


class VpngateCache:
    def __init__(self):
        self.lock = threading.Lock()
        self.last_fetch = 0.0
        self.nodes = []
        self.configs = {}

    def get_nodes(self, url: str, ttl: int):
        now = time.time()
        if now - self.last_fetch > ttl or not self.nodes:
            self.refresh(url)
        with self.lock:
            return list(self.nodes)

    def refresh(self, url: str):
        nodes, configs = fetch_nodes(url)
        with self.lock:
            self.nodes = nodes
            self.configs = configs
            self.last_fetch = time.time()

    def get_config(self, ip: str):
        with self.lock:
            return self.configs.get(ip)
