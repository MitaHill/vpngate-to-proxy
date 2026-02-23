import base64
import hmac

from flask import Flask, render_template, request, Response, redirect

from .routes import register_routes


def create_app(settings) -> Flask:
    app = Flask(
        __name__,
        template_folder="/app/Router/Pages",
        static_folder="/app/Router/Assets",
        static_url_path="/static",
    )

    @app.before_request
    def require_auth():
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            encoded = auth.split(" ", 1)[1].strip()
            try:
                decoded = base64.b64decode(encoded).decode("utf-8")
                username, password = decoded.split(":", 1)
                if hmac.compare_digest(username, settings.web_username) and hmac.compare_digest(
                    password,
                    settings.web_password,
                ):
                    return None
            except Exception:
                pass
        return Response(
            "Unauthorized",
            401,
            {"WWW-Authenticate": 'Basic realm="VPNGate Dashboard"'},
        )

    @app.get("/")
    def index():
        return redirect("/nodes/enabled")

    @app.get("/nodes")
    def nodes_root():
        return redirect("/nodes/enabled")

    @app.get("/nodes/all")
    def all_nodes_page():
        return render_template("Nodes/all.html", active="nodes_all", page_title="全部节点")

    @app.get("/nodes/enabled")
    def enabled_nodes_page():
        return render_template(
            "Nodes/enabled.html",
            active="nodes_enabled",
            page_title="可用节点",
        )

    @app.get("/backup-nodes")
    def backup_nodes_page():
        return render_template(
            "Backup/list.html",
            active="backup",
            page_title="备用节点列表",
        )

    @app.get("/standby-policy")
    def standby_page():
        return render_template(
            "Settings/standby.html",
            active="standby",
            page_title="备用节点策略",
        )

    @app.get("/shadowsocks")
    def shadowsocks_page():
        return render_template(
            "Settings/shadowsocks.html",
            active="ss",
            page_title="Shadowsocks 配置",
        )

    @app.get("/gluetun-status")
    def gluetun_page():
        return render_template(
            "Status/gluetun.html",
            active="status",
            page_title="Gluetun 状态",
        )

    register_routes(app, settings)
    return app
