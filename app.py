"""GreenLeaf Grocers - Inventory & Sales Management System."""
import os
from flask import Flask, render_template, redirect, url_for
import database


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        DATABASE=database.DEFAULT_DB,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    if config:
        app.config.update(config)
    database.init_app(app)

    from routes import bp
    app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", msg="Page not found."), 404

    @app.errorhandler(413)
    def too_big(e):
        return render_template("error.html", msg="File too large (max 2 MB)."), 413

    @app.errorhandler(500)
    def server_error(e):
        return render_template("error.html", msg="Something went wrong. Please try again."), 500

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
