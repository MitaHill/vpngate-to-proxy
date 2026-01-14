import logging


class BackupSyncer:
    def __init__(self, db, max_backups: int = 10):
        self.db = db
        self.max_backups = max_backups

    def sync(self) -> int:
        policy = self.db.get_standby_policy()
        region = policy.get("region", "")
        order = policy.get("session_order", "asc")

        enabled = self.db.list_enabled_nodes()
        enabled_map = {n["node_key"]: n for n in enabled}
        candidates = self._filter_candidates(enabled, region)
        candidates = self._sort_candidates(candidates, order)

        existing = [
            node for node in self.db.list_backup_nodes() if node.get("slot") != 0
        ]
        keep = []
        seen = set()
        for node in sorted(existing, key=lambda n: n.get("slot", 0)):
            key = node.get("node_key")
            if not key or key not in enabled_map:
                continue
            if region and enabled_map[key].get("country") != region:
                continue
            keep.append(enabled_map[key])
            seen.add(key)

        for node in candidates:
            key = node["node_key"]
            if key in seen:
                continue
            keep.append(node)
            seen.add(key)
            if len(keep) >= self.max_backups:
                break

        backup_rows = []
        for idx, node in enumerate(keep[: self.max_backups], start=1):
            backup_rows.append(self._as_row(idx, node))

        current = self.db.get_current_node()
        if current and current.get("node_key") in enabled_map:
            backup_rows.insert(0, self._as_row(0, enabled_map[current["node_key"]]))
        elif current:
            logging.info("Current node offline, clearing slot 0")

        self.db.replace_backup_nodes(backup_rows)
        logging.info("BACKUP_NODES synced: %d", len(backup_rows))
        return len(backup_rows)

    @staticmethod
    def _filter_candidates(nodes, region: str):
        if not region:
            return list(nodes)
        return [node for node in nodes if node.get("country") == region]

    @staticmethod
    def _sort_candidates(nodes, order: str):
        if order == "desc":
            return sorted(
                nodes,
                key=lambda n: (
                    n.get("sessions") is None,
                    -(n.get("sessions") or 0),
                    -(n.get("score") or 0),
                ),
            )
        return sorted(
            nodes,
            key=lambda n: (
                n.get("sessions") is None,
                n.get("sessions") or 0,
                -(n.get("score") or 0),
            ),
        )

    @staticmethod
    def _as_row(slot: int, node):
        return {
            "slot": slot,
            "node_key": node.get("node_key"),
            "ip": node.get("ip"),
            "port": node.get("port"),
            "score": node.get("score"),
            "country": node.get("country"),
            "sessions": node.get("sessions"),
            "operator": node.get("operator"),
            "ovpn_config": node.get("ovpn_config"),
        }
