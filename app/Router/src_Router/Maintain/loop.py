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
            self.state.mark("all_nodes", "running")
            count_all = self.syncer.fetch_and_store()
            self.state.mark("all_nodes", "done", {"count": count_all})

            self.state.mark("enabled_nodes", "running")
            count_enabled = self.prober.probe_all()
            self.state.mark("enabled_nodes", "done", {"count": count_enabled})

            self.state.mark("backup_nodes", "running")
            count_backup = self.backup.sync()
            self.state.mark("backup_nodes", "done", {"count": count_backup})

            elapsed = time.monotonic() - start
            sleep_for = max(self.interval - elapsed, 0)
            logging.info("Maintenance cycle done in %.1fs, sleep %.1fs", elapsed, sleep_for)
            time.sleep(sleep_for)
