import logging
import time

from .filters import collect_proxies
from .selector import select_reachable
from .parser import filter_csv_text
from .source import fetch_text


class Fetcher:
    def __init__(self, db, url: str, interval: int, top_n: int, probe_timeout: int):
        self.db = db
        self.url = url
        self.interval = interval
        self.top_n = top_n
        self.probe_timeout = probe_timeout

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
        return select_reachable(proxies, self.top_n, self.probe_timeout)
