# COMPLETE PLACEMENT PRO WEBSITE - SINGLE FILE
# Save this as app.py and run it

from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os
import re
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import sqlite3

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///placement.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db = SQLAlchemy(app)

# Initialize login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ==================== DATABASE MODELS ====================

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # tpo, student, alumni, analyst
    phone = db.Column(db.String(15))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Student specific fields
    full_name = db.Column(db.String(100))
    branch = db.Column(db.String(50))
    cgpa = db.Column(db.Float)
    backlogs = db.Column(db.Integer, default=0)
    skills = db.Column(db.Text)
    institution = db.Column(db.String(200))
    graduation_year = db.Column(db.Integer)

class Drive(db.Model):
    __tablename__ = 'drives'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    company = db.Column(db.String(100), nullable=False)
    min_cgpa = db.Column(db.Float, nullable=False)
    max_backlogs = db.Column(db.Integer, nullable=False, default=0)
    branches = db.Column(db.String(200), nullable=False)
    drive_date = db.Column(db.DateTime, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Application(db.Model):
    __tablename__ = 'applications'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    drive_id = db.Column(db.Integer, db.ForeignKey('drives.id'), nullable=False)
    status = db.Column(db.String(50), default='Applied')
    applied_date = db.Column(db.DateTime, default=datetime.utcnow)
    interview_date = db.Column(db.DateTime)

class Resume(db.Model):
    __tablename__ = 'resumes'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    skills = db.Column(db.Text)
    projects = db.Column(db.Text)
    education = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class JobReferral(db.Model):
    __tablename__ = 'job_referrals'
    
    id = db.Column(db.Integer, primary_key=True)
    alumni_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    company = db.Column(db.String(100), nullable=False)
    position = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    apply_link = db.Column(db.String(200))
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)

class MentorshipSlot(db.Model):
    __tablename__ = 'mentorship_slots'
    
    id = db.Column(db.Integer, primary_key=True)
    alumni_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    topic = db.Column(db.String(200))
    booked_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    is_booked = db.Column(db.Boolean, default=False)

# Create tables
with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ==================== HELPER FUNCTIONS ====================

def send_email_notification(to_email, subject, body):
    """Simple email function (prints to console for testing)"""
    print(f"\n📧 EMAIL SENT:")
    print(f"To: {to_email}")
    print(f"Subject: {subject}")
    print(f"Body: {body}\n")
    return True

def get_eligible_students(min_cgpa, max_backlogs, branches):
    """Get list of eligible students"""
    students = User.query.filter_by(role='student').all()
    eligible = []
    for student in students:
        if (student.cgpa and student.cgpa >= min_cgpa and 
            student.backlogs <= max_backlogs and 
            student.branch in branches):
            eligible.append(student)
    return eligible

def get_chatbot_response(message):
    """Simple chatbot responses"""
    message = message.lower().strip()
    
    if re.search(r'hello|hi|hey', message):
        return "Hello! I'm PlacementBot. How can I help you today?"
    
    if re.search(r'drive|company|placement', message):
        return "Placement drives are announced by the TPO. Check your dashboard for upcoming drives!"
    
    if re.search(r'eligib|criteria|cutoff|cgpa|backlog', message):
        return "Eligibility criteria varies by company. Usually need 7.0+ CGPA and no backlogs."
    
    if re.search(r'resume|build|cv', message):
        return "Use Resume Wizard in Student Dashboard to build your resume!"
    
    if re.search(r'interview|schedule', message):
        return "Interview schedules are in your Application Tracker."
    
    if re.search(r'alumni|referral', message):
        return "Check Alumni section for job referrals from seniors!"
    
    if re.search(r'contact|tpo|office', message):
        return "Contact Placement Office: placement@xyzcollege.edu or +91-1234567890"
    
    if re.search(r'login|signup', message):
        return "Use Login/Signup buttons on top right corner!"
    
    return "I can help with: drives, eligibility, resume, interviews, alumni, contact info. What do you need?"

