import logging
import time


class MaintenanceLoop:
    def __init__(self, syncer, prober, backup, interval: int, state):
        self.syncer = syncer
        self.prober = prober
        self.backup = backup
        self.interval = interval
        self.state = state

    def run(self):
        while True:
            start = time.monotonic()
            self._run_step("all_nodes", self.syncer.fetch_and_store)
            self._run_step("enabled_nodes", self.prober.probe_all)
            self._run_step("backup_nodes", self.backup.sync)

            elapsed = time.monotonic() - start
            sleep_for = max(self.interval - elapsed, 0)
            logging.info("Maintenance cycle done in %.1fs, sleep %.1fs", elapsed, sleep_for)
            time.sleep(sleep_for)

    def _run_step(self, name: str, fn):
        self.state.mark(name, "running")
        try:
            count = fn()
        except Exception as exc:
            logging.exception("Maintenance step failed: %s", name)
            self.state.mark(name, "failed", {"error": str(exc)})
            return 0
        self.state.mark(name, "done", {"count": count})
        return count
