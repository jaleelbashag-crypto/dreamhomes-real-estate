"""Sales Portal blueprint. To merge into the main app:

    from sales_portal import sales_bp
    app.register_blueprint(sales_bp)
"""
from flask import Blueprint

sales_bp = Blueprint(
    "sales",
    __name__,
    url_prefix="/portal/sales",
    template_folder="templates",
    static_folder="static",
    static_url_path="/static",
)

from . import pages, api  # noqa: E402,F401  (registers the routes on sales_bp)
