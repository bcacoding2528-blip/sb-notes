import os
import json
import random
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
# ===============================
# APP CONFIG
# ===============================
app = Flask(__name__)
app.secret_key = "SB_NOTES_2026_TOTAL_SECURE"

# ===============================
# GMAIL CONFIG
# ===============================
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = "bcacoding25.28@gmail.com"
app.config['MAIL_PASSWORD'] = "ttfv unfv fizl cjvn"
app.config['MAIL_DEFAULT_SENDER'] = "bcacoding25.28@gmail.com"
mail = Mail(app)

# ===============================
# PATHS
# ===============================
DB_FILE = 'db.json'
UPLOAD_FOLDER = os.path.join('static', 'uploads', 'notes')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ===============================
# DATABASE HELPERS
# ===============================
def load_db():
    if not os.path.exists(DB_FILE):
        data = {
            "site_config": {"is_online": True, "reason": "Maintenance", "auto_on": None},
            "students": [],
            "admins": [
                {"full_name": "Main Admin", "email": "admin@28", "password": "Bca_145", "role": "main"}
            ],
            "departments": {},
            "notes": []
        }
        save_db(data)
    with open(DB_FILE, 'r') as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f, indent=4)

# ===============================
# MAINTENANCE MODE
# ===============================
@app.before_request
def check_site_status():
    db = load_db()

    if db['site_config']['auto_on']:
        if datetime.now().timestamp() > db['site_config']['auto_on']:
            db['site_config']['is_online'] = True
            db['site_config']['auto_on'] = None
            save_db(db)

    if not db['site_config']['is_online']:
        if request.endpoint not in ['login', 'login_student', 'static']:
            if session.get('role') != 'main':
                return f"<h1>SITE OFFLINE</h1><p>{db['site_config']['reason']}</p><p>© 2026 SB-NOTES</p>"

# ===============================
# ROUTES
# ===============================
@app.route('/')
def index():
    return render_template('index.html')

# ===============================
# REGISTRATION + OTP
# ===============================
# Route to display the registration page
@app.route('/register')
def register():
    return render_template('register.html', show_otp=False)
# Path where profile pictures will be stored
UPLOAD_FOLDER_PROFILES = 'static/profiles'
os.makedirs(UPLOAD_FOLDER_PROFILES, exist_ok=True)

@app.route('/update-profile', methods=['POST'])
def update_profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    db = load_db()
    user_id = session['user_id']
    
    # Locate the student in your database
    for student in db['students']:
        if student['user_id'] == user_id:
            # 1. Update text data
            student['mobile'] = request.form.get('mobile')
            student['department'] = request.form.get('department')
            
            # 2. Handle Image Upload
            if 'profile_pic' in request.files:
                file = request.files['profile_pic']
                if file and file.filename != '':
                    # Save file as user_id.jpg (e.g., srinjoy.biswas.jpg)
                    # We remove the '@sbnotes.log' for a cleaner filename
                    clean_filename = f"{user_id.split('@')[0]}.jpg"
                    file_path = os.path.join(UPLOAD_FOLDER_PROFILES, clean_filename)
                    file.save(file_path)
                    
                    # Store only the filename in the database
                    student['profile_pic'] = clean_filename
            
            save_db(db)
            flash("Profile updated successfully! © 2026 SB-NOTES", "success")
            break
            
    return redirect(url_for('profile'))

# Your updated logic for processing the registration
@app.route('/register-user', methods=['POST'])
def register_user():
    email = request.form.get('email')
    db = load_db()

    # Check if email exists
    if any(s['email'] == email for s in db['students']):
        flash("Email already exists! © 2026 SB-NOTES", "error")
        return redirect(url_for('register'))

    # Generate 4-digit OTP
    otp = str(random.randint(1000, 9999))
    
    # Securely store user data in session
    session['temp_user'] = {
        **request.form.to_dict(),
        "otp": otp,
        "expires": (datetime.now() + timedelta(minutes=5)).timestamp()
    }

    try:
        # Send OTP via Gmail
        msg = Message("[SB-NOTES] OTP Verification", recipients=[email])
        msg.html = render_template('emails/otp.html', otp=otp)
        mail.send(msg)
        
        flash("OTP sent to email (valid 5 minutes) © 2026 SB-NOTES", "success")
        # Renders the same page but now 'show_otp' is True to show the OTP input
        return render_template('register.html', show_otp=True)
    
    except Exception as e:
        print(f"Mail Error: {e}")
        flash("System Error: Could not send email. Check connection. © 2026 SB-NOTES", "error")
        return redirect(url_for('register'))

