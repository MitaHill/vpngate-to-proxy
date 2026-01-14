import logging
import time

from .filters import collect_proxies, select_top
from .parser import filter_csv_text
from .source import fetch_text


class Fetcher:
    def __init__(self, db, url: str, interval: int, top_n: int, risk_filter):
        self.db = db
        self.url = url
        self.interval = interval
        self.top_n = top_n
        self.risk_filter = risk_filter

    def run(self):
        while True:
            proxies = self.fetch_and_parse()
            logging.info("Fetched %d valid proxies", len(proxies))
            self.db.replace_proxies(proxies)
            logging.info("Database updated with top %d proxies", len(proxies))
            time.sleep(self.interval)

    def fetch_and_parse(self):
        text = fetch_text(self.url)
        csv_text = filter_csv_text(text)
        proxies = collect_proxies(csv_text)
        proxies = self.risk_filter.filter(proxies)
        return select_top(proxies, self.top_n)
