from dataclasses import dataclass

from .constants import DEFAULT_SOCKS_HOST, DEFAULT_TEST_URL, DEFAULT_VPNGATE_URL
from .env import get_env_int, get_env_str


@dataclass(frozen=True)
class Settings:
    db_path: str
    ovpn_path: str
    vpngate_url: str
    test_url: str
    socks_host: str
    fetch_interval: int
    check_interval: int
    check_timeout: int
    fail_threshold: int
    cool_down: int
    top_n: int
    gluetun_container: str
    log_dir: str


def load_settings() -> Settings:
    return Settings(
        db_path=get_env_str("DB_PATH", "/config/proxies.db"),
        ovpn_path=get_env_str("OVPN_PATH", "/config/client.ovpn"),
        vpngate_url=get_env_str("VPNGATE_URL", DEFAULT_VPNGATE_URL),
        test_url=get_env_str("TEST_URL", DEFAULT_TEST_URL),
        socks_host=get_env_str("SOCKS_HOST", DEFAULT_SOCKS_HOST),
        fetch_interval=get_env_int("FETCH_INTERVAL", 3600),
        check_interval=get_env_int("CHECK_INTERVAL", 10),
        check_timeout=get_env_int("CHECK_TIMEOUT", 5),
        fail_threshold=get_env_int("FAIL_THRESHOLD", 3),
        cool_down=get_env_int("COOL_DOWN", 20),
        top_n=get_env_int("TOP_N", 100),
        gluetun_container=get_env_str("GLUETUN_CONTAINER_NAME", "gluetun"),
        log_dir=get_env_str("LOG_DIR", "/app/Router/logs"),
    )
