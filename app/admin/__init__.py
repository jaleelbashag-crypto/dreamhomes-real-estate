
from flask import Flask


def create_app():
    app = Flask(__name__)

    # Temporary development secret key
    app.config["SECRET_KEY"] = "change-this-development-key"

    return app
