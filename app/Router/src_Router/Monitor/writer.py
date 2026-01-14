import os


def write_ovpn(path: str, ovpn_config: str) -> None:
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        handle.write(ovpn_config)
    os.replace(tmp_path, path)
