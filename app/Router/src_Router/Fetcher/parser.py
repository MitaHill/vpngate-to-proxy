import io

import pandas as pd


def filter_csv_text(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("#") or line.startswith("*"):
            continue
        lines.append(line)
    if not lines:
        raise RuntimeError("CSV content is empty after filtering")
    return "\n".join(lines)


def load_dataframe(csv_text: str) -> pd.DataFrame:
    return pd.read_csv(
        io.StringIO(csv_text),
        on_bad_lines="skip",
        encoding="utf-8-sig",
    )
