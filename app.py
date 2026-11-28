import os
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "data" / "plateforme.db"
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp", "doc", "docx", "ppt", "pptx"}
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-moi-cle-secrete-en-production")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DATABASE.parent.mkdir(parents=True, exist_ok=True)

CATEGORIES = ["Informatique", "Formations", "Ressources", "Opportunités", "Projets", "Actualités"]

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        slug TEXT NOT NULL,
        category TEXT NOT NULL,
        excerpt TEXT NOT NULL,
        content TEXT NOT NULL,
        image TEXT,
        attachment TEXT,
        published INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)
    count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        username = os.environ.get("ADMIN_USERNAME", "admin")
        password = os.environ.get("ADMIN_PASSWORD", "ChangeMoi123!")
        db.execute("INSERT INTO users(username, password_hash) VALUES (?, ?)",
                   (username, generate_password_hash(password)))
    post_count = db.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    if post_count == 0:
        examples = [
            ("Bienvenue sur notre plateforme", "bienvenue-sur-notre-plateforme", "Actualités",
             "Un espace consacré au savoir, à la technologie et aux opportunités.",
             "Bienvenue ! Cette plateforme rassemble des articles, des formations, des ressources numériques et des opportunités. Connectez-vous régulièrement pour découvrir les nouvelles publications.", 1),
            ("Apprendre les bases du développement web", "bases-du-developpement-web", "Formations",
             "Découvrez les technologies fondamentales du Web.",
             "Le développement web repose notamment sur HTML pour structurer les pages, CSS pour les mettre en forme et JavaScript pour ajouter de l'interactivité. Python et ses frameworks peuvent ensuite servir à construire la partie serveur.", 1),
            ("Trouver des ressources numériques utiles", "ressources-numeriques-utiles", "Ressources",
             "Une rubrique pour organiser les documents et supports d'apprentissage.",
             "La rubrique Ressources accueillera des supports de cours, des guides, des documents PDF et d'autres fichiers utiles. Les fichiers doivent être libres de diffusion ou publiés avec autorisation.", 1),
        ]
        db.executemany("""INSERT INTO posts(title,slug,category,excerpt,content,published,created_at)
                          VALUES(?,?,?,?,?,?,?)""",
                       [(*p, datetime.now().strftime("%Y-%m-%d %H:%M")) for p in examples])
    db.commit()
    db.close()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Connectez-vous pour accéder à l'administration.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.context_processor
def inject_globals():
    return {"categories": CATEGORIES}

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sql = "SELECT * FROM posts WHERE published=1"
    params = []
    if q:
        sql += " AND (title LIKE ? OR excerpt LIKE ? OR content LIKE ?)"
        params += [f"%{q}%"] * 3
    if category in CATEGORIES:
        sql += " AND category=?"
        params.append(category)
    sql += " ORDER BY id DESC"
    posts = get_db().execute(sql, params).fetchall()
    return render_template("index.html", posts=posts, q=q, selected_category=category)

@app.route("/article/<int:post_id>")
def article(post_id):
    post = get_db().execute("SELECT * FROM posts WHERE id=? AND published=1", (post_id,)).fetchone()
    if post is None:
        abort(404)
    return render_template("article.html", post=post)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Identifiants incorrects.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Vous êtes déconnecté.", "success")
    return redirect(url_for("index"))

@app.route("/admin")
@admin_required
def dashboard():
    posts = get_db().execute("SELECT * FROM posts ORDER BY id DESC").fetchall()
    return render_template("admin.html", posts=posts)

@app.route("/admin/nouveau", methods=["GET", "POST"])
@admin_required
def new_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "")
        excerpt = request.form.get("excerpt", "").strip()
        content = request.form.get("content", "").strip()
        if not title or category not in CATEGORIES or not excerpt or not content:
            flash("Remplissez tous les champs obligatoires.", "danger")
            return render_template("post_form.html", post=None)
        image = save_upload("image")
        attachment = save_upload("attachment")
        slug = "-".join(title.lower().split())[:80]
        get_db().execute("""INSERT INTO posts(title,slug,category,excerpt,content,image,attachment,published,created_at)
                            VALUES(?,?,?,?,?,?,?,?,?)""",
                         (title, slug, category, excerpt, content, image, attachment, 1,
                          datetime.now().strftime("%Y-%m-%d %H:%M")))
        get_db().commit()
        flash("Publication créée.", "success")
        return redirect(url_for("dashboard"))
    return render_template("post_form.html", post=None)

def save_upload(field):
    file = request.files.get(field)
    if file and file.filename and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{filename}"
        file.save(UPLOAD_DIR / unique_name)
        return unique_name
    return None

@app.route("/admin/modifier/<int:post_id>", methods=["GET", "POST"])
@admin_required
def edit_post(post_id):
    db = get_db()
    post = db.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if post is None:
        abort(404)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "")
        excerpt = request.form.get("excerpt", "").strip()
        content = request.form.get("content", "").strip()
        if not title or category not in CATEGORIES or not excerpt or not content:
            flash("Remplissez tous les champs obligatoires.", "danger")
            return render_template("post_form.html", post=post)
        image = save_upload("image") or post["image"]
        attachment = save_upload("attachment") or post["attachment"]
        db.execute("""UPDATE posts SET title=?,slug=?,category=?,excerpt=?,content=?,image=?,attachment=? WHERE id=?""",
                   (title, "-".join(title.lower().split())[:80], category, excerpt, content, image, attachment, post_id))
        db.commit()
        flash("Publication modifiée.", "success")
        return redirect(url_for("dashboard"))
    return render_template("post_form.html", post=post)

@app.route("/admin/supprimer/<int:post_id>", methods=["POST"])
@admin_required
def delete_post(post_id):
    db = get_db()
    db.execute("DELETE FROM posts WHERE id=?", (post_id,))
    db.commit()
    flash("Publication supprimée.", "success")
    return redirect(url_for("dashboard"))

@app.route("/a-propos")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        flash("Merci ! Votre formulaire a été reçu dans cette démonstration. La livraison réelle des messages sera ajoutée lors du déploiement.", "success")
        return redirect(url_for("contact"))
    return render_template("contact.html")

@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404

init_db()

if __name__ == "__main__":
    app.run(debug=True)
