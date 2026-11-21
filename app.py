"""EVGrid - Smart EV Charging Network. Run: python app.py"""
from flask import Flask, render_template, request

import utils
from config import Config
from models.db import close_db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.teardown_appcontext(close_db)
    app.before_request(utils.load_current_user)
    app.before_request(utils.check_csrf)
    app.jinja_env.globals.update(csrf=utils.csrf_field, csrf_token=utils.csrf_token)
    for name in ("hm", "dmy", "dmy_hm", "money", "kwh", "duration", "badge"):
        app.jinja_env.filters[name] = getattr(utils, name)

    from routes import (admin_routes, auth, billing_routes, charging_routes, maintenance_routes,
                        reservation_routes, station_routes, user_routes, vehicle_routes)
    for module in (auth, user_routes, vehicle_routes, station_routes, reservation_routes,
                   charging_routes, billing_routes, maintenance_routes, admin_routes):
        app.register_blueprint(module.bp)

    @app.after_request
    def no_store(resp):
        if request.endpoint != "static":
            resp.headers["Cache-Control"] = "no-store"  # don't show private pages after logout via Back button
        return resp

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="The page you are looking for does not exist."), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, message=getattr(e, "description", "Bad request.")), 400

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
