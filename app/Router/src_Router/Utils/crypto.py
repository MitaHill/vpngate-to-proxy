import base64


def decode_base64_ovpn(b64_text: str) -> str:
    clean_b64 = "".join(b64_text.split())
    try:
        decoded = base64.b64decode(clean_b64)
    except (ValueError, base64.binascii.Error):
        return ""
    text = decoded.decode("utf-8", errors="ignore").replace("\r\n", "\n").strip()
    return text + "\n" if text else ""
