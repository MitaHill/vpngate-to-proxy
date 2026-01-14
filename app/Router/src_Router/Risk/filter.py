from concurrent.futures import ThreadPoolExecutor, as_completed


class RiskFilter:
    def __init__(self, client, max_score: int, workers: int):
        self.client = client
        self.max_score = max_score
        self.workers = max(1, workers)

    def filter(self, proxies):
        ip_list = {proxy["ip"] for proxy in proxies}
        allowed = {}
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            future_map = {executor.submit(self._check_ip, ip): ip for ip in ip_list}
            for future in as_completed(future_map):
                ip = future_map[future]
                allowed[ip] = future.result()
        return [proxy for proxy in proxies if allowed.get(proxy["ip"], False)]

    def _check_ip(self, ip: str) -> bool:
        score = self.client.fetch_score(ip)
        return score < self.max_score
