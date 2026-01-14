import logging
import os
import threading


def run_thread(name: str, target):
    def runner():
        try:
            target()
        except Exception:
            logging.exception("Fatal error in %s", name)
            os._exit(1)

    thread = threading.Thread(target=runner, name=name, daemon=True)
    thread.start()
    return thread
