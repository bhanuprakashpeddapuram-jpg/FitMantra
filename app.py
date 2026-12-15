
import razorpay
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from flask_mail import Mail, Message
from datetime import date

from dateutil.relativedelta import relativedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
from datetime import date, datetime
import mysql.connector
from flask import jsonify
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv
import os
import re
from flask import make_response
from flask import request, jsonify
from datetime import timedelta
from datetime import timedelta, datetime
import traceback

# Load environment variables
load_dotenv()


# Create Flask application
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
app.secret_key = os.getenv("SECRET_KEY")
# Razorpay configuration
razorpay_client = razorpay.Client(
    auth=(
        os.getenv("RAZORPAY_KEY_ID"),
        os.getenv("RAZORPAY_KEY_SECRET")
    )
)
csrf = CSRFProtect(app)
bcrypt = Bcrypt(app)
# Session security
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30)
)

# Gmail configuration
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 465
app.config["MAIL_USE_TLS"] = False
app.config["MAIL_USE_SSL"] = True
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_USERNAME")

mail = Mail(app)
# Razorpay configuration
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

if not RAZORPAY_KEY_ID or not RAZORPAY_KEY_SECRET:
    raise RuntimeError("Razorpay credentials are missing from .env")

razorpay_client = razorpay.Client(
    auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
)

# Generate password reset token
def generate_reset_token(email, version):

    serializer = URLSafeTimedSerializer(app.secret_key)

    return serializer.dumps(
        {
            "email": email,
            "version": version
        },
        salt="password-reset-salt"
    )


# Verify password reset token
def verify_reset_token(token, expiration=600):

    serializer = URLSafeTimedSerializer(app.secret_key)

    try:
        token_data = serializer.loads(
            token,
            salt="password-reset-salt",
            max_age=expiration
        )

        return token_data

    except (SignatureExpired, BadSignature):
        return None



# Protect pages from unauthorized access
def login_required(route_function):
    @wraps(route_function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))

        return route_function(*args, **kwargs)

    return wrapper

@app.before_request
@app.before_request
def check_session_timeout():

    # Apply timeout only to logged-in users
    if "user_id" not in session:
        return

    session.permanent = True

    last_activity = session.get("last_activity")

    if last_activity:
        last_activity_time = datetime.fromisoformat(last_activity)

        if datetime.now() - last_activity_time > timedelta(minutes=30):
            session.clear()
            flash("Your session expired due to inactivity. Please log in again.")
            return redirect(url_for("login"))

    session["last_activity"] = datetime.now().isoformat()
# MySQL database connection
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# Test database connection
@app.route("/test-db")
def test_db():
    try:
        connection = get_db_connection()
        connection.close()
        return "FitMantra database connected successfully!"
    except mysql.connector.Error as error:
        return f"Database connection failed: {error}"

def guest_required(view_function):
    from functools import wraps

    @wraps(view_function)
    def wrapper(*args, **kwargs):
        if "user_id" in session:
            return redirect(url_for("dashboard"))

        return view_function(*args, **kwargs)

    return wrapper

# User registration
@app.route("/register", methods=["GET", "POST"])
@guest_required
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Required field validation
        if not full_name or not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        # Name validation
        if len(full_name) > 100:
            flash("Name must not exceed 100 characters.", "error")
            return redirect(url_for("register"))

        # Basic email validation
        import re

        email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

        if not re.match(email_pattern, email):
            flash("Please enter a valid email address.", "error")
            return redirect(url_for("register"))

        # Password validation
        if password != confirm_password:
            flash("Passwords do not match!", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        if len(password.encode("utf-8")) > 72:
            flash("Password is too long.", "error")
            return redirect(url_for("register"))

        # Hash password
        hashed_password = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO users (full_name, email, password)
                VALUES (%s, %s, %s)
            """, (full_name, email, hashed_password))

            connection.commit()

            flash("Registration successful! Your account has been created.", "success")

        except mysql.connector.IntegrityError as error:

            if connection:
                connection.rollback()

            if error.errno == 1062:
                flash("This email is already registered.", "error")
            else:
                print("Registration integrity error:", error)
                flash("Unable to complete registration.", "error")

        except mysql.connector.Error as error:

            if connection:
                connection.rollback()

            print("Registration database error:", error)
            flash("Unable to complete registration. Please try again.", "error")

        finally:

            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

        return redirect(url_for("login"))

    return render_template("register.html")

# User login

# User login with account lockout protection
@app.route("/login", methods=["GET", "POST"])
@guest_required
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter email and password.", "error")
            return redirect(url_for("login"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT id, full_name, email, password, role,
                       failed_login_attempts, account_locked_until
                FROM users
                WHERE email = %s
            """, (email,))

            user = cursor.fetchone()

            if not user:
                flash("Invalid email or password.", "error")
                return redirect(url_for("login"))

            # Check whether the account is locked
            if user["account_locked_until"] is not None:

                cursor.execute("""
                    SELECT account_locked_until > NOW() AS is_locked
                    FROM users
                    WHERE id = %s
                """, (user["id"],))

                lock_status = cursor.fetchone()

                if lock_status["is_locked"]:
                    flash(
                        "Your account is temporarily locked. Please try again after 15 minutes.",
                        "error"
                    )
                    return redirect(url_for("login"))

                # Lockout period has expired
                cursor.execute("""
                    UPDATE users
                    SET failed_login_attempts = 0,
                        account_locked_until = NULL
                    WHERE id = %s
                """, (user["id"],))

                connection.commit()
                user["failed_login_attempts"] = 0

            # Verify password
            if bcrypt.check_password_hash(user["password"], password):

                cursor.execute("""
                    UPDATE users
                    SET failed_login_attempts = 0,
                        account_locked_until = NULL
                    WHERE id = %s
                """, (user["id"],))

                connection.commit()

                session.clear()
                session.permanent = True
                session["user_id"] = user["id"]
                session["user_name"] = user["full_name"]
                session["last_activity"] = datetime.now().isoformat()

                return redirect(url_for("dashboard"))

            # Incorrect password
            attempts = user["failed_login_attempts"] + 1

            if attempts >= 5:

                cursor.execute("""
                    UPDATE users
                    SET failed_login_attempts = 5,
                        account_locked_until = DATE_ADD(NOW(), INTERVAL 15 MINUTE)
                    WHERE id = %s
                """, (user["id"],))

                connection.commit()

                flash(
                    "Too many incorrect attempts. Your account is locked for 15 minutes.",
                    "error"
                )

            else:

                cursor.execute("""
                    UPDATE users
                    SET failed_login_attempts = %s
                    WHERE id = %s
                """, (attempts, user["id"]))

                connection.commit()

                flash(
                    f"Invalid email or password. Attempts remaining: {5 - attempts}",
                    "error"
                )

            return redirect(url_for("login"))

        except mysql.connector.Error as error:

            if connection:
                connection.rollback()

            print("Login database error:", error)
            flash("Unable to log in right now. Please try again.", "error")
            return redirect(url_for("login"))

        finally:

            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    return render_template("login.html")


