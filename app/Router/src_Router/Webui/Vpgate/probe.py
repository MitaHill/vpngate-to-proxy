from concurrent.futures import ThreadPoolExecutor, as_completed

from src_Router.Probe.tcp import is_reachable


def probe_nodes(nodes, timeout: int, workers: int):
    results = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(is_reachable, node["ip"], node["port"], timeout): node
            for node in nodes
        }
        for future in as_completed(future_map):
            node = future_map[future]
            key = f"{node['ip']}:{node['port']}"
            try:
                results[key] = future.result()
            except Exception:
                results[key] = False

    for node in nodes:
        key = f"{node['ip']}:{node['port']}"
        node["probe_ok"] = results.get(key, False)
    return nodes
