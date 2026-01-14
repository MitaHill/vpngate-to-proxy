import logging

from src_Router.Webui.Cfg.env import load_env
from src_Router.Webui.Cfg.settings import load_settings
from src_Router.Webui.Log.setup import setup_logging
from src_Router.Webui.Api.app import create_app


def main() -> None:
    load_env()
    settings = load_settings()
    setup_logging(settings.log_dir)

    app = create_app(settings)
    app.run(host=settings.host, port=settings.port)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Fatal error in web main")
        raise
