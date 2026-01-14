from ..Probe.tcp import is_reachable


def select_reachable(proxies, top_n: int, timeout: int):
    proxies.sort(key=lambda p: (p["sessions"], -p["score"]))
    selected = []
    for proxy in proxies:
        if is_reachable(proxy["ip"], proxy["port"], timeout):
            selected.append(proxy)
            if len(selected) >= top_n:
                break
    if not selected:
        raise RuntimeError("No reachable proxies available")
    return selected
