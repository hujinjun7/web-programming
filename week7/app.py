import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

import click
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    DATABASE=os.environ.get("BOARD_DB", str(Path(app.instance_path) / "board.db")),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("APP_HTTPS") == "1",
    MAX_CONTENT_LENGTH=16_384,
)
if app.config["SESSION_COOKIE_SECURE"] and not os.environ.get("SECRET_KEY"):
    raise RuntimeError("Set SECRET_KEY before starting the hosted service.")


def db():
    if "db" not in g:
        path = Path(app.config["DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    if connection := g.pop("db", None):
        connection.close()


def init_db():
    db().executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


@app.cli.command("init-db")
def init_command():
    init_db()
    click.echo("SQLite 준비 완료")


def valid_username(name):
    return re.fullmatch(r"[A-Za-z0-9_]{3,20}", name) is not None


@contextmanager
def account_change():
    connection = db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection


@app.cli.command("ensure-admin")
def ensure_admin():
    name = os.environ.get("BOARD_ADMIN_USERNAME", "")
    password = os.environ.get("BOARD_ADMIN_PASSWORD", "")
    if not valid_username(name) or not 12 <= len(password) <= 128:
        raise click.ClickException("Set a valid admin username and an independent 12–128 character password.")
    with account_change() as connection:
        existing = connection.execute("SELECT id, admin FROM users WHERE name=?", (name,)).fetchone()
        if existing and not existing["admin"]:
            raise click.ClickException("Choose a username that is not already registered.")
        if existing:
            connection.execute("UPDATE users SET password_hash=?, banned=0 WHERE id=?",
                               (generate_password_hash(password), existing["id"]))
        else:
            connection.execute("INSERT INTO users(name,password_hash,admin) VALUES(?,?,1)",
                               (name, generate_password_hash(password)))
    click.echo("관리자 준비 완료")


@app.before_request
def set_request_context():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    if request.method == "POST" and not hmac.compare_digest(
        session["csrf"].encode(), request.form.get("csrf", "").encode()
    ):
        abort(400, "양식이 만료되었습니다. 새로고침 후 다시 시도해 주세요.")
    user_id = session.get("user_id")
    g.user = db().execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone() if user_id else None
    if g.user and g.user["banned"]:
        session.clear()
        g.user = None
        flash("이 계정은 이용이 제한되었습니다.")


def require_user():
    if g.user is None:
        abort(403, "로그인이 필요합니다.")
    return g.user


def require_admin():
    if not require_user()["admin"]:
        abort(403, "관리자만 이용할 수 있습니다.")


@app.get("/")
def index():
    posts = db().execute(
        "SELECT posts.*, users.name FROM posts JOIN users ON users.id=posts.author_id "
        "WHERE posts.hidden=0 ORDER BY posts.id DESC LIMIT 100"
    ).fetchall()
    return render_template("board.html", page="feed", posts=posts)


@app.route("/register", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def auth():
    register = request.path == "/register"
    if request.method == "GET":
        return render_template("board.html", page="register" if register else "login")
    name = request.form.get("name", "").strip()
    password = request.form.get("password", "")
    if not valid_username(name) or not 8 <= len(password) <= 128:
        abort(400, "아이디는 영문, 숫자, 밑줄 3~20자이며 비밀번호는 8~128자입니다.")
    connection = db()
    if register:
        try:
            with connection:
                connection.execute("INSERT INTO users(name,password_hash) VALUES(?,?)",
                                   (name, generate_password_hash(password)))
        except sqlite3.IntegrityError:
            abort(409, "사용 중인 아이디입니다.")
        flash("가입했습니다. 로그인해 주세요.")
        return redirect("/login", code=303)
    user = connection.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
    if not user or user["banned"] or not check_password_hash(user["password_hash"], password):
        abort(401, "아이디 또는 비밀번호를 확인해 주세요.")
    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("index"), code=303)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"), code=303)


@app.post("/posts")
def publish():
    author = require_user()
    body = request.form.get("body", "").strip()
    if not 1 <= len(body) <= 300:
        abort(400, "게시글은 1~300자로 작성해 주세요.")
    with account_change() as connection:
        now = int(time.time())
        updated = connection.execute("UPDATE users SET last_post=? WHERE id=? AND banned=0 AND last_post<=?",
                                     (now, author["id"], now - 3))
        if updated.rowcount != 1:
            abort(429, "잠시 기다렸다가 다시 작성해 주세요.")
        connection.execute("INSERT INTO posts(author_id,body) VALUES(?,?)", (author["id"], body))
    return redirect(url_for("index"), code=303)


@app.post("/posts/<int:post_id>/delete")
def delete(post_id):
    user = require_user()
    with db() as connection:
        post = connection.execute("SELECT author_id FROM posts WHERE id=?", (post_id,)).fetchone()
        if post is None:
            abort(404)
        if post["author_id"] != user["id"]:
            abort(403)
        connection.execute("DELETE FROM posts WHERE id=?", (post_id,))
    return redirect(url_for("index"), code=303)


@app.post("/posts/<int:post_id>/report")
def report(post_id):
    user = require_user()
    reason = request.form.get("reason", "").strip()
    if not 1 <= len(reason) <= 100:
        abort(400, "신고 이유를 1~100자로 작성해 주세요.")
    with account_change() as connection:
        post = connection.execute("SELECT author_id FROM posts WHERE id=? AND hidden=0", (post_id,)).fetchone()
        if post is None:
            abort(404)
        if post["author_id"] == user["id"]:
            abort(400, "본인 글은 신고할 수 없습니다.")
        try:
            connection.execute("INSERT INTO reports(post_id,reporter_id,reason) VALUES(?,?,?)",
                               (post_id, user["id"], reason))
        except sqlite3.IntegrityError:
            abort(409, "이미 신고한 글입니다.")
    flash("신고를 보냈습니다.")
    return redirect(url_for("index"), code=303)


@app.get("/admin")
def admin():
    require_admin()
    query = request.args.get("q", "").strip()[:80]
    status = request.args.get("status", "all")
    if status not in {"all", "open", "closed"}:
        status = "all"
    term = "%" + query + "%"
    reports = db().execute(
        "SELECT reports.*, posts.body, posts.hidden, a.name AS author, b.name AS reporter "
        "FROM reports JOIN posts ON posts.id=reports.post_id "
        "JOIN users a ON a.id=posts.author_id JOIN users b ON b.id=reports.reporter_id "
        "WHERE (?='all' OR (?='open' AND reports.closed=0) OR (?='closed' AND reports.closed=1)) "
        "AND (posts.body LIKE ? OR reports.reason LIKE ? OR a.name LIKE ? OR b.name LIKE ?) "
        "ORDER BY reports.id DESC LIMIT 100",
        (status, status, status, term, term, term, term),
    ).fetchall()
    users = db().execute("SELECT id,name,banned,demo FROM users WHERE admin=0 ORDER BY id DESC LIMIT 100").fetchall()
    return render_template("board.html", page="admin", reports=reports, users=users, query=query, status=status)


@app.post("/admin/reports/<int:report_id>")
def resolve(report_id):
    require_admin()
    action = request.form.get("action")
    if action not in {"close", "hide"}:
        abort(400)
    with account_change() as connection:
        report = connection.execute("SELECT post_id FROM reports WHERE id=?", (report_id,)).fetchone()
        if report is None:
            abort(404)
        if action == "hide":
            connection.execute("UPDATE posts SET hidden=1 WHERE id=?", (report["post_id"],))
            connection.execute("UPDATE reports SET closed=1 WHERE post_id=?", (report["post_id"],))
        else:
            connection.execute("UPDATE reports SET closed=1 WHERE id=?", (report_id,))
    return redirect(url_for("admin"), code=303)


@app.post("/admin/users/<int:user_id>")
def ban(user_id):
    require_admin()
    choice = request.form.get("banned")
    if choice not in {"0", "1"}:
        abort(400)
    with db() as connection:
        updated = connection.execute("UPDATE users SET banned=? WHERE id=? AND admin=0", (int(choice), user_id))
        if updated.rowcount != 1:
            abort(404)
    return redirect(url_for("admin"), code=303)


@app.post("/admin/demo")
def demo():
    require_admin()
    action = request.form.get("action")
    with account_change() as connection:
        if action == "seed":
            demo_ids = []
            suffix = secrets.token_hex(4)
            for prefix in ("study_a_", "study_b_"):
                demo_ids.append(connection.execute("INSERT INTO users(name,password_hash,demo) VALUES(?,?,1)",
                                 (prefix + suffix, generate_password_hash(secrets.token_hex(24)))).lastrowid)
            post_id = connection.execute("INSERT INTO posts(author_id,body) VALUES(?,?)",
                                         (demo_ids[0], "[연습] 자료실에서 조용히 공부할 자리를 찾습니다.")).lastrowid
            connection.execute("INSERT INTO reports(post_id,reporter_id,reason) VALUES(?,?,?)",
                               (post_id, demo_ids[1], "[연습] 신고 처리 확인"))
        elif action == "clear":
            connection.execute("DELETE FROM users WHERE demo=1")
        else:
            abort(400)
    return redirect(url_for("admin"), code=303)


@app.get("/health")
def health():
    db().execute("SELECT 1 FROM posts LIMIT 1")
    return {"status": "ok"}
