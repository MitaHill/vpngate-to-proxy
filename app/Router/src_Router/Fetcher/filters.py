from .parser import load_dataframe
from ..Config.constants import BLACKLIST_OPERATORS
from ..Utils.crypto import decode_base64_ovpn
from ..Utils.text import normalize_text, safe_int


def is_blacklisted(operator: str) -> bool:
    low = operator.lower()
    for blocked in BLACKLIST_OPERATORS:
        if blocked.lower() in low:
            return True
    return False


def row_to_proxy(row):
    ip = normalize_text(row.get("IP", ""))
    if not ip:
        return None

    operator = normalize_text(row.get("Operator", ""))
    if is_blacklisted(operator):
        return None

    b64 = normalize_text(row.get("OpenVPN_ConfigData_Base64", ""))
    if not b64:
        return None

    ovpn_config = decode_base64_ovpn(b64)
    if not ovpn_config:
        return None

    score = safe_int(row.get("Score", 0))
    sessions = safe_int(row.get("NumVpnSessions", row.get("NumSessions", None)), 999999)
    country = normalize_text(row.get("CountryLong", row.get("Country", "")))
    port = safe_int(row.get("OpenVPN_Port", row.get("Port", 0)))
    return {
        "ip": ip,
        "port": port,
        "score": score,
        "country": country,
        "operator": operator,
        "ovpn_config": ovpn_config,
        "sessions": sessions,
    }


def collect_proxies(csv_text: str):
    df = load_dataframe(csv_text)
    if "OpenVPN_ConfigData_Base64" not in df.columns or "IP" not in df.columns:
        raise RuntimeError("CSV missing required columns")

    proxies = []
    for _, row in df.iterrows():
        proxy = row_to_proxy(row)
        if proxy:
            proxies.append(proxy)

    if not proxies:
        raise RuntimeError("No valid proxies parsed from CSV")
    return proxies
