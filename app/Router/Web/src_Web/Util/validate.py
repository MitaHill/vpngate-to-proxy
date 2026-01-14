import ipaddress


def require_fields(data, fields):
    missing = [field for field in fields if not data.get(field)]
    if missing:
        raise ValueError(f"Missing fields: {', '.join(missing)}")


def parse_ip(value: str) -> str:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        raise ValueError("Invalid IP address")


def parse_port(value) -> int:
    try:
        port = int(value)
    except (TypeError, ValueError):
        raise ValueError("Invalid port")
    if port < 1 or port > 65535:
        raise ValueError("Invalid port")
    return port


def parse_int(value, default=None):
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError("Invalid number")
