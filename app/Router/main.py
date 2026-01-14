import logging

from src_Router.Config.env import load_env
from src_Router.Config.settings import load_settings
from src_Router.AllNodes.syncer import AllNodesSyncer
from src_Router.Backup.syncer import BackupSyncer
from src_Router.DataBase.manager import DBManager
from src_Router.Dockerer.handler import DockerHandler
from src_Router.Log.setup import setup_logging
from src_Router.Maintain.loop import MaintenanceLoop
from src_Router.Maintain.state import TaskState
from src_Router.Monitor.monitor import Monitor
from src_Router.Probe.runner import ProbeRunner
from src_Router.Proxy.sslocal import start_ss_local
from src_Router.Proxy.watch import watch_process
from src_Router.Utils.threading import run_thread
from src_Router.WebServer.launcher import start_web


def main() -> None:
    load_env()
    settings = load_settings()
    setup_logging(settings.log_dir)

    ss_process = start_ss_local(
        settings.ss_server_host,
        settings.ss_server_port,
        settings.ss_local_host,
        settings.ss_local_port,
        settings.ss_password,
        settings.ss_cipher,
    )
    run_thread("SSLocalWatch", lambda: watch_process("ss-local", ss_process))
    run_thread("WebServer", start_web)

    db = DBManager(settings.db_path)
    docker_handler = DockerHandler(settings.gluetun_container)
    syncer = AllNodesSyncer(db, settings.vpngate_url)
    prober = ProbeRunner(
        db,
        settings.probe_timeout,
        settings.probe_attempts,
        settings.probe_workers,
    )
    backup = BackupSyncer(db, max_backups=10)
    monitor = Monitor(
        db,
        docker_handler,
        settings.ovpn_path,
        settings.test_url,
        settings.socks_host,
        settings.check_interval,
        settings.check_timeout,
        settings.fail_threshold,
        settings.cool_down,
    )
    state = TaskState()
    maintainer = MaintenanceLoop(
        syncer,
        prober,
        backup,
        settings.maintenance_interval,
        state,
    )

    run_thread("Monitor", monitor.run)
    maintainer.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Fatal error in main")
        raise
