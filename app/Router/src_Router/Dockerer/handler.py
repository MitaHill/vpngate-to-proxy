import logging
import time

import docker
from docker.errors import APIError, NotFound


class DockerHandler:
    def __init__(self, container_name: str):
        self.container_name = container_name
        self.client = docker.from_env()

    def restart_gluetun(self):
        for attempt in range(3):
            try:
                container = self.client.containers.get(self.container_name)
                container.restart()
                return
            except NotFound as exc:
                raise RuntimeError(f"Gluetun container not found: {self.container_name}") from exc
            except APIError as exc:
                logging.warning("Docker API error on restart (attempt %d): %s", attempt + 1, exc)
                time.sleep(2 ** attempt)
        raise RuntimeError("Failed to restart gluetun after retries")
