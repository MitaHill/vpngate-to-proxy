import logging
import shutil
import subprocess
import time


def start_ss_local(
    server_host: str,
    server_port: int,
    local_host: str,
    local_port: int,
    password: str,
    cipher: str,
) -> subprocess.Popen:
    binary = shutil.which("ss-local")
    if not binary:
        raise RuntimeError("ss-local binary not found in PATH")

    if not password:
        raise RuntimeError("SHADOWSOCKS_PASSWORD is required")

    cmd = [
        binary,
        "-s",
        server_host,
        "-p",
        str(server_port),
        "-b",
        local_host,
        "-l",
        str(local_port),
        "-k",
        password,
        "-m",
        cipher,
    ]
    logging.info(
        "Starting ss-local: server=%s:%s local=%s:%s cipher=%s",
        server_host,
        server_port,
        local_host,
        local_port,
        cipher,
    )
    process = subprocess.Popen(cmd)
    time.sleep(1)
    if process.poll() is not None:
        raise RuntimeError("ss-local exited immediately")
    return process
