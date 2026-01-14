from dataclasses import dataclass

from .env import get_env_int, get_env_str


@dataclass(frozen=True)
class Settings:
    db_path: str
    ovpn_path: str
    gluetun_container: str
    host: str
    port: int
    log_dir: str
    web_password: str
    gluetun_log_lines: int
    nodes_limit: int


def load_settings() -> Settings:
    return Settings(
        db_path=get_env_str("DB_PATH", "/config/proxies.db"),
        ovpn_path=get_env_str("OVPN_PATH", "/config/client.ovpn"),
        gluetun_container=get_env_str("GLUETUN_CONTAINER_NAME", "gluetun"),
        host=get_env_str("WEB_HOST", "0.0.0.0"),
        port=get_env_int("WEB_PORT", 8080),
        log_dir=get_env_str("LOG_DIR", "/app/Router/logs/web"),
        web_password=get_env_str("WEB_PASSWORD", "kindmita"),
        gluetun_log_lines=get_env_int("GLUETUN_LOG_LINES", 200),
        nodes_limit=get_env_int("WEB_NODES_LIMIT", 500),
    )
