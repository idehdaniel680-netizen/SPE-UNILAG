import os
import secrets
from dotenv import load_dotenv

load_dotenv()

from datetime import datetime
from functools import wraps

import cloudinary
import cloudinary.uploader

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, abort, render_template_string
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from flask_wtf.csrf import CSRFProtect, generate_csrf
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "local-development-only-change-me"),
    SQLALCHEMY_DATABASE_URI=os.getenv(
        "DATABASE_URL", "sqlite:///spe_unilag.db"
    ).replace("postgres://", "postgresql://", 1),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SQLALCHEMY_ENGINE_OPTIONS={
        "pool_pre_ping": True,
        "pool_recycle": 300
    },
    MAX_CONTENT_LENGTH=15 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.getenv("VERCEL", "").lower() == "1"
        or os.getenv("FLASK_ENV") == "production"
    ),
)

# Railway PostgreSQL configuration
if (
    app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql://")
    and "+psycopg" not in app.config["SQLALCHEMY_DATABASE_URI"]
):
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        app.config["SQLALCHEMY_DATABASE_URI"].replace(
            "postgresql://", "postgresql+psycopg://", 1
        )
    )

# Cloudinary configuration
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True,
)

db = SQLAlchemy(app)
csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"


# =========================================================
# DATABASE MODELS
# =========================================================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(
        db.String(150), unique=True, nullable=False, index=True
    )
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):
        return self.is_active_account


class SiteSetting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(
        db.String(100), unique=True, nullable=False, index=True
    )
    value = db.Column(db.Text, default="")


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(80), default="Chapter News")
    excerpt = db.Column(db.String(300), default="")
    body = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    event_date = db.Column(db.String(100), default="")
    location = db.Column(db.String(180), default="")
    description = db.Column(db.Text, default="")
    image = db.Column(db.String(500), default="")


class Executive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(120), nullable=False)
    image = db.Column(db.String(500), default="")
    bio = db.Column(db.Text, default="")


