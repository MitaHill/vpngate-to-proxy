import logging

import requests


def check_connectivity(test_url: str, proxies: dict, timeout: int) -> bool:
    try:
        resp = requests.get(test_url, proxies=proxies, timeout=timeout)
        return resp.status_code in (200, 204)
    except requests.RequestException as exc:
        logging.warning("Connectivity check failed: %s", exc)
        return False
