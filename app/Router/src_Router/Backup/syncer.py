import ipaddress
import logging


class BackupSyncer:
    def __init__(self, db, max_backups: int = 10):
        self.db = db
        self.max_backups = max_backups

    def sync(self) -> int:
        policy = self.db.get_standby_policy()
        region = policy.get("region", "")
        order = policy.get("session_order", "asc")
        exclude_official = bool(policy.get("exclude_official", False))

        enabled = self.db.list_enabled_nodes()
        enabled_map = {n["node_key"]: n for n in enabled}
        candidates = self._filter_candidates(enabled, region, exclude_official)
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
            if exclude_official and self._is_official(enabled_map[key].get("ip")):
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
            current_node = enabled_map[current["node_key"]]
            if exclude_official and self._is_official(current_node.get("ip")):
                logging.info("Current node excluded by policy, clearing slot 0")
            else:
                backup_rows.insert(0, self._as_row(0, current_node))
        elif current:
            logging.info("Current node offline, clearing slot 0")

        self.db.replace_backup_nodes(backup_rows)
        logging.info("BACKUP_NODES synced: %d", len(backup_rows))
        return len(backup_rows)

    @staticmethod
    def _filter_candidates(nodes, region: str, exclude_official: bool):
        if not region:
            filtered = list(nodes)
        else:
            filtered = [node for node in nodes if node.get("country") == region]
        if not exclude_official:
            return filtered
        return [node for node in filtered if not BackupSyncer._is_official(node.get("ip"))]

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

    @staticmethod
    def _is_official(ip: str | None) -> bool:
        if not ip:
            return False
        try:
            networks = [
                ipaddress.ip_network("217.100.37.0/24"),
                ipaddress.ip_network("219.100.37.0/24"),
            ]
            addr = ipaddress.ip_address(ip)
            return any(addr in net for net in networks)
        except ValueError:
            return False
