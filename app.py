# ======================================================
# SB-NOTES MAIN APPLICATION
# PART 1 : APP SETUP + MAIL CONFIG + DATABASE ENGINE
# ======================================================

from flask import Flask, render_template, request, redirect, session, url_for
from flask_mail import Mail, Message
import json, os, random, time
from datetime import datetime
from flask import flash
# ======================================================
# APP CONFIG
# ======================================================

app = Flask(__name__)
app.secret_key = "SB_NOTES_SUPER_SECRET_KEY"

# ======================================================
# MAIL CONFIG  (AS YOU REQUESTED)
# ======================================================

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = "bcacoding25.28@gmail.com"
app.config['MAIL_PASSWORD'] = "ttfv unfv fizl cjvn"
app.config['MAIL_DEFAULT_SENDER'] = "SB-NOTES <bcacoding25.28@gmail.com>"

mail = Mail(app)

# ======================================================
# DATABASE FILE PATH
# ======================================================

DB_FILE = "db.json"

# ======================================================
# DATABASE UTILITIES
# ======================================================
# ======================================================
# ACTIVITY LOGGER
# ======================================================

def log_activity(user_id, action, meta=""):
    db = load_db()

    log = {
        "user_id": user_id,
        "action": action,
        "meta": meta,
        "timestamp": datetime.now().isoformat()
    }

    db.setdefault("activity_logs", []).append(log)
    save_db(db)

def load_db():
    if not os.path.exists(DB_FILE):
        return {
            "students": {},
            "admins": {
                "admin@28": {
                    "password": "Bca_145",
                    "role": "main"
                }
            },
            "notes": [],
            "settings": {
                "website_on": True,
                "reason": "",
                "resume_time": "",
                "payment_enabled": True
            }
        }
    with open(DB_FILE, "r") as f:
        return json.load(f)


def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ======================================================
# OTP UTILITIES
# ======================================================

def generate_otp():
    return random.randint(1000, 9999)

def otp_expired():
    if "otp_time" not in session:
        return True
    return time.time() - session["otp_time"] > 300   # 5 minutes

# ======================================================
# EMAIL SENDER
# ======================================================

def send_email(subject, recipients, html_body):
    try:
        msg = Message(subject, recipients=recipients)
        msg.html = html_body
        mail.send(msg)
        print("Email sent successfully")
    except Exception as e:
        print("Email sending failed:", e)

# ======================================================
# GLOBAL WEBSITE CHECK
# ======================================================


@app.before_request
def check_maintenance():
    db = load_db()

    # Always allow static files
    if request.path.startswith("/static"):
        return

    # Always allow login page (so admin can login)
    if request.endpoint in ["login"]:
        return

    # If website is ON → allow everything
    if db["settings"]["website_on"]:
        return

    # Website is OFF below 👇

    # Allow ONLY main admin after login
    if session.get("role") == "admin":
        admin_id = session.get("user_id")
        admin = db["admins"].get(admin_id)

        if admin and admin.get("role") == "main":
            return   # ✅ main admin allowed

    # 🚫 Everyone else
    return render_template(
        "maintenance.html",
        reason=db["settings"].get("reason", "Maintenance in progress"),
        resume_time=db["settings"].get("resume_time", "")
    )

# ======================================================
# HOME PAGE
# ======================================================

@app.route("/")
def home():
    return render_template("index.html")

# -----------------------------
# TERMS & CONDITIONS PAGE
# -----------------------------
@app.route("/terms")
def terms():
    return render_template("terms.html")
# -----------------------------
# REGISTER PAGE
# -----------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = request.form.to_dict()

        db = load_db()

        # Prevent duplicate email
        for user in db["students"].values():
            if user["email"] == data["email"]:
                return render_template("register.html", error="Email already registered")

        otp = generate_otp()
        session["otp"] = otp
        session["otp_time"] = time.time()
        session["reg_data"] = data

        # Send OTP Email
        html = render_template("email/otp_email.html", otp=otp)
        send_email("SB-NOTES OTP Verification", [data["email"]], html)

        return redirect("/verify-otp")

    return render_template("register.html")


