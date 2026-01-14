import logging


def watch_process(name: str, process) -> None:
    code = process.wait()
    logging.error("%s exited with code %s", name, code)
    raise RuntimeError(f"{name} exited with code {code}")