@app.route('/verify-otp', methods=['POST'])
def verify_otp():
    user_otp = request.form.get('otp')
    temp = session.get('temp_user')

    # 1. Validation Check
    if not temp or user_otp != temp['otp']:
        flash("Invalid or Expired OTP. Please try again. © 2026 SB-NOTES", "error")
        return render_template('register.html', show_otp=True)

    db = load_db()
    
    # 2. Generate the unique User ID
    user_id = f"{temp['first_name'].lower()}.{temp['last_name'].lower()}@sbnotes.log"
    
    # 3. Create the student object
    new_student = {
        "user_id": user_id,
        "first_name": temp['first_name'],
        "last_name": temp['last_name'],
        "email": temp['email'],
        "mobile": temp['mobile'],
        "password": temp['password'], # Plain text for your "Welcome" mail
        "reg_date": datetime.now().strftime("%Y-%m-%d"),
        "profile_pic": None,
        "violations": 0,
        "status": "active"
    }
    
    # 4. Save to Database
    db['students'].append(new_student)
    save_db(db)

    # 5. Send Welcome Email
    try:
        msg = Message("Welcome to SB-NOTES", recipients=[temp['email']])
        # Ensure this file exists at templates/emails/welcome.html
        msg.html = render_template('emails/welcome.html', 
                                   first_name=temp['first_name'], 
                                   user_id=user_id, 
                                   password=temp['password'])
        mail.send(msg)
    except Exception as e:
        print(f"Welcome Mail Error: {e}")
        # We don't flash error here because the user is already registered!

    # 6. Finalize Session
    session.pop('temp_user', None)
    session['user_id'] = user_id
    session['role'] = 'student'
    
    flash(f"Registration Successful! Welcome {temp['first_name']}. © 2026 SB-NOTES", "success")
    return redirect(url_for('dashboard'))

# ===============================
# LOGIN
# ===============================
@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/login-student', methods=['POST'])
def login_student():
    uid = request.form.get('user_id')
    pwd = request.form.get('password')
    db = load_db()

    # 1. Admin Logic
    for admin in db.get('admins', []):
        if uid == admin['email'] and pwd == admin['password']:
            session['user_id'] = uid
            session['role'] = admin['role']
            return redirect(url_for('admin_panel'))

    # 2. Student Logic (with 12-hour ban check)
    for s in db.get('students', []):
        if uid == s['user_id'] and pwd == s['password']:
            
            # CHECK TEMP BAN
            if s.get('status') == 'temp_blocked':
                unblock_at = datetime.strptime(s['unblock_at'], "%Y-%m-%d %H:%M:%S")
                if datetime.now() < unblock_at:
                    flash(f"Security Lock: Locked until {s['unblock_at']}", "danger")
                    return redirect(url_for('login'))
                else:
                    s['status'] = 'active'
                    save_db(db)

            session['user_id'] = uid
            session['role'] = 'student'
            return redirect(url_for('dashboard'))

    flash("Invalid ID or Password. © 2026 SB-NOTES", "danger")
    return redirect(url_for('login'))
# ===============================
# DASHBOARD
# ===============================
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = load_db()
    
    # 1. Fetch student data
    student_data = next((s for s in db['students'] if s['user_id'] == session['user_id']), None)
    
    if not student_data:
        session.clear()
        return redirect(url_for('login'))

    # 2. FIX: Fetch Departments for the dropdown
    # This pulls the keys (BCA, BBA, etc.) from your 'departments' dictionary
    available_depts = list(db.get('departments', {}).keys())

    # 3. Profile Pic Nag Logic
    nag_user = False
    if not student_data.get('profile_pic'):
        reg_date = datetime.strptime(student_data['reg_date'], "%Y-%m-%d")
        if datetime.now() > reg_date + timedelta(days=2):
            nag_user = True

    # 4. Pass EVERYTHING to the template
    return render_template('dashboard.html', 
                           student=student_data, 
                           admin_departments=available_depts, # Key for dropdown
                           notes=db.get('notes', []), 
                           nag_user=nag_user)
