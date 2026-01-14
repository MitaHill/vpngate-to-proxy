import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from .tcp import is_reachable


class ProbeRunner:
    def __init__(self, db, timeout: int, attempts: int, workers: int):
        self.db = db
        self.timeout = timeout
        self.attempts = attempts
        self.workers = workers

    def probe_all(self) -> int:
        nodes = self.db.list_all_nodes()
        reachable = []
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            future_map = {}
            for node in nodes:
                if not node.get("ip") or not node.get("port"):
                    continue
                if not node.get("ovpn_config"):
                    continue
                future = executor.submit(self._check_node, node)
                future_map[future] = node
            for future in as_completed(future_map):
                node = future_map[future]
                ok = False
                try:
                    ok = future.result()
                except Exception:
                    ok = False
                if ok:
                    reachable.append(node)
        if not reachable:
            raise RuntimeError("No reachable nodes found")
        self.db.replace_enabled_nodes(reachable)
        logging.info("ENABLED_NODES updated: %d", len(reachable))
        return len(reachable)

    def _check_node(self, node) -> bool:
        success = False
        for _ in range(self.attempts):
            if is_reachable(node["ip"], node["port"], self.timeout):
                success = True
        return success
