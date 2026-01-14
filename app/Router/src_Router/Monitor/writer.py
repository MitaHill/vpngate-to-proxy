import os

from src_Router.Utils.ovpn import ensure_data_ciphers


def write_ovpn(path: str, ovpn_config: str) -> None:
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    patched = ensure_data_ciphers(ovpn_config)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        handle.write(patched)
    os.replace(tmp_path, path)