class Publication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(220), nullable=False)
    authors = db.Column(db.String(250), default="")
    category = db.Column(db.String(100), default="Research")
    summary = db.Column(db.Text, default="")
    file_url = db.Column(db.String(600), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# =========================================================
# LOGIN AND ADMIN AUTHENTICATION
# =========================================================

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return fn(*args, **kwargs)

    return wrapped


# =========================================================
# CLOUDINARY UPLOAD FUNCTION
# =========================================================

def upload_media(file, resource_type="image", folder="spe-unilag"):
    """Upload files to Cloudinary."""

    if not file or not file.filename:
        return ""

    if not all([
        os.getenv("CLOUDINARY_CLOUD_NAME"),
        os.getenv("CLOUDINARY_API_KEY"),
        os.getenv("CLOUDINARY_API_SECRET")
    ]):
        raise ValueError(
            "Cloudinary is not configured. Add the three Cloudinary "
            "environment variables first."
        )

    allowed = (
        {"png", "jpg", "jpeg", "webp", "gif"}
        if resource_type == "image"
        else {"pdf"}
    )

    ext = (
        file.filename.rsplit(".", 1)[-1].lower()
        if "." in file.filename else ""
    )

    if ext not in allowed:
        raise ValueError(
            "Unsupported file type. Allowed: "
            + ", ".join(sorted(allowed))
        )

    result = cloudinary.uploader.upload(
        file,
        folder=folder,
        resource_type=resource_type,
        use_filename=False,
        unique_filename=True
    )

    return result.get("secure_url", "")


# =========================================================
# WEBSITE SETTINGS
# =========================================================

def get_setting(key, default=""):
    row = SiteSetting.query.filter_by(key=key).first()

    return (
        row.value
        if row and row.value is not None
        else default
    )


def set_setting(key, value):
    row = SiteSetting.query.filter_by(key=key).first()

    if row is None:
        row = SiteSetting(key=key)
        db.session.add(row)

    row.value = value or ""


DEFAULT_SETTINGS = {
    "site_name": "SPE UNILAG",
    "tagline": "Society of Petroleum Engineers",

    "logo_url": "",
    "favicon_url": "",

    "primary_color": "#071a2c",
    "accent_color": "#f47b35",

    "hero_title": "Engineering the energy future.",
    "hero_subtitle": (
        "A community of curious minds, emerging professionals "
        "and future energy leaders shaping what comes next."
    ),
    "hero_image_url": "",
    "purpose_image_url": "",

    "welcome_title": "More than a chapter. A launchpad.",
    "welcome_text": (
        "SPE UNILAG connects students to the knowledge, people "
        "and opportunities shaping the energy industry."
    ),

    "about_history": (
        "The SPE UNILAG Student Chapter brings together students "
        "interested in petroleum engineering and the wider energy industry."
    ),

    "mission": (
        "To empower students through technical learning, "
        "professional development, research and collaboration."
    ),

    "vision": (
        "To develop responsible, innovative and industry-ready "
        "future energy professionals."
    ),

    "contact_email": "",
    "contact_phone": "",
    "contact_address": "University of Lagos, Akoka, Lagos, Nigeria",

    "instagram_url": "",
    "linkedin_url": "",
    "x_url": "",

    "footer_text": (
        "Building the next generation of energy leaders through "
        "knowledge, collaboration and innovation."
    ),

    "stat_one_value": "01",
    "stat_one_label": "One community",

    "stat_two_value": "04",
    "stat_two_label": "Areas of focus",

    "stat_three_value": "∞",
    "stat_three_label": "Possibilities ahead",
}


@app.context_processor
def inject_globals():

    settings = dict(DEFAULT_SETTINGS)

    try:
        for row in SiteSetting.query.all():
            settings[row.key] = row.value

    except Exception:
        db.session.rollback()

    return {
        "year": datetime.utcnow().year,
        "site": settings
    }


# =========================================================
# PUBLIC WEBSITE ROUTES
# =========================================================

@app.route("/")
def index():

    return render_template(
        "index.html",
        posts=Post.query.order_by(
            Post.created_at.desc()
        ).limit(3).all(),

        events=Event.query.order_by(
            Event.id.desc()
        ).limit(3).all(),

        executives=Executive.query.order_by(
            Executive.id.asc()
        ).limit(4).all()
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/executives")
def executives():

    return render_template(
        "executives.html",
        executives=Executive.query.order_by(
            Executive.id.asc()
        ).all()
    )


@app.route("/events")
def events():

    return render_template(
        "events.html",
        events=Event.query.order_by(
            Event.id.desc()
        ).all()
    )


@app.route("/blog")
def blog():

    return render_template(
        "blog.html",
        posts=Post.query.order_by(
            Post.created_at.desc()
        ).all()
    )


@app.route("/blog/<int:post_id>")
def post_detail(post_id):

    return render_template(
        "post.html",
        post=Post.query.get_or_404(post_id)
    )


@app.route("/publications")
def publications():

    return render_template(
        "publications.html",
        publications=Publication.query.order_by(
            Publication.created_at.desc()
        ).all()
    )


@app.route("/contact", methods=["GET", "POST"])
def contact():

    if request.method == "POST":
        flash(
            "Thanks for reaching out. The SPE UNILAG team will get back to you.",
            "success"
        )

        return redirect(url_for("contact"))

    return render_template("contact.html")


# =========================================================
# MEMBER REGISTRATION AND LOGIN
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 8:

            flash(
                "Enter your name and email, and use a password "
                "of at least 8 characters.",
                "error"
            )

        elif User.query.filter_by(email=email).first():

            flash(
                "An account with that email already exists.",
                "error"
            )

        else:

            user = User(name=name, email=email)
            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            login_user(user)

            flash(
                "Your member account has been created.",
                "success"
            )

            return redirect(url_for("index"))

    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        user = User.query.filter_by(
            email=request.form.get("email", "").lower().strip()
        ).first()

        if (
            user
            and user.check_password(request.form.get("password", ""))
            and user.is_active_account
        ):

            login_user(user)

            return redirect(
                url_for("admin_dashboard")
                if user.is_admin
                else url_for("index")
            )

        flash("Email or password is incorrect.", "error")

    return render_template("auth.html", mode="login")


# =========================================================
# TEMPORARY ADMIN PASSWORD RESET ROUTE
# REMOVE THIS ROUTE AFTER SUCCESSFUL PASSWORD RESET
# =========================================================

@app.route("/reset-first-admin-password", methods=["GET", "POST"])
def reset_first_admin_password():

    reset_token = os.getenv("ADMIN_RESET_TOKEN")

    # The route will not work unless the token exists in Vercel.
    if not reset_token:
        abort(404)

    if request.method == "POST":

        supplied_token = request.form.get("token", "")

        if not secrets.compare_digest(supplied_token, reset_token):
            abort(403)

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if len(password) < 12:
            return "Password must be at least 12 characters.", 400

        user = User.query.filter_by(
            email=email,
            is_admin=True
        ).first()

        if user is None:
            abort(404)

        try:

            # Generate the password hash using the deployed app's
            # own Werkzeug installation.
            user.set_password(password)

            db.session.commit()

            return (
                "Administrator password updated successfully. "
                "You can now sign in. Remove this temporary route "
                "and ADMIN_RESET_TOKEN immediately."
            )

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Temporary administrator password reset failed"
            )

            return (
                "Password reset failed. "
                "Check the Vercel runtime logs."
            ), 500

    return render_template_string(
        """
        <!doctype html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>Reset administrator password</title>
        </head>

        <body style="
            font-family: Arial, sans-serif;
            max-width: 440px;
            margin: 50px auto;
            padding: 20px;
        ">

            <h2>Reset SPE UNILAG administrator password</h2>

            <form method="post">

                <input
                    type="hidden"
                    name="csrf_token"
                    value="{{ csrf_token }}"
                >

                <p>
                    <label>
                        Setup token<br>
                        <input
                            type="password"
                            name="token"
                            required
                            style="width:100%;padding:10px"
                        >
                    </label>
                </p>

                <p>
                    <label>
                        Administrator email<br>
                        <input
                            type="email"
                            name="email"
                            required
                            style="width:100%;padding:10px"
                        >
                    </label>
                </p>

                <p>
                    <label>
                        New password (at least 12 characters)<br>
                        <input
                            type="password"
                            name="password"
                            minlength="12"
                            required
                            style="width:100%;padding:10px"
                        >
                    </label>
                </p>

                <button type="submit" style="padding:10px 16px">
                    Update password
                </button>

            </form>

        </body>
        </html>
        """,
        csrf_token=generate_csrf()
    )


@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash("You have been logged out.", "success")

    return redirect(url_for("index"))


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin")
@admin_required
def admin_dashboard():

    return render_template(
        "admin/dashboard.html",
        posts=Post.query.count(),
        events=Event.query.count(),
        executives=Executive.query.count(),
        publications=Publication.query.count(),
        members=User.query.count()
    )


# =========================================================
# ADMIN WEBSITE SETTINGS
# =========================================================

@app.route("/admin/website", methods=["GET", "POST"])
@admin_required
def admin_website():

    if request.method == "POST":

        fields = [
            "site_name", "tagline", "primary_color", "accent_color",
            "hero_title", "hero_subtitle", "welcome_title",
            "welcome_text", "about_history", "mission", "vision",
            "contact_email", "contact_phone", "contact_address",
            "instagram_url", "linkedin_url", "x_url", "footer_text",
            "stat_one_value", "stat_one_label",
            "stat_two_value", "stat_two_label",
            "stat_three_value", "stat_three_label"
        ]

        for key in fields:
            set_setting(key, request.form.get(key, "").strip())

        try:

            for field, key in [
                ("logo", "logo_url"),
                ("favicon", "favicon_url"),
                ("hero_image", "hero_image_url"),
                ("purpose_image", "purpose_image_url")
            ]:

                uploaded = upload_media(
                    request.files.get(field),
                    "image",
                    "spe-unilag/branding"
                )

                if uploaded:
                    set_setting(key, uploaded)

            db.session.commit()

            flash(
                "Website settings saved. Your public website now "
                "uses the updated content.",
                "success"
            )

            return redirect(url_for("admin_website"))

        except ValueError as exc:

            db.session.rollback()
            flash(str(exc), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Website settings upload failed")

            flash(
                "We couldn't save the settings. Check your "
                "Cloudinary configuration and try again.",
                "error"
            )

    settings = dict(DEFAULT_SETTINGS)

    for row in SiteSetting.query.all():
        settings[row.key] = row.value

    return render_template(
        "admin/website.html",
        settings=settings
    )


# =========================================================
# ADMIN ACCOUNT SETTINGS
# =========================================================

@app.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def admin_settings():

    if request.method == "POST":

        action = request.form.get("action")

        if action == "profile":

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").lower().strip()

            if not name or not email:

                flash("Name and email are required.", "error")

            elif User.query.filter(
                User.email == email,
                User.id != current_user.id
            ).first():

                flash("That email address is already in use.", "error")

            else:

                current_user.name = name
                current_user.email = email

                db.session.commit()

                flash("Profile updated.", "success")

                return redirect(url_for("admin_settings"))

        elif action == "password":

            old = request.form.get("current_password", "")
            new = request.form.get("new_password", "")

            if not current_user.check_password(old):

                flash("Your current password is incorrect.", "error")

            elif len(new) < 12:

                flash(
                    "Use at least 12 characters for your new password.",
                    "error"
                )

            elif new != request.form.get("confirm_password", ""):

                flash("The new passwords do not match.", "error")

            else:

                current_user.set_password(new)

                db.session.commit()

                flash("Password changed successfully.", "success")

                return redirect(url_for("admin_settings"))

    return render_template("admin/settings.html")


# =========================================================
# ADMINISTRATOR MANAGEMENT
# =========================================================

@app.route("/admin/administrators", methods=["GET", "POST"])
@admin_required
def admin_administrators():

    if request.method == "POST":

        email = request.form.get("email", "").lower().strip()

        member = User.query.filter_by(email=email).first()

        if not member:

            flash(
                "No registered account has that email. "
                "Ask them to register first.",
                "error"
            )

        elif member.is_admin:

            flash(
                "That account is already an administrator.",
                "info"
            )

        else:

            member.is_admin = True

            db.session.commit()

            flash(
                f"{member.name} now has administrator access.",
                "success"
            )

        return redirect(url_for("admin_administrators"))

    return render_template(
        "admin/administrators.html",
        admins=User.query.filter_by(
            is_admin=True
        ).order_by(User.created_at.asc()).all()
    )


@app.route(
    "/admin/administrators/<int:user_id>/deactivate",
    methods=["POST"]
)
@admin_required
def deactivate_administrator(user_id):

    target = User.query.get_or_404(user_id)

    if target.id == current_user.id:

        flash(
            "You cannot remove your own administrator access here.",
            "error"
        )

    elif User.query.filter_by(is_admin=True).count() <= 1:

        flash(
            "At least one administrator must remain.",
            "error"
        )

    else:

        target.is_admin = False

        db.session.commit()

        flash("Administrator access removed.", "success")

    return redirect(url_for("admin_administrators"))


# =========================================================
# BLOG POST MANAGEMENT
# =========================================================

def save_post(item=None):

    item = item or Post()

    item.title = request.form.get("title", "").strip()
    item.category = request.form.get(
        "category", "Chapter News"
    ).strip()
    item.excerpt = request.form.get("excerpt", "").strip()
    item.body = request.form.get("body", "").strip()

    image = upload_media(request.files.get("image"))

    if image:
        item.image = image

    if not item.title or not item.body:
        raise ValueError("Article title and content are required.")

    if item.id is None:
        db.session.add(item)

    db.session.commit()


@app.route("/admin/posts", methods=["GET", "POST"])
@admin_required
def admin_posts():

    if request.method == "POST":

        try:

            save_post()

            flash("Article published.", "success")

            return redirect(url_for("admin_posts"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Post save failed")

            flash(
                "Could not save article. Check Cloudinary settings.",
                "error"
            )

    return render_template(
        "admin/posts.html",
        items=Post.query.order_by(
            Post.created_at.desc()
        ).all()
    )


@app.route("/admin/posts/<int:item_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_post(item_id):

    item = Post.query.get_or_404(item_id)

    if request.method == "POST":

        try:

            save_post(item)

            flash("Article updated.", "success")

            return redirect(url_for("admin_posts"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Post update failed")

            flash("Could not update article.", "error")

    return render_template(
        "admin/edit_item.html",
        kind="article",
        item=item
    )


@app.route("/admin/posts/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_post(item_id):

    db.session.delete(Post.query.get_or_404(item_id))
    db.session.commit()

    flash("Article deleted.", "success")

    return redirect(url_for("admin_posts"))


# =========================================================
# EVENT MANAGEMENT
# =========================================================

def save_event(item=None):

    item = item or Event()

    item.title = request.form.get("title", "").strip()
    item.event_date = request.form.get("event_date", "").strip()
    item.location = request.form.get("location", "").strip()
    item.description = request.form.get("description", "").strip()

    image = upload_media(request.files.get("image"))

    if image:
        item.image = image

    if not item.title:
        raise ValueError("Event title is required.")

    if item.id is None:
        db.session.add(item)

    db.session.commit()


@app.route("/admin/events", methods=["GET", "POST"])
@admin_required
def admin_events():

    if request.method == "POST":

        try:

            save_event()

            flash("Event saved.", "success")

            return redirect(url_for("admin_events"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Event save failed")

            flash("Could not save event.", "error")

    return render_template(
        "admin/events.html",
        items=Event.query.order_by(Event.id.desc()).all()
    )


@app.route("/admin/events/<int:item_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_event(item_id):

    item = Event.query.get_or_404(item_id)

    if request.method == "POST":

        try:

            save_event(item)

            flash("Event updated.", "success")

            return redirect(url_for("admin_events"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Event update failed")

            flash("Could not update event.", "error")

    return render_template(
        "admin/edit_item.html",
        kind="event",
        item=item
    )


@app.route("/admin/events/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_event(item_id):

    db.session.delete(Event.query.get_or_404(item_id))
    db.session.commit()

    flash("Event deleted.", "success")

    return redirect(url_for("admin_events"))


# =========================================================
# EXECUTIVE MANAGEMENT
# =========================================================

def save_executive(item=None):

    item = item or Executive()

    item.name = request.form.get("name", "").strip()
    item.role = request.form.get("role", "").strip()
    item.bio = request.form.get("bio", "").strip()

    image = upload_media(request.files.get("image"))

    if image:
        item.image = image

    if not item.name or not item.role:
        raise ValueError("Executive name and role are required.")

    if item.id is None:
        db.session.add(item)

    db.session.commit()


@app.route("/admin/executives", methods=["GET", "POST"])
@admin_required
def admin_executives():

    if request.method == "POST":

        try:

            save_executive()

            flash("Executive profile saved.", "success")

            return redirect(url_for("admin_executives"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Executive save failed")

            flash("Could not save profile.", "error")

    return render_template(
        "admin/executives.html",
        items=Executive.query.order_by(Executive.id.asc()).all()
    )


@app.route(
    "/admin/executives/<int:item_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_executive(item_id):

    item = Executive.query.get_or_404(item_id)

    if request.method == "POST":

        try:

            save_executive(item)

            flash("Executive profile updated.", "success")

            return redirect(url_for("admin_executives"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Executive update failed")

            flash("Could not update profile.", "error")

    return render_template(
        "admin/edit_item.html",
        kind="executive",
        item=item
    )


@app.route(
    "/admin/executives/<int:item_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_executive(item_id):

    db.session.delete(Executive.query.get_or_404(item_id))
    db.session.commit()

    flash("Executive profile deleted.", "success")

    return redirect(url_for("admin_executives"))


# =========================================================
# PUBLICATION MANAGEMENT
# =========================================================

@app.route("/admin/publications", methods=["GET", "POST"])
@admin_required
def admin_publications():

    if request.method == "POST":

        try:

            item = Publication(
                title=request.form.get("title", "").strip(),
                authors=request.form.get("authors", "").strip(),
                category=request.form.get(
                    "category", "Research"
                ).strip(),
                summary=request.form.get("summary", "").strip()
            )

            item.file_url = upload_media(
                request.files.get("document"),
                "raw",
                "spe-unilag/publications"
            )

            if not item.title:
                raise ValueError("Publication title is required.")

            db.session.add(item)
            db.session.commit()

            flash("Publication added.", "success")

            return redirect(url_for("admin_publications"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Publication upload failed")

            flash(
                "Could not upload publication. Check Cloudinary settings.",
                "error"
            )

    return render_template(
        "admin/publications.html",
        items=Publication.query.order_by(
            Publication.created_at.desc()
        ).all()
    )


@app.route(
    "/admin/publications/<int:item_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_publication(item_id):

    item = Publication.query.get_or_404(item_id)

    if request.method == "POST":

        try:

            item.title = request.form.get("title", "").strip()
            item.authors = request.form.get("authors", "").strip()
            item.category = request.form.get(
                "category", "Research"
            ).strip()
            item.summary = request.form.get("summary", "").strip()

            url = upload_media(
                request.files.get("document"),
                "raw",
                "spe-unilag/publications"
            )

            if url:
                item.file_url = url

            if not item.title:
                raise ValueError("Publication title is required.")

            db.session.commit()

            flash("Publication updated.", "success")

            return redirect(url_for("admin_publications"))

        except ValueError as e:

            flash(str(e), "error")

        except Exception:

            db.session.rollback()

            app.logger.exception("Publication update failed")

            flash("Could not update publication.", "error")

    return render_template(
        "admin/edit_item.html",
        kind="publication",
        item=item
    )


@app.route(
    "/admin/publications/<int:item_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_publication(item_id):

    db.session.delete(Publication.query.get_or_404(item_id))
    db.session.commit()

    flash("Publication deleted.", "success")

    return redirect(url_for("admin_publications"))


# =========================================================
# ERROR HANDLERS
# =========================================================

@app.errorhandler(403)
def forbidden(_):

    return render_template(
        "error.html",
        code=403,
        message="You don't have permission to view this page."
    ), 403


# =========================================================
# DATABASE INITIALIZATION
# =========================================================

with app.app_context():

    try:

        db.create_all()

    except Exception:

        app.logger.exception(
            "Database initialization failed; check DATABASE_URL "
            "and Railway network access."
        )


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv("FLASK_DEBUG") == "1"
    )
