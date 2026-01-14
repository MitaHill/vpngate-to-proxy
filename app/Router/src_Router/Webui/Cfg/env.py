import os

from dotenv import load_dotenv


def load_env() -> None:
    load_dotenv()


def get_env_str(key: str, default: str) -> str:
    return os.getenv(key, default).strip()


def get_env_int(key: str, default: int) -> int:
    value = os.getenv(key, str(default)).strip()
    try:
        return int(value)
    except ValueError:
        raise RuntimeError(f"Invalid int for {key}: {value}")