# -----------------------------
# OTP VERIFY PAGE
# -----------------------------
@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    if request.method == "POST":
        user_otp = request.form.get("otp")

        if otp_expired():
            return render_template("otp_verify.html", error="OTP expired. Please resend.")

        if str(session.get("otp")) != user_otp:
            return render_template("otp_verify.html", error="Invalid OTP")

        # OTP VERIFIED SUCCESSFULLY
        reg = session["reg_data"]
        db = load_db()

        user_id = f"{reg['first_name'].lower()}.{reg['last_name'].lower()}@sbnotes.log"
        password = "SB" + str(random.randint(1000, 9999))

        db["students"][user_id] = {
            "id": user_id,
            "full_name": reg["first_name"] + " " + reg["last_name"],
            "email": reg["email"],
            "mobile": reg["mobile"],
            "password": password,
            "profile_image": "",
            "blocked": False,
            "violations": 0,
            "created_at": datetime.now().isoformat()
        }

        save_db(db)

        # Send Credentials Email
        cred_html = render_template(
            "email/credentials_email.html",
            name=reg["first_name"],
            user_id=user_id,
            password=password
        )
        send_email("Your SB-NOTES Login Credentials", [reg["email"]], cred_html)

        # Send Welcome Email
        welcome_html = render_template(
            "email/welcome_email.html",
            name=reg["first_name"]
        )
        send_email("Welcome to SB-NOTES", [reg["email"]], welcome_html)

        # Cleanup session
        session.pop("otp", None)
        session.pop("otp_time", None)
        session.pop("reg_data", None)

        return redirect("/login")

    return render_template("otp_verify.html")


# -----------------------------
# RESEND OTP
# -----------------------------
@app.route("/resend-otp")
def resend_otp():
    if "reg_data" not in session:
        return redirect("/register")

    otp = generate_otp()
    session["otp"] = otp
    session["otp_time"] = time.time()

    email = session["reg_data"]["email"]
    html = render_template("email/otp_email.html", otp=otp)
    send_email("SB-NOTES OTP Resent", [email], html)

    return redirect("/verify-otp")
# ======================================================
# PART 3 : LOGIN + SESSION + ROLE MANAGEMENT
# ======================================================

# -----------------------------
# LOGIN PAGE (STUDENT + ADMIN)
# -----------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user_id = request.form.get("user_id").strip()
        password = request.form.get("password").strip()

        db = load_db()

        # ---------------- STUDENT LOGIN ----------------
        if user_id in db["students"]:
            student = db["students"][user_id]

            if student["blocked"]:
                return render_template("login.html", error="Your account is blocked. Contact admin.")

            if student["password"] == password:
                session["user_id"] = user_id
                session["role"] = "student"
                return redirect("/student/dashboard")
            else:
                return render_template("login.html", error="Invalid credentials")

        # ---------------- ADMIN LOGIN ----------------
        if user_id in db["admins"]:
            admin = db["admins"][user_id]

            if admin["password"] == password:
                session["user_id"] = user_id
                session["role"] = "admin"
                session["admin_role"] = admin["role"]
                return redirect("/admin/dashboard")
            else:
                return render_template("login.html", error="Invalid admin credentials")

        return render_template("login.html", error="User not found")

    return render_template("login.html")


