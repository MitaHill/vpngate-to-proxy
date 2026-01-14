import json

from src_Router.Utils.crypto import decode_base64_ovpn
from src_Router.Utils.text import normalize_text, safe_int


def row_to_node(row, index: int):
    raw = {}
    for key in row.index:
        value = row.get(key)
        raw[key] = _clean_value(value)

    ip = normalize_text(raw.get("IP", ""))
    operator = normalize_text(raw.get("Operator", ""))
    country = normalize_text(raw.get("CountryLong", raw.get("Country", "")))
    score = safe_int(raw.get("Score", 0))
    sessions = safe_int(raw.get("NumVpnSessions", raw.get("NumSessions", None)), None)
    port = safe_int(raw.get("OpenVPN_Port", raw.get("Port", 0)))
    ovpn_config = ""
    b64 = normalize_text(raw.get("OpenVPN_ConfigData_Base64", ""))
    if b64:
        ovpn_config = decode_base64_ovpn(b64)
        if not port:
            port = _extract_port(ovpn_config)

    node_key = _build_key(ip, port, index)
    return {
        "node_key": node_key,
        "ip": ip or None,
        "port": port or None,
        "score": score,
        "country": country,
        "sessions": sessions,
        "operator": operator,
        "ovpn_config": ovpn_config,
        "raw_json": json.dumps(raw, ensure_ascii=True, default=str),
    }


def _build_key(ip: str, port: int | None, index: int) -> str:
    if ip and port:
        return f"{ip}:{port}"
    if ip:
        return f"{ip}:{index}"
    return f"row:{index}"


def _clean_value(value):
    if value is None:
        return None
    try:
        if value != value:  # NaN
            return None
    except Exception:
        pass
    return value


def _extract_port(ovpn_config: str) -> int:
    if not ovpn_config:
        return 0
    for line in ovpn_config.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        if stripped.lower().startswith("remote "):
            parts = stripped.split()
            if len(parts) >= 3 and parts[2].isdigit():
                return int(parts[2])
    return 0
