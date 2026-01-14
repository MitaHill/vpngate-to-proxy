import base64

from flask import Flask, render_template, request, Response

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
                _, password = decoded.split(":", 1)
                if password == settings.web_password:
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
        return render_template("index.html")

    register_routes(app, settings)
    return app
