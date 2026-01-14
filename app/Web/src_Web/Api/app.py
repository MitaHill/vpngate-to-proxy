from flask import Flask, render_template

from .routes import register_routes


def create_app(settings) -> Flask:
    app = Flask(
        __name__,
        template_folder="/app/Web/templates",
        static_folder="/app/Web/static",
    )

    @app.get("/")
    def index():
        return render_template("index.html")

    register_routes(app, settings)
    return app
