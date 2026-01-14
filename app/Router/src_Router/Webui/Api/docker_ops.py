import docker
from docker.errors import APIError


class DockerOps:
    def __init__(self):
        self.client = docker.from_env()
        self.api = self.client.api

    def recreate_container(self, name: str, env_updates: dict, port: int | None = None):
        container = self.client.containers.get(name)
        attrs = container.attrs
        config = attrs.get("Config", {})
        host_cfg = attrs.get("HostConfig", {})

        image = config.get("Image")
        entrypoint = config.get("Entrypoint")
        cmd = config.get("Cmd")

        env_list = config.get("Env") or []
        env_map = {}
        for item in env_list:
            if "=" in item:
                key, value = item.split("=", 1)
                env_map[key] = value
        env_map.update(env_updates)
        new_env = [f"{k}={v}" for k, v in env_map.items()]

        port_bindings = host_cfg.get("PortBindings") or {}
        if port is not None:
            old_keys = list(port_bindings.keys())
            for key in old_keys:
                if key.endswith("/tcp") and "8388" in key:
                    port_bindings.pop(key, None)
            port_bindings[f"{port}/tcp"] = [{"HostIp": "", "HostPort": str(port)}]
        exposed_ports = list(port_bindings.keys())

        binds = host_cfg.get("Binds")
        if not binds:
            mounts = attrs.get("Mounts") or []
            rebuilt = []
            for mount in mounts:
                src = mount.get("Source")
                if mount.get("Type") == "volume":
                    src = mount.get("Name") or src
                dst = mount.get("Destination")
                if not src or not dst:
                    continue
                entry = f"{src}:{dst}"
                if not mount.get("RW", True):
                    entry = f"{entry}:ro"
                rebuilt.append(entry)
            binds = rebuilt or None
        cap_add = host_cfg.get("CapAdd")
        privileged = host_cfg.get("Privileged", False)
        restart_policy = host_cfg.get("RestartPolicy")
        network_mode = host_cfg.get("NetworkMode")

        host_config = self.api.create_host_config(
            binds=binds,
            port_bindings=port_bindings,
            privileged=privileged,
            cap_add=cap_add,
            restart_policy=restart_policy,
            network_mode=network_mode,
        )

        container.stop()
        container.remove()

        created = self.api.create_container(
            image=image,
            name=name,
            environment=new_env,
            entrypoint=entrypoint,
            command=cmd,
            host_config=host_config,
            ports=exposed_ports,
        )
        self.api.start(created.get("Id"))

    def restart(self, name: str):
        try:
            container = self.client.containers.get(name)
            container.restart()
        except APIError as exc:
            raise RuntimeError(f"Docker restart failed: {exc}")
