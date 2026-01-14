import requests


def fetch_text(url: str, timeout: int = 15) -> str:
    response = requests.get(url, timeout=timeout)
    if response.status_code != 200:
        raise RuntimeError(f"Failed to fetch CSV: {response.status_code}")
    return response.text