# Forgot password - send reset email
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    connection = None
    cursor = None

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT id, email, reset_token_version
                FROM users
                WHERE email = %s
                """,
                (email,)
            )
            user = cursor.fetchone()

            if user:
                

                token = generate_reset_token(user["email"],user["reset_token_version"])
                base_url = os.getenv("APP_BASE_URL", "").rstrip("/")

                reset_link = (
                    f"{base_url}"
                    f"{url_for('reset_password', token=token)}"
                )
                message = Message(
                    subject="FitMantra - Password Reset",
                    recipients=[user["email"]],
                    sender=app.config["MAIL_DEFAULT_SENDER"]
                )

                message.body = f"""
Hello,

We received a request to reset your FitMantra password.

Click the link below to reset your password:

{reset_link}

This link expires in 30 minutes.

If you did not request this, please ignore this email.

FitMantra Team
"""

                print("Attempting to send reset email...")
                mail.send(message)
                print("Reset email sent successfully!")

            flash(
                "If that email is registered, a password reset link has been sent."
            )
            return redirect(url_for("forgot_password"))

        except Exception as error:
            print("FORGOT PASSWORD ERROR:", repr(error))
            traceback.print_exc()
            flash("Unable to send the reset email. Please try again.")

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("forgot_password.html")


# Reset password


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):

    # Verify the token
    token_data = verify_reset_token(token)

    if not token_data or not isinstance(token_data, dict):
        flash("Invalid or expired reset link. Please request a new one.", "error")
        return redirect(url_for("forgot_password"))

    email = token_data.get("email")
    token_version = token_data.get("version")

    if not email or not isinstance(token_version, int):
        flash("Invalid reset link. Please request a new one.", "error")
        return redirect(url_for("forgot_password"))

    # Validate password when the form is submitted
    if request.method == "POST":

        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(new_password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("reset_password", token=token))

        if len(new_password.encode("utf-8")) > 72:
            flash("Password is too long.", "error")
            return redirect(url_for("reset_password", token=token))

        if new_password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("reset_password", token=token))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            # Lock the user's row while checking and updating the token
            connection.start_transaction()

        cursor.execute("""
            SELECT reset_token_version
            FROM users
            WHERE email = %s
            """ + ("FOR UPDATE" if request.method == "POST" else ""),
            (email,)
        )

        user = cursor.fetchone()

        if not user or user["reset_token_version"] != token_version:
            if request.method == "POST":
                connection.rollback()

            flash("This reset link has already been used or is invalid.", "error")
            return redirect(url_for("forgot_password"))

        if request.method == "POST":

            hashed_password = bcrypt.generate_password_hash(
                new_password
            ).decode("utf-8")

            cursor.execute("""
                UPDATE users
                SET password = %s,
                    reset_token_version = reset_token_version + 1
                WHERE email = %s
                  AND reset_token_version = %s
            """, (hashed_password, email, token_version))

            if cursor.rowcount != 1:
                connection.rollback()
                flash("Unable to reset password. Please try again.", "error")
                return redirect(url_for("forgot_password"))

            connection.commit()

            flash("Password reset successfully! Please log in.", "success")
            return redirect(url_for("login"))

        return render_template("reset_password.html", token=token)

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()

        print("Reset password error:", error)
        flash("Unable to process your request. Please try again.", "error")
        return redirect(url_for("forgot_password"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# User dashboard
@app.route("/dashboard")
@login_required
def dashboard():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT full_name, role
            FROM users
            WHERE id = %s
        """, (session["user_id"],))

        user = cursor.fetchone()

        if not user:
            session.clear()
            return redirect(url_for("login"))

        return render_template(
            "dashboard.html",
            user_name=user["full_name"],
            user_role=user["role"]
        )

    except mysql.connector.Error as error:
        print("Dashboard error:", error)
        flash("Unable to load dashboard.")
        return redirect(url_for("login"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
@app.route("/admin")
@login_required
def admin_dashboard():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )

    user = cursor.fetchone()

    cursor.close()
    conn.close()

    if not user or user["role"] != "admin":
        return "Access Denied! Admins Only.", 403

    return render_template("admin_dashboard.html")


@app.route("/admin/users")
@login_required
def admin_users():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Check whether the logged-in user is an admin
    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )

    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    # Fetch all users
    cursor.execute(
        "SELECT id, full_name, email, role FROM users ORDER BY id DESC"
    )

    users = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("admin_users.html", users=users)


@app.route("/admin/memberships")
@login_required
def admin_memberships():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Verify admin access
    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )

    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    # Fetch membership plans
    cursor.execute("""
        SELECT id, plan_name, duration_months,
               price, description, is_active
        FROM membership_plans
        ORDER BY id DESC
    """)

    plans = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("admin_memberships.html", plans=plans)


@app.route("/admin/memberships/add", methods=["GET", "POST"])
@login_required
def add_membership_plan():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    if request.method == "POST":

        plan_name = request.form["plan_name"].strip()
        duration = request.form["duration_months"]
        price = request.form["price"]
        description = request.form.get("description", "").strip()

        try:
            duration = int(duration)
            price = float(price)

            if not plan_name or duration <= 0 or price < 0:
                raise ValueError

            cursor.execute("""
                INSERT INTO membership_plans
                (plan_name, duration_months, price, description, is_active)
                VALUES (%s, %s, %s, %s, 1)
            """, (plan_name, duration, price, description or None))

            conn.commit()
            flash("Membership plan added successfully!", "success")
            return redirect(url_for("admin_memberships"))

        except ValueError:
            flash("Enter a valid plan name, duration and price.", "danger")

        except mysql.connector.IntegrityError:
            conn.rollback()
            flash("A plan with this name already exists.", "danger")

    cursor.close()
    conn.close()

    return render_template("add_membership_plan.html")


