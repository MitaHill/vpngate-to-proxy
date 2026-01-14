from src_Router.Fetcher.filters import is_blacklisted
from src_Router.Fetcher.parser import filter_csv_text, load_dataframe
from src_Router.Fetcher.source import fetch_text
from src_Router.Utils.crypto import decode_base64_ovpn
from src_Router.Utils.text import normalize_text, safe_int


def fetch_nodes(url: str):
    text = fetch_text(url)
    csv_text = filter_csv_text(text)
    df = load_dataframe(csv_text)
    if "OpenVPN_ConfigData_Base64" not in df.columns or "IP" not in df.columns:
        raise RuntimeError("CSV missing required columns")

    nodes = []
    configs = {}
    seen = set()
    for _, row in df.iterrows():
        ip = normalize_text(row.get("IP", ""))
        if not ip or ip in seen:
            continue
        operator = normalize_text(row.get("Operator", ""))
        if is_blacklisted(operator):
            continue
        b64 = normalize_text(row.get("OpenVPN_ConfigData_Base64", ""))
        if not b64:
            continue
        ovpn_config = decode_base64_ovpn(b64)
        if not ovpn_config:
            continue
        score = safe_int(row.get("Score", 0))
        sessions = safe_int(row.get("NumVpnSessions", row.get("NumSessions", None)), 999999)
        country = normalize_text(row.get("CountryLong", row.get("Country", "")))
        port = safe_int(row.get("OpenVPN_Port", row.get("Port", 0)))
        if not port:
            port = _extract_port(ovpn_config)

        node = {
            "ip": ip,
            "port": port,
            "score": score,
            "sessions": sessions,
            "country": country,
            "operator": operator,
        }
        nodes.append(node)
        configs[ip] = ovpn_config
        seen.add(ip)

    if not nodes:
        raise RuntimeError("No valid nodes parsed from VPNGate")
    return nodes, configs


def _extract_port(ovpn_config: str) -> int:
    for line in ovpn_config.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        if stripped.lower().startswith("remote "):
            parts = stripped.split()
            if len(parts) >= 3 and parts[2].isdigit():
                return int(parts[2])
    return 0
