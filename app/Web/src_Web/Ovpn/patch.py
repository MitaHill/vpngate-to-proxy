
def ensure_data_ciphers(config: str) -> str:
    lines = config.splitlines()
    data_ciphers_idx = _find_directive(lines, "data-ciphers")
    fallback_idx = _find_directive(lines, "data-ciphers-fallback")

    if data_ciphers_idx is None:
        lines.append("data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305:AES-128-CBC")
    else:
        lines[data_ciphers_idx] = _patch_data_ciphers(lines[data_ciphers_idx])

    if fallback_idx is None:
        lines.append("data-ciphers-fallback AES-128-CBC")

    return "\n".join(lines) + "\n"


def _patch_data_ciphers(line: str) -> str:
    prefix, _, value = line.partition(" ")
    ciphers = [c for c in value.split(":") if c]
    if "AES-128-CBC" not in ciphers:
        ciphers.append("AES-128-CBC")
    return f"{prefix} {':'.join(ciphers)}"


def _find_directive(lines, directive: str):
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        if stripped.lower().startswith(directive):
            return idx
    return None
