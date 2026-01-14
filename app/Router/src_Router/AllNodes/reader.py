from src_Router.Fetcher.parser import filter_csv_text, load_dataframe
from src_Router.Fetcher.source import fetch_text


def read_dataframe(url: str):
    text = fetch_text(url)
    csv_text = filter_csv_text(text)
    return load_dataframe(csv_text)
