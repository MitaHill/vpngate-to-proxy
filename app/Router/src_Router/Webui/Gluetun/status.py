import time

import docker
from docker.errors import APIError


class GluetunStatus:
    def __init__(self, container_name: str, ovpn_path: str, log_lines: int = 200):
        self.container_name = container_name
        self.ovpn_path = ovpn_path
        self.log_lines = log_lines
        self.client = docker.from_env()
        self._last_sample = None

    def snapshot(self) -> dict:
        current = self._read_remote()
        rx_rate, tx_rate = self._read_rates()
        logs = self._read_logs()
        return {
            "current_remote": current,
            "rx_rate": rx_rate,
            "tx_rate": tx_rate,
            "logs": logs,
        }

    def _read_remote(self) -> str:
        try:
            with open(self.ovpn_path, "r", encoding="utf-8", errors="ignore") as handle:
                for line in handle:
                    stripped = line.strip()
                    if not stripped or stripped.startswith(("#", ";")):
                        continue
                    if stripped.lower().startswith("remote "):
                        parts = stripped.split()
                        if len(parts) >= 3:
                            return f"{parts[1]}:{parts[2]}"
                        if len(parts) >= 2:
                            return parts[1]
        except FileNotFoundError:
            return ""
        except OSError:
            return ""
        return ""

    def _read_rates(self) -> tuple[float, float]:
        try:
            container = self.client.containers.get(self.container_name)
            stats = container.stats(stream=False)
        except APIError as exc:
            raise RuntimeError(f"Docker stats failed: {exc}")

        networks = stats.get("networks") or {}
        rx = sum(net.get("rx_bytes", 0) for net in networks.values())
        tx = sum(net.get("tx_bytes", 0) for net in networks.values())
        now = time.time()
        rx_rate = 0.0
        tx_rate = 0.0
        if self._last_sample:
            last_ts, last_rx, last_tx = self._last_sample
            elapsed = max(now - last_ts, 0.001)
            rx_rate = max((rx - last_rx) / elapsed, 0.0)
            tx_rate = max((tx - last_tx) / elapsed, 0.0)
        self._last_sample = (now, rx, tx)
        return rx_rate, tx_rate

    def _read_logs(self) -> list[str]:
        try:
            container = self.client.containers.get(self.container_name)
            raw = container.logs(tail=self.log_lines).decode("utf-8", errors="ignore")
        except APIError as exc:
            raise RuntimeError(f"Docker logs failed: {exc}")
        lines = []
        for line in raw.splitlines():
            if "accepted" in line or "socks" in line or "proxy" in line:
                lines.append(line)
        return lines[-50:]
