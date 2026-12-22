
import os
from urllib.parse import urlparse

from flask import Flask, Response, flash, jsonify, redirect, request, session, url_for

import config
from core.db import close_db, init_all_dbs
from core.i18n import TRANSLATIONS, inject_template_i18n, tr
from core.ui import inject_nav


def create_app():
    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

    # Shared hooks
    app.teardown_appcontext(close_db)
    app.context_processor(inject_template_i18n)
    app.context_processor(inject_nav)

    # Plug-in Registry
    if config.FEATURE_FLAGS.get("welcome"):
        from modules import welcome
        app.register_blueprint(welcome.bp)

    if config.FEATURE_FLAGS.get("customer"):
        from modules import customer
        app.register_blueprint(customer.bp)

    if config.FEATURE_FLAGS.get("owner"):
        from modules import owner
        app.register_blueprint(owner.bp)

    if config.FEATURE_FLAGS.get("nearby"):
        from modules import nearby
        app.register_blueprint(nearby.bp)

    if config.FEATURE_FLAGS.get("offers"):
        from modules import offers
        app.register_blueprint(offers.bp)

    qr_module_path = os.path.join(config.BASE_DIR, "modules", "qr_code.py")
    if config.FEATURE_FLAGS.get("qr") and os.path.isfile(qr_module_path):
        from modules import qr_code
        app.register_blueprint(qr_code.bp)

    # Build or safely upgrade database tables
    if config.FEATURE_FLAGS.get("approval", True):
        from modules import approval
        approval.init_approval(app)

    init_all_dbs()

    @app.route("/set_lang/<lang_code>")
    def set_lang(lang_code):
        if lang_code in TRANSLATIONS:
            session["lang"] = lang_code
        next_url = request.args.get("next", "")
        parsed = urlparse(next_url)
        if not next_url or parsed.scheme or parsed.netloc or not next_url.startswith("/") or next_url.startswith("//"):
            next_url = "/"
        return redirect(next_url)

    @app.route("/health")
    def health():
        return jsonify({
            "app": config.APP_NAME,
            "version": config.APP_VERSION,
            "features": config.FEATURE_FLAGS,
            "maps_mode": "directory_db" if not config.GOOGLE_MAPS_API_KEY else "google",
        })

    @app.errorhandler(413)
    def file_too_large(e):
        msg = tr("flash_file_too_large") if "flash_file_too_large" in TRANSLATIONS["en"] else "Max upload size is 5MB."
        flash(msg, "danger")
        return redirect(url_for("owner.dashboard") if "owner.dashboard" in app.view_functions else "/")

    # PWA endpoints for Android Install / Add to Home screen
    @app.route("/icon.svg")
    def app_icon():
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192">
          <rect width="192" height="192" rx="36" fill="#1e3a8a"/>
          <text x="50%" y="56%" font-size="96" text-anchor="middle" dominant-baseline="middle">👕</text>
        </svg>"""
        return Response(svg, mimetype="image/svg+xml")

    @app.route("/manifest.json")
    def manifest():
        return jsonify({
            "name": f"{config.APP_NAME} - Clothing Shop Inventory",
            "short_name": config.APP_NAME,
            "start_url": "/",
            "display": "standalone",
            "background_color": "#f3f4f6",
            "theme_color": "#1e3a8a",
            "icons": [{"src": "/icon.svg", "sizes": "192x192 512x512", "type": "image/svg+xml", "purpose": "any"}],
        })

    @app.route("/sw.js")
    def service_worker():
        js = """
        self.addEventListener('install', (e) => { self.skipWaiting(); });
        self.addEventListener('activate', (e) => { e.waitUntil(clients.claim()); });
        self.addEventListener('fetch', (e) => { e.respondWith(fetch(e.request)); });
        """
        return Response(js, mimetype="application/javascript")

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
