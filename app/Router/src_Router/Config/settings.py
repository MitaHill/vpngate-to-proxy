from dataclasses import dataclass

from .constants import (
    DEFAULT_SOCKS_HOST,
    DEFAULT_SCAMALYTICS_MAX_SCORE,
    DEFAULT_SCAMALYTICS_TIMEOUT,
    DEFAULT_SCAMALYTICS_URL,
    DEFAULT_SCAMALYTICS_WORKERS,
    DEFAULT_SS_CIPHER,
    DEFAULT_SS_LOCAL_HOST,
    DEFAULT_SS_LOCAL_PORT,
    DEFAULT_SS_PASSWORD,
    DEFAULT_SS_SERVER_HOST,
    DEFAULT_SS_SERVER_PORT,
    DEFAULT_TEST_URL,
    DEFAULT_VPNGATE_URL,
)
from .env import get_env_int, get_env_str


@dataclass(frozen=True)
class Settings:
    db_path: str
    ovpn_path: str
    vpngate_url: str
    test_url: str
    socks_host: str
    ss_server_host: str
    ss_server_port: int
    ss_local_host: str
    ss_local_port: int
    ss_password: str
    ss_cipher: str
    scamalytics_url: str
    scamalytics_max_score: int
    scamalytics_timeout: int
    scamalytics_workers: int
    scamalytics_api_key: str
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
        ss_server_host=get_env_str("SHADOWSOCKS_SERVER", DEFAULT_SS_SERVER_HOST),
        ss_server_port=get_env_int("SHADOWSOCKS_PORT", DEFAULT_SS_SERVER_PORT),
        ss_local_host=get_env_str("SS_LOCAL_HOST", DEFAULT_SS_LOCAL_HOST),
        ss_local_port=get_env_int("SS_LOCAL_PORT", DEFAULT_SS_LOCAL_PORT),
        ss_password=get_env_str("SHADOWSOCKS_PASSWORD", DEFAULT_SS_PASSWORD),
        ss_cipher=get_env_str("SHADOWSOCKS_CIPHER", DEFAULT_SS_CIPHER),
        scamalytics_url=get_env_str("SCAMALYTICS_URL", DEFAULT_SCAMALYTICS_URL),
        scamalytics_max_score=get_env_int(
            "SCAMALYTICS_MAX_SCORE", DEFAULT_SCAMALYTICS_MAX_SCORE
        ),
        scamalytics_timeout=get_env_int(
            "SCAMALYTICS_TIMEOUT", DEFAULT_SCAMALYTICS_TIMEOUT
        ),
        scamalytics_workers=get_env_int(
            "SCAMALYTICS_WORKERS", DEFAULT_SCAMALYTICS_WORKERS
        ),
        scamalytics_api_key=get_env_str("SCAMALYTICS_API_KEY", ""),
        fetch_interval=get_env_int("FETCH_INTERVAL", 3600),
        check_interval=get_env_int("CHECK_INTERVAL", 10),
        check_timeout=get_env_int("CHECK_TIMEOUT", 5),
        fail_threshold=get_env_int("FAIL_THRESHOLD", 3),
        cool_down=get_env_int("COOL_DOWN", 20),
        top_n=get_env_int("TOP_N", 100),
        gluetun_container=get_env_str("GLUETUN_CONTAINER_NAME", "gluetun"),
        log_dir=get_env_str("LOG_DIR", "/app/Router/logs"),
    )
