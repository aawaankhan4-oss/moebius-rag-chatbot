"""Local web interface for the knowledge chatbot. Run with:
    .\\venv\\Scripts\\python.exe app.py
then open http://127.0.0.1:5000 in a browser.
"""
import os
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import check_password_hash

import cloud_storage
import db_sync
from ask import AnswerError, ask_with_sources
from ingest import get_connection, init_db
from ingest_video import VIDEO_DIR
from watcher import start_watching

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
PASSWORD_HASH = os.environ["APP_PASSWORD_HASH"]

limiter = Limiter(get_remote_address, app=app, storage_uri="memory://")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("authenticated"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


@app.errorhandler(429)
def handle_rate_limit(e):
    return jsonify({"error": "Too many requests — please slow down and try again shortly."}), 429


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        if check_password_hash(PASSWORD_HASH, password):
            session.clear()
            session["authenticated"] = True
            session.permanent = True
            return redirect(url_for("index"))
        error = "Incorrect password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    return render_template("index.html")


@app.route("/media/<path:filename>")
@login_required
def media(filename):
    # If this file was uploaded to cloud storage (and its local copy
    # deleted to save disk space), redirect to a short-lived signed URL
    # instead of trying to serve it from disk.
    if cloud_storage.is_configured():
        conn = get_connection()
        row = conn.execute(
            "SELECT cloud_key FROM sources WHERE origin_path = ?",
            (str(VIDEO_DIR / filename),),
        ).fetchone()
        conn.close()
        if row and row[0]:
            return redirect(cloud_storage.get_presigned_url(row[0]))

    # send_from_directory rejects any attempt to escape VIDEO_DIR (e.g. "../"),
    # so a filename can't be used to read arbitrary files off the server.
    try:
        return send_from_directory(VIDEO_DIR, filename)
    except FileNotFoundError:
        abort(404)


@app.route("/api/ask", methods=["POST"])
@login_required
@limiter.limit("20 per minute")
def api_ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Question is required."}), 400

    try:
        result = ask_with_sources(question)
    except AnswerError as e:
        return jsonify({"error": str(e)}), e.status_code
    except Exception:
        app.logger.exception("Unexpected error while answering a question")
        return jsonify({"error": "Something went wrong on our end. Please try again."}), 500

    return jsonify(result)


# Runs on import, not just under `if __name__ == "__main__"` — a production
# server (gunicorn) imports this module and serves the `app` object directly
# without ever calling app.run(), so startup work has to happen here to run
# either way. Make sure the database schema exists even on a totally fresh
# install (no PDFs/videos/documents ingested yet) — otherwise the first
# question asked before anything is ingested crashes with "no such table".
#
# On a host with no persistent disk (e.g. Render's free tier), the database
# file itself doesn't survive a restart — so it's restored from the last B2
# snapshot *before* anything opens it. A no-op on a host with real persistent
# storage (Fly.io) or when B2 isn't configured at all.
db_sync.restore_db_from_b2()
init_db(get_connection())
start_watching()
db_sync.start_periodic_snapshots()

if __name__ == "__main__":
    # Local development only — in production, gunicorn serves `app` directly
    # (see Dockerfile) instead of using Flask's own dev server.
    app.run(debug=False, host="0.0.0.0", port=5000)
