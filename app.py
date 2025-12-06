import os
from datetime import datetime, date
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash
import base64
import hashlib
import sqlite3

# Import dbhelper
from dbhelper import (
    getall, getrecord, addrecord, deleterecord, updaterecord,
    getprocess, postprocess
)

app = Flask(__name__)
app.secret_key = "attendance-tracker-secret-key-2025"
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour session

# ✅ ADMIN AUTHENTICATION FUNCTIONS

def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def check_admin():
    """Check if user is logged in as admin"""
    return session.get('admin_logged_in') == True

def require_admin():
    """Decorator to require admin authentication"""
    from functools import wraps
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not check_admin():
                flash('Please login as administrator', 'error')
                return redirect(url_for('admin_login'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# ✅ CREATE DEFAULT ADMIN IF NOT EXISTS
def create_default_admin():
    """Create default admin account if none exists"""
    try:
        admins = getall("admins")
        if not admins:
            default_admin = {
                "email": "admin@school.edu",
                "password": hash_password("admin123"),
                "name": "System Administrator"
            }
            addrecord("admins", **default_admin)
            print("✅ Default admin account created")
    except Exception as e:
        print(f"⚠️ Error checking admin table: {e}")
        # Create admins table if it doesn't exist
        create_admin_table()

def create_admin_table():
    """Create admins table if it doesn't exist"""
    try:
        conn = sqlite3.connect('datafile.db')
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
        print("✅ Created admins table")
        
        # Add default admin
        default_admin = {
            "email": "admin@school.edu",
            "password": hash_password("admin123"),
            "name": "System Administrator"
        }
        addrecord("admins", **default_admin)
        print("✅ Default admin account created")
    except Exception as e:
        print(f"❌ Error creating admin table: {e}")

# ✅ INITIALIZE ADMIN ON STARTUP
with app.app_context():
    create_default_admin()

# ✅ ROUTES

@app.route("/")
def index():
    if not check_admin():
        return redirect(url_for('admin_login'))
    
    # Get all students
    students = getall("students")
    
    # For each student, check if they have attendance today
    today = date.today().isoformat()
    
    for student in students:
        # Check attendance for today
        attendance = getprocess(
            "SELECT * FROM attendance WHERE student_id=? AND date=?",
            [student["idno"], today]
        )
        student["has_attendance_today"] = len(attendance) > 0
    
    return render_template("index.html", students=students, date=date.today())

# ✅ ADMIN LOGIN
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if check_admin():
        return redirect(url_for('index'))
    
    if request.method == "POST":
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            flash('Please enter email and password', 'error')
            return render_template("admin_login.html")
        
        # Check admin credentials
        admins = getprocess(
            "SELECT * FROM admins WHERE email=?",
            [email]
        )
        
        if admins:
            admin = admins[0]
            hashed_password = hash_password(password)
            
            if admin["password"] == hashed_password:
                session['admin_logged_in'] = True
                session['admin_email'] = email
                session['admin_name'] = admin.get("name", "Administrator")
                session.permanent = True
                
                flash('Login successful!', 'success')
                return redirect(url_for('index'))
        
        flash('Invalid email or password', 'error')
    
    return render_template("admin_login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('admin_login'))

# ✅ ADMIN MANAGEMENT
@app.route("/admin/users")
@require_admin()
def admin_users():
    admins = getall("admins")
    return render_template("admin_users.html", admins=admins)

@app.route("/admin/add", methods=["GET", "POST"])
@require_admin()
def admin_add():
    if request.method == "POST":
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not all([name, email, password]):
            flash('All fields are required', 'error')
            return redirect(url_for('admin_add'))
        
        # Check if email already exists
        existing = getprocess("SELECT * FROM admins WHERE email=?", [email])
        if existing:
            flash('Email already registered', 'error')
            return redirect(url_for('admin_add'))
        
        # Add new admin
        hashed_password = hash_password(password)
        success = addrecord("admins",
                          name=name,
                          email=email,
                          password=hashed_password)
        
        if success:
            flash('Admin user added successfully', 'success')
        else:
            flash('Error adding admin user', 'error')
        
        return redirect(url_for('admin_users'))
    
    return render_template("admin_add.html")

@app.route("/admin/delete/<int:admin_id>")
@require_admin()
def admin_delete(admin_id):
    # Prevent deleting yourself
    current_email = session.get('admin_email')
    admin = getrecord("admins", id=admin_id)
    
    if admin:
        admin = admin[0]
        if admin["email"] == current_email:
            flash('You cannot delete your own account', 'error')
        else:
            deleterecord("admins", id=admin_id)
            flash('Admin user deleted', 'success')
    
    return redirect(url_for('admin_users'))

# ✅ EXISTING ROUTES (with admin protection)
@app.route("/addstudent")
@require_admin()
def addstudent():
    return render_template("student.html")

@app.route("/save", methods=["POST"])
@require_admin()
def save():
    try:
        print("🔍 DEBUG: Starting save process...")
        
        idno = request.form['idno']
        lastname = request.form['lastname']
        firstname = request.form['firstname']
        course = request.form['course']
        level = request.form['level']
        image_data = request.form.get('image', '')
        
        print(f"🔍 DEBUG: Student {idno} - {lastname}, {firstname}")
        print(f"🔍 DEBUG: Image data present: {bool(image_data)}")
        print(f"🔍 DEBUG: Image data starts with data:image? {image_data.startswith('data:image') if image_data else False}")
        
        # Check if student exists
        existing = getrecord("students", idno=idno)
        if existing:
            print(f"🔍 DEBUG: Student {idno} already exists")
            return redirect(url_for('index'))
        
        # Save image if provided
        image_path = 'img/silhouette.jpg'  # Default
        
        if image_data and image_data.startswith('data:image'):
            print("🔍 DEBUG: Processing image...")
            
            # Extract image type and data
            image_type = image_data.split(';')[0].split('/')[1]
            filename = f"student_{idno}.{image_type if image_type in ['png', 'jpg', 'jpeg'] else 'png'}"
            
            # Remove data URL prefix
            if ',' in image_data:
                img_data = image_data.split(',')[1]
            else:
                img_data = image_data
            
            try:
                img_bytes = base64.b64decode(img_data)
                print(f"🔍 DEBUG: Image decoded, size: {len(img_bytes)} bytes")
                
                # Save to static/uploads
                upload_dir = os.path.join('static', 'uploads')
                os.makedirs(upload_dir, exist_ok=True)
                print(f"🔍 DEBUG: Upload directory: {upload_dir}")
                
                filepath = os.path.join(upload_dir, filename)
                with open(filepath, 'wb') as f:
                    f.write(img_bytes)
                
                image_path = f"uploads/{filename}"
                print(f"🔍 DEBUG: Image saved to: {filepath}")
                print(f"🔍 DEBUG: Database image path: {image_path}")
                
            except Exception as img_error:
                print(f"🔍 DEBUG: Image save error: {img_error}")
                image_path = 'img/silhouette.jpg'
        
        # Add student to database
        print(f"🔍 DEBUG: Adding to database with image: {image_path}")
        success = addrecord("students",
                 idno=idno,
                 lastname=lastname,
                 firstname=firstname,
                 course=course,
                 level=level,
                 image=image_path)
        
        print(f"🔍 DEBUG: Database add success: {success}")
        
        # Verify the record was added
        verify = getrecord("students", idno=idno)
        print(f"🔍 DEBUG: Verify record: {verify}")
        if verify:
            print(f"🔍 DEBUG: Stored image path: {verify[0].get('image')}")
        
    except Exception as e:
        print(f"❌ ERROR in save route: {e}")
        import traceback
        traceback.print_exc()
    
    return redirect(url_for('index'))

@app.route("/delete/<idno>")
@require_admin()
def delete(idno):
    try:
        # Get student first to delete image
        student = getrecord("students", idno=idno)
        if student:
            student = student[0]
            # Delete image file if exists
            if student.get('image') and os.path.exists(os.path.join('static', student['image'])):
                os.remove(os.path.join('static', student['image']))
        
        # Delete student (attendance will cascade delete)
        deleterecord("students", idno=idno)
        
    except Exception as e:
        print(f"Error deleting student: {e}")
    
    return redirect(url_for("index"))

@app.route("/details/<idno>")
@require_admin()
def details(idno):
    student = getrecord("students", idno=idno)
    if student:
        student_data = student[0]
        return jsonify({
            "idno": student_data["idno"],
            "lastname": student_data["lastname"],
            "firstname": student_data["firstname"],
            "course": student_data["course"],
            "level": student_data["level"],
            "image": student_data["image"] if student_data["image"] else ""
        })
    return jsonify({"error": "Student not found"})

@app.route("/checkattendance")
@require_admin()
def checkattendance():
    return render_template("checkattendance.html")

@app.route("/markattendance")
@require_admin()
def markattendance():
    idno = request.args.get("idno")
    
    if not idno:
        return render_template("getstudent.html", 
                             student=None, 
                             message="No ID number provided!")
    
    student = getrecord("students", idno=idno)
    
    if student:
        student = student[0]
        # Check if already marked today
        today = date.today().isoformat()
        existing = getprocess(
            "SELECT * FROM attendance WHERE student_id=? AND date=?",
            [idno, today]
        )
        
        if not existing:
            # Mark attendance
            current_time = datetime.now().strftime('%H:%M:%S')
            addrecord("attendance",
                     student_id=idno,
                     date=today,
                     time_in=current_time,
                     status="Present")
            message = "✓ Attendance marked successfully!"
            attendance_marked = True
        else:
            message = "⚠ Attendance already marked today"
            attendance_marked = False
        
        return render_template("getstudent.html", 
                             student=student, 
                             message=message,
                             attendance_marked=attendance_marked,
                             date=date.today())
    
    return render_template("getstudent.html", 
                         student=None, 
                         message="✗ Student not found!")

@app.route("/present_students")
@require_admin()
def present_students():
    today = date.today().isoformat()
    
    # Get today's attendance with student details
    query = """
        SELECT s.*, a.date, a.time_in, a.status 
        FROM students s
        INNER JOIN attendance a ON s.idno = a.student_id
        WHERE a.date = ?
        ORDER BY a.time_in
    """
    
    present_students = getprocess(query, [today])
    
    # Format for template
    formatted = []
    for item in present_students:
        formatted.append({
            "student": {
                "idno": item["idno"],
                "lastname": item["lastname"],
                "firstname": item["firstname"],
                "course": item["course"],
                "level": item["level"],
                "image": item["image"]
            },
            "attendance": {
                "date": datetime.strptime(item["date"], '%Y-%m-%d').date(),
                "time_in": datetime.strptime(item["time_in"], '%H:%M:%S').time(),
                "status": item["status"]
            }
        })
    
    return render_template("present.html", 
                         present_students=formatted,
                         today=date.today())

@app.route("/edit/<idno>")
@require_admin()
def edit(idno):
    students = getall("students")
    return render_template("edit.html", students=students)

if __name__ == "__main__":
    # Initialize admin on startup
    create_default_admin()
    app.run(debug=True, port=5000)