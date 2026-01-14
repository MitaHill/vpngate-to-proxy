import docker
from docker.errors import APIError


class DockerHandler:
    def __init__(self, container_name: str):
        self.container_name = container_name
        self.client = docker.from_env()

    def restart(self) -> None:
        try:
            container = self.client.containers.get(self.container_name)
            container.restart()
        except APIError as exc:
            raise RuntimeError(f"Docker restart failed: {exc}")