# ===============================
# read notes
# ===============================
@app.route('/read-note/<note_id>')
def read_note(note_id):
    # 1. Check if user is logged in
    if 'user_id' not in session:
        flash("Please login to access notes. © 2026 SB-NOTES", "error")
        return redirect(url_for('login'))
    
    db = load_db()
    
    # 2. Find the note in the database
    note = next((n for n in db.get('notes', []) if str(n['id']) == str(note_id)), None)
    
    if not note:
        flash("Note not found! © 2026 SB-NOTES", "error")
        return redirect(url_for('dashboard'))

    # 3. Get student data for the sidebar/header
    student = next((s for s in db['students'] if s['user_id'] == session['user_id']), None)

    # 4. Render the reader page
    return render_template('reader.html', 
                           note=note, 
                           student=student)
@app.route('/temp-ban')
def temp_ban():
    # If the student isn't logged in, we can't ban them
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    db = load_db()
    user_id = session['user_id']
    
    # Calculate release time (12 hours from now)
    release_time = (datetime.now() + timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")
    
    # Update student status in JSON
    for student in db['students']:
        if student['user_id'] == user_id:
            student['status'] = 'temp_blocked'
            student['unblock_at'] = release_time
            save_db(db)
            break
            
    # Logout and show the countdown page
    session.clear() 
    return render_template('banned.html', release_time=release_time)
# ===============================
# ADMIN PANEL
# ===============================
@app.route('/admin-control-center')
def admin_panel():
    if session.get('role') not in ['main', 'staff']:
        return redirect(url_for('login'))
    db = load_db()
    return render_template('admin_panel.html', 
                           config=db.get('site_config'),
                           departments_data=db.get('departments', {}), # THIS LINE FIXES THE ERROR
                           departments_list=list(db.get('departments', {}).keys()),
                           students=db.get('students', []),
                           notes=db.get('notes', []))

# ===============================
# ADD DEPARTMENT
# ===============================
@app.route('/admin/add-dept', methods=['POST'])
def add_dept():
    if session.get('role') not in ['main', 'staff']:
        return "Unauthorized", 403
    db = load_db()
    dept = request.form.get('dept_name').upper()
    if dept not in db['departments']:
        db['departments'][dept] = {"payment_enabled": True}
        save_db(db)
        flash("Department added", "success")
    return redirect(url_for('admin_panel'))

# ===============================
# UPLOAD NOTES
# ===============================
@app.route('/admin/upload-note', methods=['POST'])
def upload_note():
    if session.get('role') not in ['main', 'staff']:
        return "Unauthorized", 403

    file = request.files.get('note_file')
    if file and file.filename.endswith('.pdf'):
        subject = request.form.get('subject').replace(" ", "_")
        dept = request.form.get('dept')
        filename = f"{dept}_{subject}_{random.randint(100,999)}.pdf"
        file.save(os.path.join(UPLOAD_FOLDER, filename))

        db = load_db()
        db['notes'].append({
            "id": str(random.randint(1000, 9999)),
            "dept": dept,
            "sem": request.form.get('sem'),
            "subject_name": request.form.get('subject'),
            "module_no": request.form.get('module'),
            "file_path": filename,
            "is_paid": 'is_paid' in request.form
        })
        save_db(db)
        flash("Note uploaded successfully!", "success")

    return redirect(url_for('admin_panel'))
# ===============================
# ADD ADMIN
# ===============================

@app.route('/admin/add-staff', methods=['POST'])
def add_staff():
    # Security check: Only the Main Admin can add staff
    if session.get('role') != 'main':
        flash("Unauthorized access! © 2026 SB-NOTES", "error")
        return redirect(url_for('login'))
    
    db = load_db()
    
    # Collect form data
    full_name = request.form.get('full_name')
    email = request.form.get('admin_email')
    mobile = request.form.get('mobile')
    
    # Create the new admin object
    new_admin = {
        "full_name": full_name,
        "email": email,
        "mobile": mobile,
        "password": "SB_Admin_2026", # Default password for new staff
        "role": "staff"
    }
    
    # Save to db.json
    db['admins'].append(new_admin)
    save_db(db)
    
    flash(f"Staff account for {full_name} created successfully! © 2026 SB-NOTES", "success")
    return redirect(url_for('admin_panel'))
# ===============================
# PROFILE
# ===============================
@app.route('/profile')
def profile():
    # Check if the user is logged in
    if 'user_id' not in session:
        flash("Please login to view your profile. © 2026 SB-NOTES", "error")
        return redirect(url_for('login'))
    
    db = load_db()
    # Find the current logged-in student
    student = next((s for s in db['students'] if s['user_id'] == session['user_id']), None)
    
    if not student:
        flash("User not found. © 2026 SB-NOTES", "error")
        return redirect(url_for('login'))

    # Fetch departments for the dropdown menu
    departments_list = list(db.get('departments', {}).keys())
    
    return render_template('profile.html', 
                           student=student, 
                           departments=departments_list)
# 1. Route to Block a Student
@app.route('/admin/block/<user_id>')
def block_student(user_id):
    # Security check: Only Admins can block
    if session.get('role') not in ['main', 'staff']:
        return redirect(url_for('login'))
    
    db = load_db()
    for student in db['students']:
        if student['user_id'] == user_id:
            student['status'] = 'blocked'
            save_db(db)
            flash(f"User {user_id} has been BLOCKED. © 2026 SB-NOTES", "error")
            break
            
    return redirect(url_for('admin_panel'))

# 2. Route to Unblock a Student
@app.route('/admin/unblock/<user_id>')
def unblock_student(user_id):
    if session.get('role') not in ['main', 'staff']:
        return redirect(url_for('login'))
    
    db = load_db()
    for student in db['students']:
        if student['user_id'] == user_id:
            student['status'] = 'active'
            # Reset violations if you want them to have a fresh start
            student['violations'] = 0 
            save_db(db)
            flash(f"User {user_id} has been UNBLOCKED. © 2026 SB-NOTES", "success")
            break
            
    return redirect(url_for('admin_panel'))

@app.route('/admin/toggle-pay/<dept_name>', methods=['GET', 'POST'])
def toggle_pay(dept_name):
    # Security check: Only Main Admin or Staff can toggle payments
    if session.get('role') not in ['main', 'staff']:
        flash("Unauthorized access! © 2026 SB-NOTES", "error")
        return redirect(url_for('login'))
    
    db = load_db()
    
    # Check if the department exists in your dictionary
    if dept_name in db.get('departments', {}):
        # Flip the boolean value (True to False, or False to True)
        current_status = db['departments'][dept_name].get('payment_enabled', True)
        db['departments'][dept_name]['payment_enabled'] = not current_status
        
        save_db(db)
        status_text = "ENABLED" if not current_status else "DISABLED"
        flash(f"Payments for {dept_name} are now {status_text}. © 2026 SB-NOTES", "success")
    else:
        flash(f"Department {dept_name} not found! © 2026 SB-NOTES", "error")
            
    return redirect(url_for('admin_panel'))

# ===============================
# DEL-DEPARTMENT
# ===============================
@app.route('/admin/delete-dept/<dept_name>', methods=['POST'])
def delete_dept(dept_name):
    if session.get('role') != 'main':
        flash("Unauthorized access! © 2026 SB-NOTES", "error")
        return redirect(url_for('login'))
        
    db = load_db()
    
    # 1. Remove the Department
    if dept_name in db.get('departments', {}):
        del db['departments'][dept_name]
        
        # 2. Remove all associated Notes
        # We keep only the notes that do NOT match the deleted department
        original_note_count = len(db.get('notes', []))
        db['notes'] = [note for note in db.get('notes', []) if note.get('dept') != dept_name]
        deleted_notes_count = original_note_count - len(db['notes'])
        
        save_db(db)
        flash(f"Department '{dept_name}' and {deleted_notes_count} associated notes deleted successfully! © 2026 SB-NOTES", "success")
    else:
        flash("Department not found.", "error")
        
    return redirect(url_for('admin_panel'))
# ===============================
# LOG VIOLATIONS
# ===============================
@app.route('/api/log-violation', methods=['POST'])
def log_violation():
    if 'user_id' not in session:
        return jsonify({"status": "ignored"})
    db = load_db()
    for s in db['students']:
        if s['user_id'] == session['user_id']:
            s['violations'] += 1
            if s['violations'] >= 10:
                s['status'] = 'blocked'
            save_db(db)
            break
    return jsonify({"status": "recorded"})

# ===============================
# LOGOUT
# ===============================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ===============================
# RUN
# ===============================
if __name__ == '__main__':
    app.run(debug=True, port=5000)
