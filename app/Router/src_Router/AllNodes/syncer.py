import logging

from .mapper import row_to_node
from .reader import read_dataframe


class AllNodesSyncer:
    def __init__(self, db, url: str):
        self.db = db
        self.url = url

    def fetch_and_store(self) -> int:
        df = read_dataframe(self.url)
        nodes = []
        for idx, row in df.iterrows():
            nodes.append(row_to_node(row, idx))
        if not nodes:
            raise RuntimeError("No nodes parsed from VPNGate")
        self.db.replace_all_nodes(nodes)
        logging.info("ALL_NODES updated: %d", len(nodes))
        return len(nodes)
