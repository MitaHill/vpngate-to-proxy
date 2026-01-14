import requests


class ScamalyticsClient:
    def __init__(self, base_url: str, api_key: str, timeout: int):
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.session = requests.Session()

    def fetch_score(self, ip: str) -> int:
        params = {"ip": ip}
        if self.api_key:
            params["key"] = self.api_key
        resp = self.session.get(self.base_url, params=params, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        raw = str(data.get("score", "")).strip()
        if not raw.isdigit():
            raise RuntimeError(f"Invalid score from Scamalytics: {raw}")
        return int(raw)
