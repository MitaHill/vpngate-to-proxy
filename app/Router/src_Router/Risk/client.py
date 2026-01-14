import requests
from requests.adapters import HTTPAdapter


class ScamalyticsClient:
    def __init__(self, base_url: str, api_key: str, timeout: int, pool_size: int):
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.session = requests.Session()
        adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size)
        self.session.mount("https://", adapter)

    def fetch_score(self, ip: str) -> int:
        params = {"ip": ip}
        if self.api_key:
            params["key"] = self.api_key
        resp = self.session.get(self.base_url, params=params, timeout=self.timeout)
        if resp.status_code == 403:
            raise RuntimeError("Scamalytics API forbidden; set SCAMALYTICS_API_KEY")
        resp.raise_for_status()
        data = resp.json()
        raw = str(data.get("score", "")).strip()
        if not raw.isdigit():
            raise RuntimeError(f"Invalid score from Scamalytics: {raw}")
        return int(raw)
