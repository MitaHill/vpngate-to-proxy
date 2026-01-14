import logging

from src_Router.Config.env import load_env
from src_Router.Config.settings import load_settings
from src_Router.DataBase.manager import DBManager
from src_Router.Dockerer.handler import DockerHandler
from src_Router.Fetcher.fetcher import Fetcher
from src_Router.Log.setup import setup_logging
from src_Router.Monitor.monitor import Monitor
from src_Router.Proxy.sslocal import start_ss_local
from src_Router.Proxy.watch import watch_process
from src_Router.Risk.client import ScamalyticsClient
from src_Router.Risk.filter import RiskFilter
from src_Router.Utils.threading import run_thread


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

    db = DBManager(settings.db_path)
    docker_handler = DockerHandler(settings.gluetun_container)
    risk_client = ScamalyticsClient(
        settings.scamalytics_url,
        settings.scamalytics_api_key,
        settings.scamalytics_timeout,
        settings.scamalytics_workers,
    )
    risk_filter = RiskFilter(
        risk_client,
        settings.scamalytics_max_score,
        settings.scamalytics_workers,
    )
    fetcher = Fetcher(
        db,
        settings.vpngate_url,
        settings.fetch_interval,
        settings.top_n,
        risk_filter,
    )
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

    run_thread("Fetcher", fetcher.run)
    monitor.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Fatal error in main")
        raise
