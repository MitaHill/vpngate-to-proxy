from src_Router.Probe.tcp import is_reachable


def probe_node(node, timeout: int) -> bool:
    if not node.get("port"):
        return False
    return is_reachable(node["ip"], node["port"], timeout)
