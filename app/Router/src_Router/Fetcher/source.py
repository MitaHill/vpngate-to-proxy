import time

import requests


def fetch_text(url: str, timeout: int = 15, attempts: int = 3) -> str:
    last_error = ""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, timeout=timeout)
            if response.status_code == 200:
                return response.text
            last_error = f"Failed to fetch CSV: {response.status_code}"
        except requests.RequestException as exc:
            last_error = str(exc)

        if attempt < attempts:
            time.sleep(min(attempt, 3))

    raise RuntimeError(last_error or "Failed to fetch CSV")