@app.route("/admin/memberships/edit/<int:plan_id>", methods=["GET", "POST"])
@login_required
def edit_membership_plan(plan_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Verify admin access
    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    cursor.execute(
        "SELECT * FROM membership_plans WHERE id = %s",
        (plan_id,)
    )
    plan = cursor.fetchone()

    if not plan:
        cursor.close()
        conn.close()
        return "Membership plan not found.", 404

    if request.method == "POST":
        plan_name = request.form["plan_name"].strip()
        duration = int(request.form["duration_months"])
        price = float(request.form["price"])
        description = request.form.get("description", "").strip()

        if not plan_name or duration <= 0 or price < 0:
            flash("Please enter valid plan details.", "danger")
        else:
            try:
                cursor.execute("""
                    UPDATE membership_plans
                    SET plan_name = %s,
                        duration_months = %s,
                        price = %s,
                        description = %s
                    WHERE id = %s
                """, (
                    plan_name,
                    duration,
                    price,
                    description or None,
                    plan_id
                ))

                conn.commit()
                flash("Membership plan updated successfully!", "success")

                cursor.close()
                conn.close()
                return redirect(url_for("admin_memberships"))

            except mysql.connector.IntegrityError:
                conn.rollback()
                flash("A plan with this name already exists.", "danger")

    cursor.close()
    conn.close()

    return render_template("edit_membership_plan.html", plan=plan)


@app.route("/admin/memberships/deactivate/<int:plan_id>", methods=["POST"])
@login_required
def deactivate_membership_plan(plan_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Verify admin access
    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    # Deactivate membership plan
    cursor.execute("""
        UPDATE membership_plans
        SET is_active = 0
        WHERE id = %s
    """, (plan_id,))

    conn.commit()

    cursor.close()
    conn.close()

    flash("Membership plan deactivated successfully!", "success")

    return redirect(url_for("admin_memberships"))


@app.route("/admin/trainers")
@login_required
def admin_trainers():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )

    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    cursor.execute("""
        SELECT id, trainer_name, specialization,
               experience_years, email, phone,
               description, is_active
        FROM trainers
        ORDER BY id DESC
    """)

    trainers = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin_trainers.html",
        trainers=trainers
    )