def generate_resume_pdf(user, resume_data):
    """Generate PDF resume"""
    filename = f"resume_{user.username}.pdf"
    
    doc = SimpleDocTemplate(filename, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        alignment=1
    )
    
    # Add content
    story.append(Paragraph("XYZ College of Engineering", title_style))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(f"<b>{resume_data.get('full_name', user.username)}</b>", styles['Heading2']))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph(f"Email: {resume_data.get('email', user.email)}", styles['Normal']))
    story.append(Paragraph(f"Phone: {resume_data.get('phone', user.phone)}", styles['Normal']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("<b>EDUCATION</b>", styles['Heading3']))
    story.append(Paragraph(f"{resume_data.get('branch', '')} - CGPA: {resume_data.get('cgpa', '')}", styles['Normal']))
    story.append(Paragraph(resume_data.get('institution', ''), styles['Normal']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("<b>SKILLS</b>", styles['Heading3']))
    story.append(Paragraph(resume_data.get('skills', ''), styles['Normal']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("<b>PROJECTS</b>", styles['Heading3']))
    story.append(Paragraph(resume_data.get('projects', ''), styles['Normal']))
    
    doc.build(story)
    return filename

# ==================== ROUTES ====================

@app.route('/')
def index():
    """Home page"""
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Placement Pro</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f8f9fa; }
            .navbar { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1rem; }
            .navbar-brand { color: white; font-size: 1.8rem; font-weight: bold; }
            .navbar-brand i { margin-right: 10px; }
            .nav-link { color: white !important; }
            .hero { 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 400px;
                display: flex;
                align-items: center;
                color: white;
                text-align: center;
            }
            .hero h1 { font-size: 3.5rem; margin-bottom: 1rem; }
            .hero p { font-size: 1.2rem; opacity: 0.9; }
            .role-card {
                background: white;
                border-radius: 15px;
                padding: 2rem;
                text-align: center;
                box-shadow: 0 10px 30px rgba(0,0,0,0.1);
                transition: transform 0.3s;
                cursor: pointer;
                text-decoration: none;
                color: inherit;
                display: block;
                margin-bottom: 20px;
            }
            .role-card:hover {
                transform: translateY(-10px);
                box-shadow: 0 20px 40px rgba(0,0,0,0.2);
            }
            .role-card i { font-size: 3rem; margin-bottom: 1rem; }
            .role-card h3 { font-size: 1.2rem; margin: 0; }
            .section { padding: 4rem 0; }
            .section h2 { text-align: center; margin-bottom: 3rem; }
            .chatbot-widget {
                position: fixed;
                bottom: 20px;
                right: 20px;
                z-index: 1000;
            }
            .chatbot-toggle {
                width: 60px;
                height: 60px;
                border-radius: 50%;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                cursor: pointer;
                box-shadow: 0 5px 20px rgba(0,0,0,0.2);
                font-size: 24px;
            }
            .chatbot-container {
                position: absolute;
                bottom: 80px;
                right: 0;
                width: 300px;
                height: 400px;
                background: white;
                border-radius: 15px;
                box-shadow: 0 5px 30px rgba(0,0,0,0.2);
                display: none;
                flex-direction: column;
                overflow: hidden;
            }
            .chatbot-container.active { display: flex; }
            .chatbot-header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 15px;
            }
            .chatbot-messages {
                flex: 1;
                padding: 15px;
                overflow-y: auto;
                background: #f8f9fa;
            }
            .message {
                margin-bottom: 10px;
                padding: 10px;
                border-radius: 10px;
                max-width: 80%;
            }
            .bot-message {
                background: white;
                align-self: flex-start;
            }
            .user-message {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                margin-left: auto;
            }
            .chatbot-input {
                display: flex;
                padding: 10px;
                background: white;
                border-top: 1px solid #ddd;
            }
            .chatbot-input input {
                flex: 1;
                padding: 8px;
                border: 1px solid #ddd;
                border-radius: 20px;
                outline: none;
            }
            .chatbot-input button {
                width: 40px;
                height: 40px;
                border-radius: 50%;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                margin-left: 10px;
            }
            footer {
                background: #2c3e50;
                color: white;
                padding: 2rem 0;
                margin-top: 2rem;
            }
        </style>
    </head>
    <body>
        <!-- Navigation -->
        <nav class="navbar navbar-expand-lg">
            <div class="container">
                <a class="navbar-brand" href="/">
                    <i class="fas fa-briefcase"></i> Placement Pro
                </a>
                <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                    <span class="navbar-toggler-icon"></span>
                </button>
                <div class="collapse navbar-collapse" id="navbarNav">
                    <ul class="navbar-nav ms-auto">
                        <li class="nav-item">
                            <a class="nav-link" href="#about">About</a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="#contact">Contact</a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/login">Login</a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/signup">Sign Up</a>
                        </li>
                    </ul>
                </div>
            </div>
        </nav>

        <!-- Hero Section -->
        <section class="hero">
            <div class="container">
                <h1>Placement Pro</h1>
                <p class="lead">Your Complete Career Management Solution</p>
            </div>
        </section>

        <!-- Role Selection -->
        <section class="section">
            <div class="container">
                <h2>Select Your Role</h2>
                <div class="row">
                    <div class="col-md-3">
                        <a href="/login?role=tpo" class="role-card">
                            <i class="fas fa-user-tie" style="color: #667eea;"></i>
                            <h3>TPO Admin</h3>
                        </a>
                    </div>
                    <div class="col-md-3">
                        <a href="/login?role=student" class="role-card">
                            <i class="fas fa-user-graduate" style="color: #48c78e;"></i>
                            <h3>Student</h3>
                        </a>
                    </div>
                    <div class="col-md-3">
                        <a href="/login?role=alumni" class="role-card">
                            <i class="fas fa-user-tie" style="color: #3e8ed0;"></i>
                            <h3>Alumni</h3>
                        </a>
                    </div>
                    <div class="col-md-3">
                        <a href="/login?role=analyst" class="role-card">
                            <i class="fas fa-chart-line" style="color: #f48c06;"></i>
                            <h3>Analyst</h3>
                        </a>
                    </div>
                </div>
            </div>
        </section>

        <!-- About Section -->
        <section id="about" class="section bg-light">
            <div class="container">
                <h2>About XYZ College of Engineering</h2>
                <div class="row">
                    <div class="col-lg-8 mx-auto">
                        <div class="card p-4">
                            <p class="lead">XYZ College of Engineering, established in 2000, is one of India's premier engineering institutions. With a strong focus on academic excellence and industry partnerships, we have consistently achieved placement records of over 95% for the past decade.</p>
                            <h5 class="mt-4">Our Placement Highlights:</h5>
                            <ul class="list-unstyled">
                                <li><i class="fas fa-check-circle text-success me-2"></i>150+ Recruiting Companies Annually</li>
                                <li><i class="fas fa-check-circle text-success me-2"></i>Highest Package: ₹45 LPA</li>
                                <li><i class="fas fa-check-circle text-success me-2"></i>Average Package: ₹12 LPA</li>
                                <li><i class="fas fa-check-circle text-success me-2"></i>5000+ Alumni Network</li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <!-- Features -->
        <section class="section">
            <div class="container">
                <h2>Key Features</h2>
                <div class="row">
                    <div class="col-md-4 mb-4">
                        <div class="card h-100 p-3">
                            <i class="fas fa-brain fa-3x text-primary mb-3"></i>
                            <h5>Criteria Engine</h5>
                            <p>Intelligent filtering of eligible students</p>
                        </div>
                    </div>
                    <div class="col-md-4 mb-4">
                        <div class="card h-100 p-3">
                            <i class="fas fa-file-alt fa-3x text-success mb-3"></i>
                            <h5>Resume Wizard</h5>
                            <p>Build professional resumes instantly</p>
                        </div>
                    </div>
                    <div class="col-md-4 mb-4">
                        <div class="card h-100 p-3">
                            <i class="fas fa-handshake fa-3x text-info mb-3"></i>
                            <h5>Alumni Connect</h5>
                            <p>Job referrals and mentorship</p>
                        </div>
                    </div>
                    <div class="col-md-4 mb-4">
                        <div class="card h-100 p-3">
                            <i class="fas fa-chart-pie fa-3x text-warning mb-3"></i>
                            <h5>Skill Gap Analysis</h5>
                            <p>Data-driven career preparation</p>
                        </div>
                    </div>
                    <div class="col-md-4 mb-4">
                        <div class="card h-100 p-3">
                            <i class="fas fa-robot fa-3x text-danger mb-3"></i>
                            <h5>PlacementBot 24/7</h5>
                            <p>Instant answers to your queries</p>
                        </div>
                    </div>
                    <div class="col-md-4 mb-4">
                        <div class="card h-100 p-3">
                            <i class="fas fa-calendar-alt fa-3x text-secondary mb-3"></i>
                            <h5>Interview Scheduler</h5>
                            <p>Hassle-free scheduling</p>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <!-- Contact Section -->
        <section id="contact" class="section bg-light">
            <div class="container">
                <h2>Contact Us</h2>
                <div class="row">
                    <div class="col-lg-6 mx-auto">
                        <div class="card p-4">
                            <form>
                                <div class="mb-3">
                                    <input type="text" class="form-control" placeholder="Your Name">
                                </div>
                                <div class="mb-3">
                                    <input type="email" class="form-control" placeholder="Your Email">
                                </div>
                                <div class="mb-3">
                                    <textarea class="form-control" rows="4" placeholder="Your Message"></textarea>
                                </div>
                                <button type="submit" class="btn btn-primary w-100">Send Message</button>
                            </form>
                            <hr>
                            <div class="text-center">
                                <p><i class="fas fa-envelope me-2"></i> placement@xyzcollege.edu</p>
                                <p><i class="fas fa-phone me-2"></i> +91-1234567890</p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <!-- Footer -->
        <footer>
            <div class="container text-center">
                <p>&copy; 2024 Placement Pro. All rights reserved.</p>
            </div>
        </footer>

        <!-- Chatbot Widget -->
        <div class="chatbot-widget">
            <button class="chatbot-toggle" onclick="toggleChatbot()">
                <i class="fas fa-robot"></i>
            </button>
            <div class="chatbot-container" id="chatbotContainer">
                <div class="chatbot-header">
                    <h5><i class="fas fa-robot"></i> PlacementBot 24/7</h5>
                    <button class="btn-close btn-close-white" onclick="toggleChatbot()"></button>
                </div>
                <div class="chatbot-messages" id="chatbotMessages">
                    <div class="message bot-message">
                        Hello! I'm PlacementBot. How can I help you?
                    </div>
                </div>
                <div class="chatbot-input">
                    <input type="text" id="chatbotInput" placeholder="Type your question..." onkeypress="if(event.key=='Enter') sendMessage()">
                    <button onclick="sendMessage()"><i class="fas fa-paper-plane"></i></button>
                </div>
            </div>
        </div>

        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
        <script>
            function toggleChatbot() {
                document.getElementById('chatbotContainer').classList.toggle('active');
            }

            function sendMessage() {
                const input = document.getElementById('chatbotInput');
                const message = input.value.trim();
                if (!message) return;

                // Add user message
                const messages = document.getElementById('chatbotMessages');
                const userDiv = document.createElement('div');
                userDiv.className = 'message user-message';
                userDiv.textContent = message;
                messages.appendChild(userDiv);

                // Clear input
                input.value = '';

                // Send to server
                fetch('/chatbot', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({message: message})
                })
                .then(response => response.json())
                .then(data => {
                    const botDiv = document.createElement('div');
                    botDiv.className = 'message bot-message';
                    botDiv.textContent = data.response;
                    messages.appendChild(botDiv);
                    messages.scrollTop = messages.scrollHeight;
                });
            }
        </script>
    </body>
    </html>
    '''

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')
        
        user = User.query.filter_by(username=username, role=role).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            if role == 'tpo':
                return redirect(url_for('tpo_dashboard'))
            elif role == 'student':
                return redirect(url_for('student_dashboard'))
            elif role == 'alumni':
                return redirect(url_for('alumni_dashboard'))
            elif role == 'analyst':
                return redirect(url_for('skill_gap_analysis'))
        
        return '''
        <script>
            alert('Invalid username or password');
            window.location.href = '/login';
        </script>
        '''
    
    # Login form HTML
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Login - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
            }
            .login-card {
                background: white;
                border-radius: 15px;
                padding: 2rem;
                box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="row justify-content-center">
                <div class="col-md-6 col-lg-4">
                    <div class="login-card">
                        <h2 class="text-center mb-4">Login</h2>
                        <form method="POST">
                            <div class="mb-3">
                                <label class="form-label">Username</label>
                                <input type="text" name="username" class="form-control" required pattern="[a-zA-Z0-9]+" title="Only letters and numbers">
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Password</label>
                                <input type="password" name="password" class="form-control" required pattern="[0-9]+" title="Only numbers">
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Role</label>
                                <select name="role" class="form-select" required>
                                    <option value="tpo">TPO Admin</option>
                                    <option value="student">Student</option>
                                    <option value="alumni">Alumni</option>
                                    <option value="analyst">Analyst</option>
                                </select>
                            </div>
                            <button type="submit" class="btn btn-primary w-100">Login</button>
                        </form>
                        <p class="text-center mt-3">
                            Don't have account? <a href="/signup">Sign Up</a>
                        </p>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """Signup page"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')
        phone = request.form.get('phone')
        
        # Validation
        if not username.isalnum():
            return '<script>alert("Username must contain only letters and numbers"); window.location.href="/signup";</script>'
        
        if not password.isdigit():
            return '<script>alert("Password must contain only numbers"); window.location.href="/signup";</script>'
        
        if User.query.filter_by(username=username).first():
            return '<script>alert("Username already exists"); window.location.href="/signup";</script>'
        
        if User.query.filter_by(email=email).first():
            return '<script>alert("Email already registered"); window.location.href="/signup";</script>'
        
        # Create user
        new_user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
            role=role,
            phone=phone
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        return '<script>alert("Account created! Please login."); window.location.href="/login";</script>'
    
    # Signup form HTML
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Sign Up - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
            }
            .signup-card {
                background: white;
                border-radius: 15px;
                padding: 2rem;
                box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="row justify-content-center">
                <div class="col-md-6">
                    <div class="signup-card">
                        <h2 class="text-center mb-4">Create Account</h2>
                        <form method="POST">
                            <div class="mb-3">
                                <label class="form-label">Username (letters & numbers only)</label>
                                <input type="text" name="username" class="form-control" required pattern="[a-zA-Z0-9]+">
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Email</label>
                                <input type="email" name="email" class="form-control" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Password (numbers only)</label>
                                <input type="password" name="password" class="form-control" required pattern="[0-9]+">
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Phone</label>
                                <input type="text" name="phone" class="form-control">
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Role</label>
                                <select name="role" class="form-select" required>
                                    <option value="student">Student</option>
                                    <option value="alumni">Alumni</option>
                                    <option value="tpo">TPO Admin</option>
                                    <option value="analyst">Analyst</option>
                                </select>
                            </div>
                            <button type="submit" class="btn btn-primary w-100">Sign Up</button>
                        </form>
                        <p class="text-center mt-3">
                            Already have account? <a href="/login">Login</a>
                        </p>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# ==================== TPO ROUTES ====================

@app.route('/tpo-dashboard')
@login_required
def tpo_dashboard():
    if current_user.role != 'tpo':
        return redirect(url_for('index'))
    
    drives = Drive.query.filter_by(created_by=current_user.id).all()
    
    # TPO Dashboard HTML
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>TPO Dashboard - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            body { background: #f8f9fa; }
            .sidebar {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                color: white;
                padding: 20px;
            }
            .sidebar a {
                color: white;
                text-decoration: none;
                display: block;
                padding: 10px;
                margin: 5px 0;
                border-radius: 5px;
            }
            .sidebar a:hover { background: rgba(255,255,255,0.1); }
            .main-content { padding: 20px; }
            .stat-card {
                background: white;
                border-radius: 10px;
                padding: 20px;
                margin-bottom: 20px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
        </style>
    </head>
    <body>
        <div class="container-fluid">
            <div class="row">
                <div class="col-md-2 sidebar">
                    <h4 class="mb-4"><i class="fas fa-briefcase"></i> Placement Pro</h4>
                    <a href="/tpo-dashboard"><i class="fas fa-home"></i> Dashboard</a>
                    <a href="/criteria-engine"><i class="fas fa-cogs"></i> Criteria Engine</a>
                    <a href="/calendar"><i class="fas fa-calendar"></i> Calendar</a>
                    <a href="/logout"><i class="fas fa-sign-out"></i> Logout</a>
                </div>
                <div class="col-md-10 main-content">
                    <h2 class="mb-4">TPO Dashboard</h2>
                    
                    <div class="row">
                        <div class="col-md-4">
                            <div class="stat-card">
                                <h5>Total Drives</h5>
                                <h2>''' + str(len(drives)) + '''</h2>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="stat-card">
                                <h5>Active Drives</h5>
                                <h2>''' + str(len([d for d in drives if d.drive_date >= datetime.now()])) + '''</h2>
                            </div>
                        </div>
                    </div>
                    
                    <div class="card mt-4">
                        <div class="card-header">
                            <h5>Recent Drives</h5>
                        </div>
                        <div class="card-body">
                            <table class="table">
                                <thead>
                                    <tr>
                                        <th>Drive Name</th>
                                        <th>Company</th>
                                        <th>Min CGPA</th>
                                        <th>Date</th>
                                    </tr>
                                </thead>
                                <tbody>
    '''
    
    for drive in drives:
        html += f'''
        <tr>
            <td>{drive.name}</td>
            <td>{drive.company}</td>
            <td>{drive.min_cgpa}</td>
            <td>{drive.drive_date.strftime('%Y-%m-%d')}</td>
        </tr>
        '''
    
    html += '''
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''
    return html

@app.route('/criteria-engine', methods=['GET', 'POST'])
@login_required
def criteria_engine():
    if current_user.role != 'tpo':
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        drive_name = request.form.get('drive_name')
        company = request.form.get('company')
        min_cgpa = float(request.form.get('min_cgpa'))
        backlogs = int(request.form.get('backlogs_allowed'))
        branches = request.form.get('branches')
        drive_date = datetime.strptime(request.form.get('drive_date'), '%Y-%m-%d')
        
        # Create drive
        drive = Drive(
            name=drive_name,
            company=company,
            min_cgpa=min_cgpa,
            max_backlogs=backlogs,
            branches=branches,
            drive_date=drive_date,
            created_by=current_user.id
        )
        db.session.add(drive)
        db.session.commit()
        
        # Get eligible students
        eligible = get_eligible_students(min_cgpa, backlogs, branches.split(','))
        
        # Store in session
        session['current_drive_id'] = drive.id
        session['eligible_students'] = [s.id for s in eligible]
        
        html = f'''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Criteria Engine - Placement Pro</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
            <style>
                body {{ background: #f8f9fa; padding: 20px; }}
                .container {{ max-width: 600px; margin: auto; }}
                .card {{ border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.1); }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="card">
                    <div class="card-header bg-primary text-white">
                        <h4>Drive Created Successfully!</h4>
                    </div>
                    <div class="card-body">
                        <h5 class="text-success">{len(eligible)} Students Eligible</h5>
                        <button class="btn btn-success mt-3" onclick="notifyStudents()">
                            Notify All Students
                        </button>
                        <a href="/tpo-dashboard" class="btn btn-secondary mt-3">Back to Dashboard</a>
                    </div>
                </div>
            </div>
            <script>
                function notifyStudents() {{
                    fetch('/notify-eligible')
                        .then(response => response.json())
                        .then(data => alert(data.message));
                }}
            </script>
        </body>
        </html>
        '''
        return html
    
    # Criteria engine form
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Criteria Engine - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { background: #f8f9fa; padding: 20px; }
            .container { max-width: 600px; margin: auto; }
            .card { border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.1); }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="card">
                <div class="card-header bg-primary text-white">
                    <h4>Create New Drive</h4>
                </div>
                <div class="card-body">
                    <form method="POST">
                        <div class="mb-3">
                            <label>Drive Name</label>
                            <input type="text" name="drive_name" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Company</label>
                            <input type="text" name="company" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Minimum CGPA</label>
                            <input type="number" step="0.1" name="min_cgpa" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Backlogs Allowed</label>
                            <input type="number" name="backlogs_allowed" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Branches (comma separated)</label>
                            <input type="text" name="branches" class="form-control" placeholder="CS,MCA,IT" required>
                        </div>
                        <div class="mb-3">
                            <label>Drive Date</label>
                            <input type="date" name="drive_date" class="form-control" required>
                        </div>
                        <button type="submit" class="btn btn-primary">Check Eligibility</button>
                        <a href="/tpo-dashboard" class="btn btn-secondary">Back</a>
                    </form>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/notify-eligible')
@login_required
def notify_eligible():
    if current_user.role != 'tpo':
        return jsonify({'error': 'Access denied'})
    
    drive_id = session.get('current_drive_id')
    student_ids = session.get('eligible_students', [])
    
    if not drive_id or not student_ids:
        return jsonify({'message': 'No eligible students found'})
    
    drive = Drive.query.get(drive_id)
    students = User.query.filter(User.id.in_(student_ids)).all()
    
    for student in students:
        send_email_notification(
            student.email,
            f"Eligible for {drive.name} Drive",
            f"You are eligible for {drive.name} drive at {drive.company} on {drive.drive_date.strftime('%Y-%m-%d')}"
        )
    
    return jsonify({'message': f'Notified {len(students)} students'})

@app.route('/calendar')
@login_required
def calendar():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Calendar - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <h2>Interview Calendar</h2>
            <div class="alert alert-info">
                Calendar feature - Select dates to schedule interviews
            </div>
        </div>
    </body>
    </html>
    '''

# ==================== STUDENT ROUTES ====================

@app.route('/student-dashboard')
@login_required
def student_dashboard():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    applications = Application.query.filter_by(student_id=current_user.id).all()
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Student Dashboard - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            body { background: #f8f9fa; }
            .sidebar {
                background: linear-gradient(135deg, #48c78e 0%, #257953 100%);
                min-height: 100vh;
                color: white;
                padding: 20px;
            }
            .sidebar a {
                color: white;
                text-decoration: none;
                display: block;
                padding: 10px;
                margin: 5px 0;
                border-radius: 5px;
            }
            .sidebar a:hover { background: rgba(255,255,255,0.1); }
            .main-content { padding: 20px; }
            .action-card {
                background: white;
                border-radius: 10px;
                padding: 20px;
                text-align: center;
                cursor: pointer;
                transition: transform 0.3s;
            }
            .action-card:hover {
                transform: translateY(-5px);
                box-shadow: 0 10px 20px rgba(0,0,0,0.1);
            }
        </style>
    </head>
    <body>
        <div class="container-fluid">
            <div class="row">
                <div class="col-md-2 sidebar">
                    <h4 class="mb-4"><i class="fas fa-user-graduate"></i> Student</h4>
                    <a href="/student-dashboard"><i class="fas fa-home"></i> Dashboard</a>
                    <a href="/build-resume"><i class="fas fa-file-alt"></i> Build Resume</a>
                    <a href="/live-feed"><i class="fas fa-rss"></i> Live Feed</a>
                    <a href="/application-tracker"><i class="fas fa-chart-line"></i> Applications</a>
                    <a href="/job-referrals"><i class="fas fa-briefcase"></i> Job Referrals</a>
                    <a href="/mentorship-slots"><i class="fas fa-handshake"></i> Mentorship</a>
                    <a href="/skill-gap-analysis"><i class="fas fa-chart-pie"></i> Skill Gap</a>
                    <a href="/logout"><i class="fas fa-sign-out"></i> Logout</a>
                </div>
                <div class="col-md-10 main-content">
                    <h2 class="mb-4">Welcome, ''' + current_user.username + '''!</h2>
                    
                    <div class="row">
                        <div class="col-md-3">
                            <a href="/build-resume" style="text-decoration: none; color: inherit;">
                                <div class="action-card">
                                    <i class="fas fa-file-alt fa-3x text-success mb-3"></i>
                                    <h5>Build Resume</h5>
                                </div>
                            </a>
                        </div>
                        <div class="col-md-3">
                            <a href="/live-feed" style="text-decoration: none; color: inherit;">
                                <div class="action-card">
                                    <i class="fas fa-rss fa-3x text-primary mb-3"></i>
                                    <h5>Live Feed</h5>
                                </div>
                            </a>
                        </div>
                        <div class="col-md-3">
                            <a href="/application-tracker" style="text-decoration: none; color: inherit;">
                                <div class="action-card">
                                    <i class="fas fa-chart-line fa-3x text-warning mb-3"></i>
                                    <h5>Applications</h5>
                                </div>
                            </a>
                        </div>
                        <div class="col-md-3">
                            <a href="/skill-gap-analysis" style="text-decoration: none; color: inherit;">
                                <div class="action-card">
                                    <i class="fas fa-chart-pie fa-3x text-info mb-3"></i>
                                    <h5>Skill Gap</h5>
                                </div>
                            </a>
                        </div>
                    </div>
                    
                    <div class="card mt-4">
                        <div class="card-header">
                            <h5>Your Applications (''' + str(len(applications)) + ''')</h5>
                        </div>
                        <div class="card-body">
                            <table class="table">
                                <thead>
                                    <tr>
                                        <th>Drive</th>
                                        <th>Status</th>
                                        <th>Applied Date</th>
                                    </tr>
                                </thead>
                                <tbody>
    '''
    
    for app in applications:
        drive = Drive.query.get(app.drive_id)
        html += f'''
        <tr>
            <td>{drive.name} ({drive.company})</td>
            <td><span class="badge bg-info">{app.status}</span></td>
            <td>{app.applied_date.strftime('%Y-%m-%d')}</td>
        </tr>
        '''
    
    html += '''
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''
    return html

@app.route('/build-resume', methods=['GET', 'POST'])
@login_required
def build_resume():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        data = {
            'full_name': request.form.get('full_name'),
            'email': request.form.get('email'),
            'phone': request.form.get('phone'),
            'skills': request.form.get('skills'),
            'projects': request.form.get('projects'),
            'cgpa': request.form.get('cgpa'),
            'branch': request.form.get('branch'),
            'institution': request.form.get('institution')
        }
        
        # Update user
        current_user.full_name = data['full_name']
        current_user.email = data['email']
        current_user.phone = data['phone']
        current_user.skills = data['skills']
        current_user.cgpa = float(data['cgpa']) if data['cgpa'] else None
        current_user.branch = data['branch']
        current_user.institution = data['institution']
        
        # Save resume
        resume = Resume(
            student_id=current_user.id,
            skills=data['skills'],
            projects=data['projects'],
            education=f"{data['branch']} from {data['institution']}, CGPA: {data['cgpa']}"
        )
        db.session.add(resume)
        db.session.commit()
        
        # Generate PDF
        filename = generate_resume_pdf(current_user, data)
        
        return send_file(filename, as_attachment=True, download_name=f"{data['full_name']}_resume.pdf")
    
    # Resume builder form
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Build Resume - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { background: #f8f9fa; padding: 20px; }
            .container { max-width: 800px; margin: auto; }
            .card { border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.1); }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="card">
                <div class="card-header bg-success text-white">
                    <h4>Resume Wizard - Build Your Resume</h4>
                </div>
                <div class="card-body">
                    <form method="POST">
                        <div class="row">
                            <div class="col-md-6 mb-3">
                                <label>Full Name</label>
                                <input type="text" name="full_name" class="form-control" required>
                            </div>
                            <div class="col-md-6 mb-3">
                                <label>Email</label>
                                <input type="email" name="email" class="form-control" required>
                            </div>
                        </div>
                        
                        <div class="row">
                            <div class="col-md-6 mb-3">
                                <label>Phone</label>
                                <input type="text" name="phone" class="form-control" required>
                            </div>
                            <div class="col-md-6 mb-3">
                                <label>Branch</label>
                                <input type="text" name="branch" class="form-control" required>
                            </div>
                        </div>
                        
                        <div class="row">
                            <div class="col-md-6 mb-3">
                                <label>CGPA</label>
                                <input type="number" step="0.1" name="cgpa" class="form-control" required>
                            </div>
                            <div class="col-md-6 mb-3">
                                <label>Institution</label>
                                <input type="text" name="institution" class="form-control" required>
                            </div>
                        </div>
                        
                        <div class="mb-3">
                            <label>Skills (comma separated)</label>
                            <input type="text" name="skills" class="form-control" placeholder="Python, Java, SQL" required>
                        </div>
                        
                        <div class="mb-3">
                            <label>Projects</label>
                            <textarea name="projects" class="form-control" rows="3" placeholder="Describe your projects"></textarea>
                        </div>
                        
                        <button type="submit" class="btn btn-success">Generate Resume PDF</button>
                        <a href="/student-dashboard" class="btn btn-secondary">Back</a>
                    </form>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/live-feed')
@login_required
def live_feed():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    # Get eligible drives
    drives = Drive.query.filter(
        Drive.min_cgpa <= (current_user.cgpa or 0),
        Drive.max_backlogs >= (current_user.backlogs or 0)
    ).all()
    
    # Filter by branch
    eligible = []
    for drive in drives:
        if current_user.branch and current_user.branch in drive.branches.split(','):
            eligible.append(drive)
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Live Feed - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <h2>Drives You're Eligible For</h2>
            <div class="row">
    '''
    
    for drive in eligible:
        applied = Application.query.filter_by(
            student_id=current_user.id, 
            drive_id=drive.id
        ).first()
        
        html += f'''
        <div class="col-md-4 mb-3">
            <div class="card">
                <div class="card-body">
                    <h5>{drive.name}</h5>
                    <p>Company: {drive.company}</p>
                    <p>Date: {drive.drive_date.strftime('%Y-%m-%d')}</p>
                    <p>Min CGPA: {drive.min_cgpa}</p>
        '''
        
        if applied:
            html += '<span class="badge bg-success">Applied</span>'
        else:
            html += f'<a href="/apply-drive/{drive.id}" class="btn btn-primary">Apply Now</a>'
        
        html += '''
                </div>
            </div>
        </div>
        '''
    
    html += '''
            </div>
        </div>
    </body>
    </html>
    '''
    return html

@app.route('/apply-drive/<int:drive_id>')
@login_required
def apply_drive(drive_id):
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    # Check if already applied
    existing = Application.query.filter_by(
        student_id=current_user.id,
        drive_id=drive_id
    ).first()
    
    if not existing:
        app = Application(
            student_id=current_user.id,
            drive_id=drive_id
        )
        db.session.add(app)
        db.session.commit()
    
    return redirect(url_for('live_feed'))

@app.route('/application-tracker')
@login_required
def application_tracker():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    applications = Application.query.filter_by(student_id=current_user.id).all()
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Application Tracker - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <h2>Your Applications</h2>
            <table class="table">
                <thead>
                    <tr>
                        <th>Drive</th>
                        <th>Company</th>
                        <th>Status</th>
                        <th>Applied Date</th>
                        <th>Interview Date</th>
                    </tr>
                </thead>
                <tbody>
    '''
    
    for app in applications:
        drive = Drive.query.get(app.drive_id)
        status_colors = {
            'Applied': 'info',
            'Aptitude': 'primary',
            'Cleared': 'success',
            'Interview Scheduled': 'warning',
            'Selected': 'success'
        }
        color = status_colors.get(app.status, 'secondary')
        
        html += f'''
        <tr>
            <td>{drive.name}</td>
            <td>{drive.company}</td>
            <td><span class="badge bg-{color}">{app.status}</span></td>
            <td>{app.applied_date.strftime('%Y-%m-%d')}</td>
            <td>{app.interview_date.strftime('%Y-%m-%d') if app.interview_date else 'Not scheduled'}</td>
        </tr>
        '''
    
    html += '''
                </tbody>
            </table>
        </div>
    </body>
    </html>
    '''
    return html

# ==================== ALUMNI ROUTES ====================

@app.route('/alumni-dashboard')
@login_required
def alumni_dashboard():
    if current_user.role != 'alumni':
        return redirect(url_for('index'))
    
    referrals = JobReferral.query.filter_by(alumni_id=current_user.id).all()
    slots = MentorshipSlot.query.filter_by(alumni_id=current_user.id).all()
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Alumni Dashboard - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { background: #f8f9fa; }
            .sidebar {
                background: linear-gradient(135deg, #3e8ed0 0%, #1c4e7c 100%);
                min-height: 100vh;
                color: white;
                padding: 20px;
            }
            .sidebar a {
                color: white;
                text-decoration: none;
                display: block;
                padding: 10px;
            }
            .main-content { padding: 20px; }
        </style>
    </head>
    <body>
        <div class="container-fluid">
            <div class="row">
                <div class="col-md-2 sidebar">
                    <h4><i class="fas fa-user-tie"></i> Alumni</h4>
                    <a href="/alumni-dashboard">Dashboard</a>
                    <a href="/post-referral-form">Post Job Referral</a>
                    <a href="/create-mentorship-form">Create Mentorship</a>
                    <a href="/logout">Logout</a>
                </div>
                <div class="col-md-10 main-content">
                    <h2>Alumni Dashboard</h2>
                    
                    <div class="row mt-4">
                        <div class="col-md-6">
                            <div class="card">
                                <div class="card-header">
                                    <h5>Your Job Referrals</h5>
                                </div>
                                <div class="card-body">
    '''
    
    for ref in referrals:
        html += f'''
        <div class="mb-2">
            <strong>{ref.position}</strong> at {ref.company}
        </div>
        '''
    
    html += '''
                                </div>
                            </div>
                        </div>
                        
                        <div class="col-md-6">
                            <div class="card">
                                <div class="card-header">
                                    <h5>Your Mentorship Slots</h5>
                                </div>
                                <div class="card-body">
    '''
    
    for slot in slots:
        status = "Booked" if slot.is_booked else "Available"
        html += f'''
        <div class="mb-2">
            {slot.date.strftime('%Y-%m-%d')} - {slot.topic} ({status})
        </div>
        '''
    
    html += '''
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''
    return html

@app.route('/post-referral-form')
@login_required
def post_referral_form():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Post Job Referral</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <div class="card">
                <div class="card-header">
                    <h4>Post Job Referral</h4>
                </div>
                <div class="card-body">
                    <form method="POST" action="/post-referral">
                        <div class="mb-3">
                            <label>Company</label>
                            <input type="text" name="company" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Position</label>
                            <input type="text" name="position" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Description</label>
                            <textarea name="description" class="form-control" rows="3"></textarea>
                        </div>
                        <div class="mb-3">
                            <label>Apply Link</label>
                            <input type="url" name="apply_link" class="form-control">
                        </div>
                        <button type="submit" class="btn btn-primary">Post Referral</button>
                    </form>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/post-referral', methods=['POST'])
@login_required
def post_referral():
    if current_user.role != 'alumni':
        return redirect(url_for('index'))
    
    referral = JobReferral(
        alumni_id=current_user.id,
        company=request.form.get('company'),
        position=request.form.get('position'),
        description=request.form.get('description'),
        apply_link=request.form.get('apply_link')
    )
    db.session.add(referral)
    db.session.commit()
    
    return redirect(url_for('alumni_dashboard'))

@app.route('/create-mentorship-form')
@login_required
def create_mentorship_form():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Create Mentorship Slot</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <div class="card">
                <div class="card-header">
                    <h4>Create Mentorship Slot</h4>
                </div>
                <div class="card-body">
                    <form method="POST" action="/create-mentorship">
                        <div class="mb-3">
                            <label>Date</label>
                            <input type="date" name="date" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Topic</label>
                            <input type="text" name="topic" class="form-control" required>
                        </div>
                        <button type="submit" class="btn btn-primary">Create Slot</button>
                    </form>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/create-mentorship', methods=['POST'])
@login_required
def create_mentorship():
    if current_user.role != 'alumni':
        return redirect(url_for('index'))
    
    slot = MentorshipSlot(
        alumni_id=current_user.id,
        date=datetime.strptime(request.form.get('date'), '%Y-%m-%d'),
        topic=request.form.get('topic')
    )
    db.session.add(slot)
    db.session.commit()
    
    return redirect(url_for('alumni_dashboard'))

@app.route('/job-referrals')
@login_required
def job_referrals():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    referrals = JobReferral.query.all()
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Job Referrals - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <h2>Job Referrals from Alumni</h2>
            <div class="row">
    '''
    
    for ref in referrals:
        alumni = User.query.get(ref.alumni_id)
        html += f'''
        <div class="col-md-4 mb-3">
            <div class="card">
                <div class="card-body">
                    <h5>{ref.position}</h5>
                    <p>Company: {ref.company}</p>
                    <p>Posted by: {alumni.username}</p>
                    <p>{ref.description}</p>
                    <a href="{ref.apply_link}" class="btn btn-primary">Apply</a>
                </div>
            </div>
        </div>
        '''
    
    html += '''
            </div>
        </div>
    </body>
    </html>
    '''
    return html

@app.route('/mentorship-slots')
@login_required
def mentorship_slots():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    slots = MentorshipSlot.query.filter_by(is_booked=False).all()
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Mentorship Slots - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <h2>Available Mentorship Slots</h2>
            <div class="row">
    '''
    
    for slot in slots:
        alumni = User.query.get(slot.alumni_id)
        html += f'''
        <div class="col-md-4 mb-3">
            <div class="card">
                <div class="card-body">
                    <h5>{slot.topic}</h5>
                    <p>Mentor: {alumni.username}</p>
                    <p>Date: {slot.date.strftime('%Y-%m-%d')}</p>
                    <a href="/book-slot/{slot.id}" class="btn btn-primary">Book Slot</a>
                </div>
            </div>
        </div>
        '''
    
    html += '''
            </div>
        </div>
    </body>
    </html>
    '''
    return html

@app.route('/book-slot/<int:slot_id>')
@login_required
def book_slot(slot_id):
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    slot = MentorshipSlot.query.get(slot_id)
    if slot and not slot.is_booked:
        slot.is_booked = True
        slot.booked_by = current_user.id
        db.session.commit()
    
    return redirect(url_for('mentorship_slots'))

# ==================== ANALYST ROUTES ====================

@app.route('/skill-gap-analysis')
@login_required
def skill_gap_analysis():
    target_role = request.args.get('target_role', 'Data Analyst')
    
    skill_requirements = {
        'Data Analyst': ['Python', 'SQL', 'Excel', 'PowerBI', 'Tableau', 'Statistics'],
        'Software Developer': ['Python', 'Java', 'JavaScript', 'SQL', 'Data Structures', 'Algorithms'],
        'Web Developer': ['HTML', 'CSS', 'JavaScript', 'React', 'Node.js'],
        'Machine Learning': ['Python', 'TensorFlow', 'PyTorch', 'SQL', 'Statistics']
    }
    
    required = skill_requirements.get(target_role, [])
    
    if current_user.role == 'student' and current_user.skills:
        student_skills = [s.strip() for s in current_user.skills.split(',')]
        missing = [s for s in required if s not in student_skills]
    else:
        student_skills = []
        missing = required
    
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Skill Gap Analysis - Placement Pro</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container mt-4">
            <h2>Skill Gap Analysis</h2>
            
            <div class="card mb-4">
                <div class="card-body">
                    <form method="GET">
                        <label>Target Role:</label>
                        <select name="target_role" class="form-select" onchange="this.form.submit()">
                            <option value="Data Analyst">Data Analyst</option>
                            <option value="Software Developer">Software Developer</option>
                            <option value="Web Developer">Web Developer</option>
                            <option value="Machine Learning">Machine Learning</option>
                        </select>
                    </form>
                </div>
            </div>
            
            <div class="row">
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-header bg-primary text-white">
                            Required Skills for ''' + target_role + '''
                        </div>
                        <div class="card-body">
                            <ul>
    '''
    
    for skill in required:
        html += f'<li>{skill}</li>'
    
    html += '''
                            </ul>
                        </div>
                    </div>
                </div>
                
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-header bg-warning">
                            Your Skills
                        </div>
                        <div class="card-body">
                            <ul>
    '''
    
    for skill in student_skills:
        html += f'<li>{skill}</li>'
    
    html += '''
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="card mt-4">
                <div class="card-header bg-success text-white">
                    Skills to Learn (''' + str(len(missing)) + ''')
                </div>
                <div class="card-body">
    '''
    
    for skill in missing:
        html += f'''
        <div class="mb-3">
            <h5>{skill}</h5>
            <p>Recommended Learning Path:</p>
            <ul>
                <li><a href="https://www.coursera.org/courses?query={skill}">Coursera</a></li>
                <li><a href="https://www.udemy.com/courses/search/?q={skill}">Udemy</a></li>
                <li><a href="https://www.youtube.com/results?search_query={skill}+tutorial">YouTube</a></li>
            </ul>
        </div>
        '''
    
    html += '''
                </div>
            </div>
        </div>
    </body>
    </html>
    '''
    return html

# ==================== CHATBOT API ====================

@app.route('/chatbot', methods=['POST'])
def chatbot():
    data = request.get_json()
    message = data.get('message', '')
    response = get_chatbot_response(message)
    return jsonify({'response': response})

# ==================== RUN APP ====================

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 Placement Pro Website Starting...")
    print("="*50)
    print("\n📱 Open your browser and go to: http://localhost:5000")
    print("\n💡 Test Accounts:")
    print("   - Student: username: student123, password: 123456")
    print("   - TPO: username: tpo123, password: 123456")
    print("   - Alumni: username: alumni123, password: 123456")
    print("\n🔑 Login Rules:")
    print("   - Username: letters and numbers only")
    print("   - Password: numbers only")
    print("\n" + "="*50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)