# -----------------------------
# LOGOUT
# -----------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# -----------------------------
# LOGIN REQUIRED DECORATORS
# -----------------------------
def student_required(func):
    def wrapper(*args, **kwargs):
        if session.get("role") != "student":
            return redirect("/login")

        db = load_db()
        student = db["students"].get(session["user_id"])

        # Auto logout if blocked
        if not student or student.get("blocked"):
            session.clear()
            return redirect("/login")

        return func(*args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper



def admin_required(func):
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            return redirect("/login")
        return func(*args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper
# ======================================================
# PART 4 : STUDENT DASHBOARD + PROFILE + NOTES
# ======================================================

from werkzeug.utils import secure_filename

UPLOAD_FOLDER = "static/profiles"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


# -----------------------------
# STUDENT DASHBOARD
# -----------------------------
@app.route("/student/dashboard")
@student_required
def student_dashboard():
    db = load_db()
    student = db["students"][session["user_id"]]
    return render_template("student_dashboard.html", student=student)


# -----------------------------
# STUDENT PROFILE
# -----------------------------
@app.route("/student/profile", methods=["GET", "POST"])
@student_required
def student_profile():
    db = load_db()
    student = db["students"][session["user_id"]]

    if request.method == "POST":
        # Update mobile
        student["mobile"] = request.form.get("mobile")

        # Update profile image
        file = request.files.get("profile_image")
        if file and file.filename:
            filename = secure_filename(file.filename)
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(save_path)
            student["profile_image"] = "/" + save_path.replace("\\", "/")

        save_db(db)
        return redirect("/student/profile")

    return render_template("student_profile.html", student=student)


# -----------------------------
# STUDENT NOTES
# -----------------------------
@app.route("/student/notes")
@student_required
def student_notes():
    db = load_db()
    student = db["students"][session["user_id"]]

    show_all = request.args.get("all")
    notes = db["notes"]

    if not show_all:
        # Future: filter by department + semester
        notes = [n for n in notes if n.get("department") == student.get("department")]

    return render_template(
        "student_notes.html",
        notes=notes,
        page_title="All Notes" if show_all else "Suggested Notes"
    )
# ======================================================
# PART 5 : SECURE READER + PAYMENT PLACEHOLDER + VIOLATIONS
# ======================================================


# -----------------------------
# READ NOTE (SECURE VIEW)
# -----------------------------
@app.route("/student/read/<note_id>")
@student_required
def read_note(note_id):
    db = load_db()
    student = db["students"][session["user_id"]]

    # Find note
    note = next((n for n in db["notes"] if str(n["id"]) == str(note_id)), None)
    if not note:
        return "Note not found", 404

    # Check payment access
    if note.get("price", 0) > 0:
        purchased = note.get("buyers", [])
        if session["user_id"] not in purchased:
            return redirect("/pay/" + note_id)

    timestamp = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

    return render_template(
        "reader.html",
        note=note,
        student=student,
        timestamp=timestamp,
        pdf_path=note["file_path"]
    )


# -----------------------------
# PAYMENT PLACEHOLDER
# -----------------------------
@app.route("/pay/<note_id>")
@student_required
def pay_note(note_id):
    """
    Razorpay integration will come later.
    Currently just auto-unlock for testing.
    """
    db = load_db()

    note = next((n for n in db["notes"] if str(n["id"]) == str(note_id)), None)
    if not note:
        return "Invalid note", 404

    buyers = note.setdefault("buyers", [])
    if session["user_id"] not in buyers:
        buyers.append(session["user_id"])

    save_db(db)

    return redirect("/student/read/" + note_id)


# -----------------------------
# SECURITY VIOLATION API
# -----------------------------
@app.route("/api/violation", methods=["POST"])
@student_required
def violation_api():
    db = load_db()
    student = db["students"][session["user_id"]]

    student["violations"] = student.get("violations", 0) + 1

    # Auto block if exceeds limit
    if student["violations"] >= 10:
        student["blocked"] = True

    save_db(db)

    return {"status": "ok"}
# ======================================================
# PART 6 : ADMIN DASHBOARD + STUDENT MANAGEMENT
# ======================================================


# -----------------------------
# ADMIN DASHBOARD
# -----------------------------
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    db = load_db()

    total_students = len(db["students"])
    total_notes = len(db["notes"])
    blocked_users = sum(1 for s in db["students"].values() if s.get("blocked"))
    payments_today = 0  # placeholder

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_notes=total_notes,
        blocked_users=blocked_users,
        payments_today=payments_today
    )


# -----------------------------
# ADMIN VIEW STUDENTS
# -----------------------------
@app.route("/admin/students")
@admin_required
def admin_students():
    db = load_db()
    updated = False

    # 🔒 Auto-sync blocked status
    for s in db["students"].values():
        if s.get("violations", 0) >= 10 and not s.get("blocked"):
            s["blocked"] = True
            updated = True

    if updated:
        save_db(db)

    students = list(db["students"].values())
    return render_template("admin_students.html", students=students)


# -----------------------------
# BLOCK STUDENT
# -----------------------------
@app.route("/admin/block/<student_id>")
@admin_required
def block_student(student_id):
    db = load_db()
    if student_id in db["students"]:
        db["students"][student_id]["blocked"] = True
        save_db(db)
    return redirect("/admin/students")


# -----------------------------
# UNBLOCK STUDENT
# -----------------------------
@app.route("/admin/unblock/<student_id>")
@admin_required
def unblock_student(student_id):
    db = load_db()
    if student_id in db["students"]:
        db["students"][student_id]["blocked"] = False
        db["students"][student_id]["violations"] = 0   # ✅ RESET VIOLATIONS
        save_db(db)
    return redirect("/admin/students")

# ======================================================
# PART 7 : ADMIN NOTES MANAGEMENT
# ======================================================

NOTES_FOLDER = "notes_storage"
os.makedirs(NOTES_FOLDER, exist_ok=True)


# -----------------------------
# ADMIN NOTES PAGE
# -----------------------------
@app.route("/admin/notes", methods=["GET", "POST"])
@admin_required
def admin_notes():
    db = load_db()

    # -------- UPLOAD NOTE --------
    if request.method == "POST":
        title = request.form.get("title")
        department = request.form.get("department")
        semester = request.form.get("semester")
        price = int(request.form.get("price", 0))
        file = request.files.get("file")

        if not file:
            return "File missing", 400

        filename = secure_filename(file.filename)
        save_path = os.path.join(NOTES_FOLDER, filename)
        file.save(save_path)

        note_id = str(int(time.time()))

        db["notes"].append({
            "id": note_id,
            "title": title,
            "department": department,
            "semester": semester,
            "price": price,
            "file_path": "/" + save_path.replace("\\", "/"),
            "payment_enabled": True,
            "buyers": [],
            "created_at": datetime.now().isoformat()
        })

        save_db(db)
        return redirect("/admin/notes")

    return render_template("admin_notes.html", notes=db["notes"])


# -----------------------------
# DELETE NOTE
# -----------------------------
@app.route("/admin/delete-note/<note_id>")
@admin_required
def delete_note(note_id):
    db = load_db()
    db["notes"] = [n for n in db["notes"] if n["id"] != note_id]
    save_db(db)
    return redirect("/admin/notes")


# -----------------------------
# TOGGLE PAYMENT PER NOTE
# -----------------------------
@app.route("/admin/toggle-payment/<note_id>")
@admin_required
def toggle_note_payment(note_id):
    db = load_db()

    for note in db["notes"]:
        if note["id"] == note_id:
            note["payment_enabled"] = not note.get("payment_enabled", True)
            break

    save_db(db)
    return redirect("/admin/notes")
# ======================================================
# PART 8 : WEBSITE MAINTENANCE + GLOBAL SETTINGS
# ======================================================


# -----------------------------
# ADMIN SETTINGS PAGE
# -----------------------------
@app.route("/admin/settings")
@admin_required
def admin_settings():
    db = load_db()
    return render_template("admin_settings.html", settings=db["settings"])

# -----------------------------
# TOGGLE WEBSITE ON / OFF
# -----------------------------
@app.route("/admin/toggle-website", methods=["POST"])
@admin_required
def toggle_website():
    db = load_db()

    if db["settings"]["website_on"]:
        # Turn OFF
        db["settings"]["website_on"] = False
        db["settings"]["reason"] = request.form.get("reason")
        db["settings"]["resume_time"] = request.form.get("resume_time")
    else:
        # Turn ON
        db["settings"]["website_on"] = True
        db["settings"]["reason"] = ""
        db["settings"]["resume_time"] = ""

    save_db(db)
    return redirect("/admin/settings")


# -----------------------------
# AUTO RESUME CHECK
# -----------------------------
def auto_resume_site():
    db = load_db()
    resume_time = db["settings"].get("resume_time")

    if resume_time:
        try:
            resume_dt = datetime.fromisoformat(resume_time)
            if datetime.now() >= resume_dt:
                db["settings"]["website_on"] = True
                db["settings"]["reason"] = ""
                db["settings"]["resume_time"] = ""
                save_db(db)
        except:
            pass


@app.before_request
def auto_resume_hook():
    auto_resume_site()


# -----------------------------
# TOGGLE GLOBAL PAYMENT
# -----------------------------
@app.route("/admin/toggle-payment", methods=["POST"])
@admin_required
def toggle_global_payment():
    db = load_db()
    db["settings"]["payment_enabled"] = not db["settings"].get("payment_enabled", True)
    save_db(db)
    return redirect("/admin/settings")
# ======================================================
# PART 9 : ERROR HANDLERS + APP RUNNER
# ======================================================


# -----------------------------
# 404 ERROR PAGE
# -----------------------------
@app.errorhandler(404)
def page_not_found(e):
    return """
        <h2>404 - Page Not Found</h2>
        <p>The page you are looking for does not exist.</p>
        <p>© SB-NOTES</p>
    """, 404


# -----------------------------
# 403 ERROR PAGE
# -----------------------------
@app.errorhandler(403)
def forbidden(e):
    return """
        <h2>403 - Access Denied</h2>
        <p>You do not have permission to access this page.</p>
        <p>© SB-NOTES</p>
    """, 403


# -----------------------------
# 500 ERROR PAGE
# -----------------------------
@app.errorhandler(500)
def server_error(e):
    return """
        <h2>500 - Internal Server Error</h2>
        <p>Something went wrong. Please try again later.</p>
        <p>© SB-NOTES</p>
    """, 500


# -----------------------------
# SESSION SAFETY CHECK
# -----------------------------
@app.before_request
def protect_session():
    # Prevent broken session access
    if "user_id" in session:
        db = load_db()

        # Student session validation
        if session.get("role") == "student":
            if session["user_id"] not in db["students"]:
                session.clear()
                return redirect("/login")

        # Admin session validation
        if session.get("role") == "admin":
            if session["user_id"] not in db["admins"]:
                session.clear()
                return redirect("/login")

# -----------------------------
# EDIT NOTE
# -----------------------------
@app.route("/admin/edit-note/<note_id>", methods=["GET", "POST"])
@admin_required
def edit_note(note_id):
    db = load_db()

    note = next((n for n in db["notes"] if n["id"] == note_id), None)
    if not note:
        return "Note not found", 404

    if request.method == "POST":
        note["title"] = request.form.get("title")
        note["department"] = request.form.get("department")
        note["semester"] = request.form.get("semester")
        note["price"] = int(request.form.get("price", 0))

        save_db(db)
        return redirect("/admin/notes")

    # Simple inline edit form (no extra template needed)
    return f"""
        <h2>Edit Note</h2>
        <form method="POST">
            <input name="title" value="{note['title']}"><br><br>
            <input name="department" value="{note['department']}"><br><br>
            <input name="semester" value="{note['semester']}"><br><br>
            <input name="price" value="{note['price']}"><br><br>
            <button>Update</button>
        </form>
        <p>© SB-NOTES</p>
    """
@app.route("/api/check-block")
@student_required
def check_block():
    db = load_db()
    student = db["students"][session["user_id"]]
    return {
        "blocked": student.get("blocked", False)
    }
from flask import send_from_directory

# -----------------------------
# SERVE NOTES PDF FILES
# -----------------------------
@app.route("/notes_storage/<path:filename>")
def serve_notes(filename):
    return send_from_directory("notes_storage", filename)
@app.route("/api/violation", methods=["POST"])
@student_required
def api_violation():
    db = load_db()
    user = session["user_id"]

    student = db["students"].get(user)
    if not student:
        return {"error": "User not found"}, 404

    # Increase violation count
    student["violations"] += 1

    # Auto block
    if student["violations"] >= 10:
        student["blocked"] = True

    save_db(db)
    return {"status": "ok", "violations": student["violations"]}

# -----------------------------
# APPLICATION RUNNER
# -----------------------------
if __name__ == "__main__":
    print("========================================")
    print(" SB-NOTES SERVER STARTED SUCCESSFULLY ")
    print(" URL: http://127.0.0.1:5000 ")
    print("========================================")
    app.run()