# User profile
@app.route("/profile")
@login_required
def profile():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT id, full_name, email
            FROM users
            WHERE id = %s
        """, (session["user_id"],))

        user = cursor.fetchone()

        if not user:
            flash("User profile not found.")
            return redirect(url_for("dashboard"))

        return render_template("profile.html", user=user)

    except mysql.connector.Error as error:
        print("Profile error:", error)
        flash("Unable to load your profile.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Edit profile
@app.route("/edit-profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()

            if not full_name or not email:
                flash("Please fill in all fields.")
                return redirect(url_for("edit_profile"))

            cursor.execute("""
                SELECT id FROM users
                WHERE email = %s AND id != %s
            """, (email, session["user_id"]))

            if cursor.fetchone():
                flash("This email address is already registered.")
                return redirect(url_for("edit_profile"))

            cursor.execute("""
                UPDATE users
                SET full_name = %s, email = %s
                WHERE id = %s
            """, (full_name, email, session["user_id"]))

            connection.commit()
            session["user_name"] = full_name

            flash("Profile updated successfully!")
            return redirect(url_for("profile"))

        cursor.execute("""
            SELECT id, full_name, email
            FROM users
            WHERE id = %s
        """, (session["user_id"],))

        user = cursor.fetchone()

        if not user:
            flash("User profile not found.")
            return redirect(url_for("dashboard"))

        return render_template("edit_profile.html", user=user)

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()

        print("Edit profile error:", error)
        flash("Unable to update profile. Please try again.")
        return redirect(url_for("profile"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Change password
@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not current_password or not new_password or not confirm_password:
                flash("Please fill in all fields.")
                return redirect(url_for("change_password"))

            if len(new_password) < 8:
                flash("New password must contain at least 8 characters.")
                return redirect(url_for("change_password"))

            if new_password != confirm_password:
                flash("New password and confirm password do not match.")
                return redirect(url_for("change_password"))

            cursor.execute("""
                SELECT password FROM users
                WHERE id = %s
            """, (session["user_id"],))

            user = cursor.fetchone()

            if not user or not bcrypt.check_password_hash(
                user["password"], current_password
            ):
                flash("Current password is incorrect.")
                return redirect(url_for("change_password"))

            hashed_password = bcrypt.generate_password_hash(
                new_password
            ).decode("utf-8")

            cursor.execute("""
                UPDATE users
                SET password = %s
                WHERE id = %s
            """, (hashed_password, session["user_id"]))

            connection.commit()

            flash("Password changed successfully!")
            return redirect(url_for("profile"))

        return render_template("change_password.html")

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()

        print("Change password error:", error)
        flash("Unable to change password. Please try again.")
        return redirect(url_for("profile"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Membership plans
@app.route("/memberships")
@login_required
def memberships():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT * FROM membership_plans
            WHERE is_active = TRUE
        """)

        plans = cursor.fetchall()

        return render_template("memberships.html", plans=plans)

    except mysql.connector.Error as error:
        print("Membership plans error:", error)
        flash("Unable to load membership plans.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Select membership plan

# Select membership plan
@app.route("/select-membership/<int:plan_id>", methods=["POST"])
@login_required
def select_membership(plan_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Check for an existing pending membership
        cursor.execute("""
            SELECT id
            FROM user_memberships
            WHERE user_id = %s
              AND payment_status IN ('Pending', 'Created')
            LIMIT 1
        """, (session["user_id"],))

        pending_membership = cursor.fetchone()

        if pending_membership:
            flash("You already have a pending membership. Complete or resolve that payment first.")
            return redirect(url_for("my_membership"))

        # Check for an active membership
        cursor.execute("""
            SELECT id
            FROM user_memberships
            WHERE user_id = %s
              AND membership_status = 'Active'
              AND payment_status = 'Paid'
              AND end_date >= %s
            LIMIT 1
        """, (session["user_id"], date.today()))

        active_membership = cursor.fetchone()

        if active_membership:
            flash("You already have an active membership. Please use the renewal option after it expires.")
            return redirect(url_for("my_membership"))

        # Get selected active plan
        cursor.execute("""
            SELECT *
            FROM membership_plans
            WHERE id = %s AND is_active = TRUE
        """, (plan_id,))

        plan = cursor.fetchone()

        if not plan:
            flash("Membership plan not found.")
            return redirect(url_for("memberships"))

        # Calculate membership dates
        start_date = date.today()
        end_date = start_date + relativedelta(
            months=plan["duration_months"]
        )

        # Create pending membership
        cursor.execute("""
            INSERT INTO user_memberships
            (user_id, plan_id, start_date, end_date,
             payment_status, membership_status)
            VALUES (%s, %s, %s, %s, 'Pending', 'Pending')
        """, (
            session["user_id"],
            plan_id,
            start_date,
            end_date
        ))

        membership_id = cursor.lastrowid

        # Create Razorpay order
        amount = int(plan["price"] * 100)

        order = razorpay_client.order.create({
            "amount": amount,
            "currency": "INR",
            "receipt": f"membership_{membership_id}",
            "notes": {
                "user_id": str(session["user_id"]),
                "membership_id": str(membership_id)
            }
        })

        # Save payment record
        cursor.execute("""
            INSERT INTO payments
            (user_id, membership_id, razorpay_order_id,
             amount, currency, payment_status)
            VALUES (%s, %s, %s, %s, %s, 'Created')
        """, (
            session["user_id"],
            membership_id,
            order["id"],
            plan["price"],
            "INR"
        ))

        connection.commit()

        return render_template(
            "checkout.html",
            plan=plan,
            order_id=order["id"],
            amount=amount,
            razorpay_key=os.getenv("RAZORPAY_KEY_ID"),
            membership_id=membership_id
        )

    except Exception as error:
        if connection:
            connection.rollback()

        print("Membership payment error:", error)
        flash("Unable to initiate payment. Please try again.")
        return redirect(url_for("memberships"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


@app.route("/verify-payment", methods=["POST"])
@login_required
def verify_payment():
    connection = None
    cursor = None

    try:
        data = request.get_json(silent=True) or {}

        order_id = data.get("razorpay_order_id")
        payment_id = data.get("razorpay_payment_id")
        signature = data.get("razorpay_signature")

        if not order_id or not payment_id or not signature:
            return jsonify({
                "success": False,
                "message": "Missing payment details."
            }), 400

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Find the payment belonging to the logged-in user
        cursor.execute("""
            SELECT
                p.*,
                um.id AS user_membership_id
            FROM payments p
            JOIN user_memberships um
                ON p.membership_id = um.id
            WHERE p.razorpay_order_id = %s
              AND p.user_id = %s
              AND um.user_id = %s
        """, (
            order_id,
            session["user_id"],
            session["user_id"]
        ))

        payment_record = cursor.fetchone()

        if not payment_record:
            return jsonify({
                "success": False,
                "message": "Payment record not found."
            }), 404

        # Handle repeated verification safely
        if payment_record["payment_status"] == "Paid":
            return jsonify({
                "success": True,
                "message": "Payment already verified.",
                "redirect_url": url_for("my_membership")
            })

        # Verify Razorpay signature
        razorpay_client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature
        })

        # Fetch payment details directly from Razorpay
        razorpay_payment = razorpay_client.payment.fetch(payment_id)

        # Confirm that this payment belongs to the expected order
        if razorpay_payment["order_id"] != order_id:
            return jsonify({
                "success": False,
                "message": "Payment order mismatch."
            }), 400

        expected_amount = int(
            round(float(payment_record["amount"]) * 100)
        )

        if (
            razorpay_payment["amount"] != expected_amount
            or razorpay_payment["currency"] != "INR"
        ):
            return jsonify({
                "success": False,
                "message": "Payment amount or currency mismatch."
            }), 400

        # Activate membership only after payment is captured
        if razorpay_payment["status"] != "captured":
            return jsonify({
                "success": False,
                "message": (
                    "Payment is not captured yet. "
                    "Membership has not been activated."
                )
            }), 400

        # Update payment and membership together
        cursor.execute("""
            UPDATE payments
            SET razorpay_payment_id = %s,
                payment_status = 'Paid',
                payment_method = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
              AND payment_status != 'Paid'
        """, (
            payment_id,
            razorpay_payment.get("method"),
            payment_record["id"]
        ))

        if cursor.rowcount != 1:
            connection.rollback()
            return jsonify({
                "success": False,
                "message": "Payment was already processed."
            }), 409

        cursor.execute("""
            UPDATE user_memberships
            SET payment_status = 'Paid',
                membership_status = 'Active'
            WHERE id = %s
              AND user_id = %s
        """, (
            payment_record["user_membership_id"],
            session["user_id"]
        ))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Payment successful! Membership activated.",
            "redirect_url": url_for("my_membership")
        })

    except razorpay.errors.SignatureVerificationError:
        if connection:
            connection.rollback()

        return jsonify({
            "success": False,
            "message": "Invalid payment signature."
        }), 400

    except Exception as error:
        if connection:
            connection.rollback()

        print("Payment verification error:", error)

        return jsonify({
            "success": False,
            "message": "Unable to verify payment. Please try again."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Handle failed Razorpay payments
@app.route("/payment-failed", methods=["POST"])
@login_required
def payment_failed():
    connection = None
    cursor = None

    try:
        data = request.get_json(silent=True) or {}

        order_id = data.get("razorpay_order_id")
        payment_id = data.get("razorpay_payment_id")

        if not order_id or not payment_id:
            return jsonify({
                "success": False,
                "message": "Missing payment details."
            }), 400

        # Verify payment details directly with Razorpay
        razorpay_payment = razorpay_client.payment.fetch(payment_id)

        if razorpay_payment.get("order_id") != order_id:
            return jsonify({
                "success": False,
                "message": "Payment order mismatch."
            }), 400

        if razorpay_payment.get("status") != "failed":
            return jsonify({
                "success": False,
                "message": "Payment is not confirmed as failed."
            }), 400

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT id, membership_id, payment_status
            FROM payments
            WHERE razorpay_order_id = %s
              AND user_id = %s
        """, (order_id, session["user_id"]))

        payment_record = cursor.fetchone()

        if not payment_record:
            return jsonify({
                "success": False,
                "message": "Payment record not found."
            }), 404

        if payment_record["payment_status"] == "Paid":
            return jsonify({
                "success": False,
                "message": "This payment has already been completed."
            }), 409

        cursor.execute("""
            UPDATE payments
            SET payment_status = 'Failed',
                razorpay_payment_id = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
              AND payment_status != 'Paid'
        """, (payment_id, payment_record["id"]))

        cursor.execute("""
            UPDATE user_memberships
            SET payment_status = 'Failed',
                membership_status = 'Failed'
            WHERE id = %s
              AND user_id = %s
              AND payment_status != 'Paid'
        """, (
            payment_record["membership_id"],
            session["user_id"]
        ))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Failed payment recorded successfully."
        })

    except Exception as error:
        if connection:
            connection.rollback()

        print("Payment failure error:", error)

        return jsonify({
            "success": False,
            "message": "Unable to record payment failure."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

@app.route("/payment-history")
@login_required
def payment_history():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                p.id,
                p.razorpay_order_id,
                p.razorpay_payment_id,
                p.amount,
                p.currency,
                p.payment_status,
                p.payment_method,
                p.created_at,
                mp.plan_name,
                um.start_date,
                um.end_date
            FROM payments p
            JOIN user_memberships um
                ON p.membership_id = um.id
            JOIN membership_plans mp
                ON um.plan_id = mp.id
            WHERE p.user_id = %s
            ORDER BY p.created_at DESC
        """, (session["user_id"],))

        payments = cursor.fetchall()

        return render_template(
            "payment_history.html",
            payments=payments
        )

    except Exception as error:
        print("Payment history error:", error)
        flash("Unable to load payment history.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
@app.route("/payment-receipt/<int:payment_id>")
@login_required
def payment_receipt(payment_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                p.*,
                mp.plan_name,
                um.start_date,
                um.end_date,
                u.full_name,
                u.email
            FROM payments p
            JOIN user_memberships um ON p.membership_id = um.id
            JOIN membership_plans mp ON um.plan_id = mp.id
            JOIN users u ON p.user_id = u.id
            WHERE p.id = %s
              AND p.user_id = %s
        """, (payment_id, session["user_id"]))

        payment = cursor.fetchone()

        if not payment:
            flash("Payment receipt not found.")
            return redirect(url_for("payment_history"))

        if payment["payment_status"] != "Paid":
            flash("Receipt is available only for successful payments.")
            return redirect(url_for("payment_history"))

        return render_template(
            "payment_receipt.html",
            payment=payment
        )

    except Exception as error:
        print("Receipt error:", error)
        flash("Unable to generate receipt.")
        return redirect(url_for("payment_history"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
# My membership
@app.route("/my-membership")
@login_required
def my_membership():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT
                um.*,
                mp.plan_name,
                mp.price,
                mp.duration_months
            FROM user_memberships um
            JOIN membership_plans mp
                ON um.plan_id = mp.id
            WHERE um.user_id = %s
              AND um.payment_status = 'Paid'
            ORDER BY um.id DESC
            LIMIT 1
        """, (session["user_id"],))

        membership = cursor.fetchone()
        print("MEMBERSHIP DATA:", membership)
        plans = cursor.fetchall()
        print("AVAILABLE PLANS:", plans)

        cursor.execute("""
            SELECT * FROM membership_plans
            WHERE is_active = TRUE
        """)

        plans = cursor.fetchall()

        return render_template(
            "my_membership.html",
            membership=membership,
            plans=plans
        )

    except mysql.connector.Error as error:
        print("My membership error:", error)
        flash("Unable to load membership details.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Cancel membership
@app.route("/cancel-membership", methods=["POST"])
@login_required
def cancel_membership():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE user_memberships
            SET membership_status = 'Cancelled'
            WHERE user_id = %s
            AND membership_status = 'Active'
        """, (session["user_id"],))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Your membership has been cancelled successfully.")
        else:
            flash("No active membership found to cancel.")

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()

        print("Membership cancellation error:", error)
        flash("Unable to cancel membership. Please try again.")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("my_membership"))


# Workout programs
@app.route("/workouts")
@login_required
def workouts():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM workout_programs
            WHERE is_active = TRUE
        """)

        programs = cursor.fetchall()

        return render_template("workouts.html", programs=programs)

    except mysql.connector.Error as error:
        print("Workout error:", error)
        flash("Unable to load workout programs.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Trainers page
@app.route("/trainers")
@login_required
def trainers():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM trainers
            WHERE is_active = TRUE
        """)

        trainer_list = cursor.fetchall()

        return render_template("trainers.html", trainers=trainer_list)

    except mysql.connector.Error as error:
        print("Trainer error:", error)
        flash("Unable to load trainers.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()



# Trainer booking
@app.route("/book-trainer", methods=["GET", "POST"])
@login_required
def book_trainer():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":

            trainer_id = request.form.get("trainer_id", "").strip()
            booking_date = request.form.get("booking_date", "").strip()
            booking_time = request.form.get("booking_time", "").strip()
            notes = request.form.get("notes", "").strip()

            # Validate required fields
            if not trainer_id or not booking_date or not booking_time:
                flash("Please fill in all required booking fields.")
                return redirect(url_for("book_trainer"))

            # Validate trainer ID
            try:
                trainer_id = int(trainer_id)
                if trainer_id <= 0:
                    raise ValueError
            except ValueError:
                flash("Invalid trainer selected.")
                return redirect(url_for("book_trainer"))

            # Validate date and time
            from datetime import date, datetime

            try:
                selected_date = date.fromisoformat(booking_date)
                selected_time = datetime.strptime(booking_time, "%H:%M").time()

                if selected_date < date.today():
                    flash("You cannot book a trainer for a past date.")
                    return redirect(url_for("book_trainer"))

            except ValueError:
                flash("Please select a valid booking date and time.")
                return redirect(url_for("book_trainer"))

            # Check trainer availability
            cursor.execute("""
                SELECT id
                FROM trainers
                WHERE id = %s AND is_active = TRUE
            """, (trainer_id,))

            trainer = cursor.fetchone()

            if not trainer:
                flash("This trainer is unavailable.")
                return redirect(url_for("book_trainer"))

            # Prevent duplicate/conflicting bookings
            cursor.execute("""
                SELECT id
                FROM trainer_bookings
                WHERE trainer_id = %s
                  AND booking_date = %s
                  AND booking_time = %s
                  AND booking_status IN ('Pending', 'Approved')
            """, (
                trainer_id,
                selected_date,
                selected_time
            ))

            existing_booking = cursor.fetchone()

            if existing_booking:
                flash("This trainer already has a booking at the selected date and time.")
                return redirect(url_for("book_trainer"))

            # Insert booking
            cursor.execute("""
                INSERT INTO trainer_bookings
                (user_id, trainer_id, booking_date,
                 booking_time, notes, booking_status)
                VALUES (%s, %s, %s, %s, %s, 'Pending')
            """, (
                session["user_id"],
                trainer_id,
                selected_date,
                selected_time,
                notes
            ))

            connection.commit()

            flash("Trainer booking submitted successfully!")
            return redirect(url_for("dashboard"))

        # Display active trainers only
        cursor.execute("""
            SELECT id, trainer_name, specialization
            FROM trainers
            WHERE is_active = TRUE
            ORDER BY trainer_name
        """)

        trainer_list = cursor.fetchall()

        return render_template(
            "book_trainer.html",
            trainers=trainer_list
        )

    except mysql.connector.IntegrityError as error:

        if connection:
            connection.rollback()

        if error.errno == 1062:
            flash(
                "Sorry! This time slot has just been booked. Please select another slot.",
                "error"
            )
        else:


            print("Data Integrity error:", error)
            flash("Unable to complete booking. Please try again.","error")
        return redirect(url_for("book_trainer"))

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        print("Booking error:", error)
        flash("Unable to complete booking. Please try again.", "error")
        return redirect(url_for("dashboard"))
    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

@app.route("/cancel-booking/<int:booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT id, booking_status
            FROM trainer_bookings
            WHERE id = %s AND user_id = %s
            FOR UPDATE
        """, (booking_id, session["user_id"]))

        booking = cursor.fetchone()

        if not booking:
            flash("Booking not found.", "error")
            return redirect(url_for("booking_history"))

        if booking["booking_status"] not in ("Pending", "Approved"):
            flash("This booking cannot be cancelled.", "error")
            return redirect(url_for("booking_history"))

        cursor.execute("""
            UPDATE trainer_bookings
            SET booking_status = 'Cancelled'
            WHERE id = %s AND user_id = %s
        """, (booking_id, session["user_id"]))

        connection.commit()

        flash("Your booking has been cancelled successfully!", "success")

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        print("Cancellation error:", error)
        flash("Unable to cancel booking. Please try again.", "error")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("booking_history"))



@app.route("/available-trainer-slots")
@login_required
def available_trainer_slots():

    connection = None
    cursor = None

    # Same slots displayed in the booking form
    all_slots = [
        "07:00", "08:00", "09:00", "10:00",
        "11:00", "12:00", "13:00", "14:00",
        "15:00", "16:00", "17:00", "18:00",
        "19:00"
    ]

    try:
        trainer_id = request.args.get("trainer_id", "").strip()
        booking_date = request.args.get("booking_date", "").strip()

        if not trainer_id or not booking_date:
            return jsonify({"slots": [], "message": "Select a trainer and date."}), 400

        try:
            trainer_id = int(trainer_id)
            selected_date = datetime.strptime(
                booking_date, "%Y-%m-%d"
            ).date()

            if trainer_id <= 0 or selected_date < date.today():
                raise ValueError

        except ValueError:
            return jsonify({"slots": [], "message": "Invalid trainer or date."}), 400

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Confirm that the trainer is active
        cursor.execute("""
            SELECT id
            FROM trainers
            WHERE id = %s AND is_active = TRUE
        """, (trainer_id,))

        trainer = cursor.fetchone()

        if not trainer:
            return jsonify({
                "slots": [],
                "message": "This trainer is unavailable."
            }), 404

        # Find occupied slots
        cursor.execute("""
            SELECT booking_time
            FROM trainer_bookings
            WHERE trainer_id = %s
              AND booking_date = %s
              AND booking_status IN ('Pending', 'Approved')
        """, (trainer_id, selected_date))

        occupied_slots = {
            str(row["booking_time"])[:5]
            for row in cursor.fetchall()
        }

        available_slots = [
            slot for slot in all_slots
            if slot not in occupied_slots
        ]

        return jsonify({
            "slots": available_slots,
            "message": (
                "Available time slots loaded."
                if available_slots
                else "No available slots for this trainer on this date."
            )
        })

    except mysql.connector.Error as error:
        print("Availability error:", error)
        return jsonify({
            "slots": [],
            "message": "Unable to check available slots."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

# Booking history
@app.route("/booking-history")
@login_required
def booking_history():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                tb.id,
                t.trainer_name,
                t.specialization,
                tb.booking_date,
                tb.booking_time,
                tb.notes,
                tb.booking_status
            FROM trainer_bookings tb
            JOIN trainers t ON tb.trainer_id = t.id
            WHERE tb.user_id = %s
            ORDER BY tb.created_at DESC
        """, (session["user_id"],))

        bookings = cursor.fetchall()

        return render_template(
            "booking_history.html",
            bookings=bookings,
            today=date.today().isoformat()
        )

    except mysql.connector.Error as error:
        print("Booking history error:", error)
        flash("Unable to load booking history.")
        return redirect(url_for("dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

@app.route("/reschedule-booking/<int:booking_id>", methods=["POST"])
@login_required
def reschedule_booking(booking_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        new_date = request.form.get("new_booking_date", "").strip()
        new_time = request.form.get("new_booking_time", "").strip()

        if not new_date or not new_time:
            flash("Please select a new date and time.", "error")
            return redirect(url_for("booking_history"))

        from datetime import date, datetime

        try:
            selected_date = date.fromisoformat(new_date)
            selected_time = datetime.strptime(
                new_time, "%H:%M"
            ).time()

            if selected_date < date.today():
                flash("You cannot select a past date.", "error")
                return redirect(url_for("booking_history"))

        except ValueError:
            flash("Invalid date or time.", "error")
            return redirect(url_for("booking_history"))

        # Verify that this booking belongs to the logged-in user
        cursor.execute("""
            SELECT id, trainer_id, booking_status
            FROM trainer_bookings
            WHERE id = %s AND user_id = %s
            FOR UPDATE
        """, (booking_id, session["user_id"]))

        booking = cursor.fetchone()

        if not booking:
            flash("Booking not found.", "error")
            return redirect(url_for("booking_history"))

        if booking["booking_status"] not in ("Pending", "Approved"):
            flash("This booking cannot be rescheduled.", "error")
            return redirect(url_for("booking_history"))

        # Prevent multiple pending reschedule requests
        cursor.execute("""
            SELECT id
            FROM booking_reschedule_requests
            WHERE booking_id = %s
              AND request_status = 'Pending'
        """, (booking_id,))

        existing_request = cursor.fetchone()

        if existing_request:
            flash("You already have a pending rescheduling request.", "error")
            return redirect(url_for("booking_history"))

        # Verify that the new slot is not occupied
        cursor.execute("""
            SELECT id
            FROM trainer_bookings
            WHERE trainer_id = %s
              AND booking_date = %s
              AND booking_time = %s
              AND booking_status IN ('Pending', 'Approved')
              AND id != %s
        """, (
            booking["trainer_id"],
            selected_date,
            selected_time,
            booking_id
        ))

        occupied_slot = cursor.fetchone()

        if occupied_slot:
            flash("This time slot is already booked. Select another slot.", "error")
            return redirect(url_for("booking_history"))

        # Save the rescheduling request
        cursor.execute("""
            INSERT INTO booking_reschedule_requests
            (booking_id, user_id, new_booking_date, new_booking_time)
            VALUES (%s, %s, %s, %s)
        """, (
            booking_id,
            session["user_id"],
            selected_date,
            selected_time
        ))

        connection.commit()

        flash("Rescheduling request submitted successfully!", "success")

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        print("Rescheduling error:", error)
        flash("Unable to submit rescheduling request.", "error")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("booking_history"))



# Renew membership
@app.route("/renew-membership", methods=["POST"])
@login_required
def renew_membership():
    connection = None
    cursor = None

    try:
        plan_id = request.form.get("plan_id", type=int)

        if not plan_id:
            flash("Please select a valid membership plan.")
            return redirect(url_for("my_membership"))

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Check whether the user already has a pending payment
        cursor.execute("""
            SELECT id
            FROM user_memberships
            WHERE user_id = %s
              AND payment_status IN ('Pending', 'Created')
            LIMIT 1
        """, (session["user_id"],))

        pending_membership = cursor.fetchone()

        if pending_membership:
            flash("You already have a pending membership. Complete or resolve that payment first.")
            return redirect(url_for("my_membership"))

        # Get selected active plan
        cursor.execute("""
            SELECT *
            FROM membership_plans
            WHERE id = %s AND is_active = TRUE
        """, (plan_id,))

        plan = cursor.fetchone()

        if not plan:
            flash("Invalid membership plan.")
            return redirect(url_for("memberships"))

        # Check whether an active membership already exists
        cursor.execute("""
            SELECT id, end_date
            FROM user_memberships
            WHERE user_id = %s
              AND membership_status = 'Active'
              AND payment_status = 'Paid'
              AND end_date >= %s
            ORDER BY end_date DESC
            LIMIT 1
        """, (session["user_id"], date.today()))

        active_membership = cursor.fetchone()

        if active_membership:
            flash("You already have an active membership. You can renew after it expires.")
            return redirect(url_for("my_membership"))

        # Create a new pending membership
        start_date = date.today()
        end_date = start_date + relativedelta(
            months=plan["duration_months"]
        )

        cursor.execute("""
            INSERT INTO user_memberships
            (user_id, plan_id, start_date, end_date,
             payment_status, membership_status)
            VALUES (%s, %s, %s, %s, 'Pending', 'Pending')
        """, (
            session["user_id"],
            plan["id"],
            start_date,
            end_date
        ))

        membership_id = cursor.lastrowid

        # Create Razorpay order
        amount = int(plan["price"] * 100)

        order = razorpay_client.order.create({
            "amount": amount,
            "currency": "INR",
            "receipt": f"membership_{membership_id}",
            "notes": {
                "user_id": str(session["user_id"]),
                "membership_id": str(membership_id)
            }
        })

        # Save payment record
        cursor.execute("""
            INSERT INTO payments
            (user_id, membership_id, razorpay_order_id,
             amount, currency, payment_status)
            VALUES (%s, %s, %s, %s, %s, 'Created')
        """, (
            session["user_id"],
            membership_id,
            order["id"],
            plan["price"],
            "INR"
        ))

        connection.commit()

        return render_template(
            "checkout.html",
            plan=plan,
            order_id=order["id"],
            amount=amount,
            razorpay_key=os.getenv("RAZORPAY_KEY_ID"),
            membership_id=membership_id
        )

    except Exception as error:
        if connection:
            connection.rollback()

        print("Renewal error:", error)
        flash("Unable to initiate membership renewal. Please try again.")
        return redirect(url_for("my_membership"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


@app.route("/admin/trainers/add", methods=["GET", "POST"])
@login_required
def add_trainer():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    if request.method == "POST":
        trainer_name = request.form.get("trainer_name", "").strip()
        specialization = request.form.get("specialization", "").strip()
        experience = request.form.get("experience_years", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        description = request.form.get("description", "").strip()

        try:
            experience = int(experience)

            if not trainer_name or not specialization or not email or not phone:
                raise ValueError

            if experience < 0:
                raise ValueError

            cursor.execute("""
                INSERT INTO trainers
                (trainer_name, specialization, experience_years,
                 email, phone, description, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, 1)
            """, (
                trainer_name, specialization, experience,
                email, phone, description or None
            ))

            conn.commit()
            flash("Trainer added successfully!")
            cursor.close()
            conn.close()
            return redirect(url_for("admin_trainers"))

        except ValueError:
            flash("Please enter valid trainer details and experience.")
        except mysql.connector.Error:
            conn.rollback()
            flash("Could not add trainer. Check the details and try again.")

    cursor.close()
    conn.close()
    return render_template("add_trainer.html")


@app.route("/admin/trainers/edit/<int:trainer_id>", methods=["GET", "POST"])
@login_required
def edit_trainer(trainer_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    cursor.execute(
        "SELECT * FROM trainers WHERE id = %s",
        (trainer_id,)
    )
    trainer = cursor.fetchone()

    if not trainer:
        cursor.close()
        conn.close()
        return "Trainer not found.", 404

    if request.method == "POST":
        trainer_name = request.form.get("trainer_name", "").strip()
        specialization = request.form.get("specialization", "").strip()
        experience = request.form.get("experience_years", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        description = request.form.get("description", "").strip()

        try:
            experience = int(experience)

            if not trainer_name or not specialization or not email or not phone:
                raise ValueError

            if experience < 0:
                raise ValueError

            cursor.execute("""
                UPDATE trainers
                SET trainer_name = %s,
                    specialization = %s,
                    experience_years = %s,
                    email = %s,
                    phone = %s,
                    description = %s
                WHERE id = %s
            """, (
                trainer_name, specialization, experience,
                email, phone, description or None, trainer_id
            ))

            conn.commit()
            flash("Trainer updated successfully!")
            cursor.close()
            conn.close()
            return redirect(url_for("admin_trainers"))

        except ValueError:
            flash("Please enter valid trainer details and experience.")
        except mysql.connector.Error:
            conn.rollback()
            flash("Could not update trainer. Check the details and try again.")

    cursor.close()
    conn.close()
    return render_template("edit_trainer.html", trainer=trainer)


@app.route("/admin/trainers/toggle/<int:trainer_id>", methods=["POST"])
@login_required
def toggle_trainer(trainer_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    cursor.execute(
        "SELECT is_active FROM trainers WHERE id = %s",
        (trainer_id,)
    )
    trainer = cursor.fetchone()

    if not trainer:
        cursor.close()
        conn.close()
        return "Trainer not found.", 404

    new_status = 0 if trainer["is_active"] else 1

    cursor.execute(
        "UPDATE trainers SET is_active = %s WHERE id = %s",
        (new_status, trainer_id)
    )

    conn.commit()
    cursor.close()
    conn.close()

    flash("Trainer status updated successfully!")
    return redirect(url_for("admin_trainers"))


@app.route("/admin/bookings")
@login_required
def admin_bookings():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    selected_status = request.args.get("status", "All")

    allowed_statuses = ["All", "Pending", "Approved", "Rejected", "Cancelled"]

    if selected_status not in allowed_statuses:
        selected_status = "All"

    query = """
        SELECT
            tb.id,
            tb.user_id,
            tb.trainer_id,
            tb.booking_date,
            tb.booking_time,
            tb.notes,
            tb.booking_status,
            u.full_name AS customer_name,
            t.trainer_name
        FROM trainer_bookings tb
        JOIN users u ON tb.user_id = u.id
        JOIN trainers t ON tb.trainer_id = t.id
    """

    if selected_status != "All":
        query += " WHERE tb.booking_status = %s"
        cursor.execute(query + " ORDER BY tb.booking_date DESC, tb.booking_time DESC",
                       (selected_status,))
    else:
        cursor.execute(query + " ORDER BY tb.booking_date DESC, tb.booking_time DESC")

    bookings = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin_bookings.html",
        bookings=bookings,
        selected_status=selected_status
    )

@app.route("/admin/reschedule-requests")
@login_required
def admin_reschedule_requests():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Check admin permission
        cursor.execute("""
            SELECT role
            FROM users
            WHERE id = %s
        """, (session["user_id"],))

        user = cursor.fetchone()

        if not user or user["role"] != "admin":
            flash("Access denied. Admins only.", "error")
            return redirect(url_for("dashboard"))

        cursor.execute("""
            SELECT
                rr.id AS request_id,
                rr.request_status,
                rr.new_booking_date,
                rr.new_booking_time,
                rr.created_at,
                u.name AS customer_name,
                t.trainer_name,
                tb.booking_date AS original_date,
                tb.booking_time AS original_time
            FROM booking_reschedule_requests rr
            JOIN users u ON rr.user_id = u.id
            JOIN trainer_bookings tb ON rr.booking_id = tb.id
            JOIN trainers t ON tb.trainer_id = t.id
            ORDER BY rr.created_at DESC
        """)

        requests_list = cursor.fetchall()

        return render_template(
            "admin_reschedule_requests.html",
            requests=requests_list
        )

    except mysql.connector.Error as error:
        print("Reschedule requests error:", error)
        flash("Unable to load rescheduling requests.", "error")
        return redirect(url_for("admin_dashboard"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
@app.route("/admin/update-reschedule/<int:request_id>", methods=["POST"])
@login_required
def admin_update_reschedule(request_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Verify admin
        cursor.execute("""
            SELECT role FROM users WHERE id = %s
        """, (session["user_id"],))

        admin = cursor.fetchone()

        if not admin or admin["role"] != "admin":
            flash("Access denied. Admins only.", "error")
            return redirect(url_for("dashboard"))

        action = request.form.get("action", "").strip()

        if action not in ("Approved", "Rejected"):
            flash("Invalid action.", "error")
            return redirect(url_for("admin_reschedule_requests"))

        # Lock request and original booking
        cursor.execute("""
            SELECT
                rr.id,
                rr.booking_id,
                rr.request_status,
                rr.new_booking_date,
                rr.new_booking_time,
                tb.trainer_id,
                tb.booking_status
            FROM booking_reschedule_requests rr
            JOIN trainer_bookings tb ON rr.booking_id = tb.id
            WHERE rr.id = %s
            FOR UPDATE
        """, (request_id,))

        request_data = cursor.fetchone()

        if not request_data:
            flash("Rescheduling request not found.", "error")
            return redirect(url_for("admin_reschedule_requests"))

        if request_data["request_status"] != "Pending":
            flash("This request has already been processed.", "error")
            return redirect(url_for("admin_reschedule_requests"))

        if request_data["booking_status"] not in ("Pending", "Approved"):
            flash("The original booking is no longer active.", "error")
            return redirect(url_for("admin_reschedule_requests"))

        if action == "Rejected":

            cursor.execute("""
                UPDATE booking_reschedule_requests
                SET request_status = 'Rejected'
                WHERE id = %s
            """, (request_id,))

            connection.commit()
            flash("Rescheduling request rejected.", "success")

        else:

            # Check whether the requested slot is occupied
            cursor.execute("""
                SELECT id
                FROM trainer_bookings
                WHERE trainer_id = %s
                  AND booking_date = %s
                  AND booking_time = %s
                  AND booking_status IN ('Pending', 'Approved')
                  AND id != %s
            """, (
                request_data["trainer_id"],
                request_data["new_booking_date"],
                request_data["new_booking_time"],
                request_data["booking_id"]
            ))

            conflict = cursor.fetchone()

            if conflict:
                connection.rollback()
                flash("Requested slot is no longer available. Request not approved.", "error")
                return redirect(url_for("admin_reschedule_requests"))

            # Update original booking
            cursor.execute("""
                UPDATE trainer_bookings
                SET booking_date = %s,
                    booking_time = %s
                WHERE id = %s
            """, (
                request_data["new_booking_date"],
                request_data["new_booking_time"],
                request_data["booking_id"]
            ))

            # Mark request approved
            cursor.execute("""
                UPDATE booking_reschedule_requests
                SET request_status = 'Approved'
                WHERE id = %s
            """, (request_id,))

            connection.commit()
            flash("Booking successfully rescheduled!", "success")

    except mysql.connector.IntegrityError as error:

        if connection:
            connection.rollback()

        if error.errno == 1062:
            flash("That time slot has just been booked. Please reject this request.", "error")
        else:
            print("Reschedule integrity error:", error)
            flash("Unable to process the request.", "error")

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        print("Reschedule update error:", error)
        flash("Unable to process the request.", "error")

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("admin_reschedule_requests"))

@app.route("/admin/bookings/update/<int:booking_id>", methods=["POST"])
@login_required
def update_booking_status(booking_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT role FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user = cursor.fetchone()

    if not user or user["role"] != "admin":
        cursor.close()
        conn.close()
        return "Access Denied! Admins Only.", 403

    new_status = request.form.get("status")

    if new_status not in ["Approved", "Rejected", "Cancelled"]:
        cursor.close()
        conn.close()
        return "Invalid booking status.", 400

    cursor.execute("""
        SELECT id, trainer_id, booking_date, booking_time, booking_status
        FROM trainer_bookings
        WHERE id = %s
        FOR UPDATE
    """, (booking_id,))

    booking = cursor.fetchone()

    if not booking:
        cursor.close()
        conn.close()
        return "Booking not found.", 404

    if booking["booking_status"] != "Pending" and not (
        booking["booking_status"] == "Approved"
        and new_status == "Cancelled"
    ):
        cursor.close()
        conn.close()
        flash("This booking can no longer be updated.")
        return redirect(url_for("admin_bookings"))

    if new_status == "Approved":

        cursor.execute("""
            SELECT id
            FROM trainer_bookings
            WHERE trainer_id = %s
              AND booking_date = %s
              AND booking_time = %s
              AND booking_status = 'Approved'
              AND id != %s
            FOR UPDATE
        """, (
            booking["trainer_id"],
            booking["booking_date"],
            booking["booking_time"],
            booking_id
        ))

        conflict = cursor.fetchone()

        if conflict:
            conn.rollback()
            cursor.close()
            conn.close()
            flash("This trainer already has an approved booking at that date and time.")
            return redirect(url_for("admin_bookings"))

    cursor.execute("""
        UPDATE trainer_bookings
        SET booking_status = %s
        WHERE id = %s
    """, (new_status, booking_id))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Booking status updated successfully!")
    return redirect(url_for("admin_bookings"))

# User logout
@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("login"))


# Run application
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
