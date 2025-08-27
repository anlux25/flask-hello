# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import os

app = Flask(__name__)

# Database configuration
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'your-secret-key-here'

# Initialize database
db = SQLAlchemy(app)

# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship to messages (one user can have many messages)
    messages = db.relationship('ContactMessage', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256')
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

# Updated ContactMessage Model with user relationship
class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign key to link message to user
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    def __repr__(self):
        return f'<ContactMessage {self.name}: {self.message[:50]}...>'

# Create tables
with app.app_context():
    db.create_all()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Helper function to get current user
def get_current_user():
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None

@app.route('/')
def home():
    current_user = get_current_user()
    return render_template('home.html', current_user=current_user)

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Basic validation
        if not username or not email or not password or not confirm_password:
            flash('All fields are required!', 'error')
            return render_template('register.html')
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long.', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('register.html')
        
        # Check if user already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists. Please choose a different one.', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered. Please use a different email.', 'error')
            return render_template('register.html')
        
        try:
            # Create new user
            new_user = User(username=username, email=email)
            new_user.set_password(password)
            
            db.session.add(new_user)
            db.session.commit()
            
            flash(f'Registration successful! Welcome, {username}!', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Please try again.', 'error')
            print(f"Registration error: {e}")
            return render_template('register.html')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return render_template('login.html')
        
        # Find user
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            # Login successful
            session['user_id'] = user.id
            session['username'] = user.username
            flash(f'Welcome back, {user.username}!', 'success')
            
            # Redirect to intended page or home
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('home'))
        else:
            flash('Invalid username or password.', 'error')
            return render_template('login.html')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    username = session.get('username', 'User')
    session.clear()
    flash(f'Goodbye, {username}! You have been logged out.', 'success')
    return redirect(url_for('home'))

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        # Get form data
        name = request.form['name']
        email = request.form['email']
        message = request.form['message']
        
        # Basic validation
        if not name or not email or not message:
            flash('All fields are required!', 'error')
            return render_template('contact.html')
        
        try:
            # Create new message record
            new_message = ContactMessage(
                name=name,
                email=email,
                message=message,
                user_id=session.get('user_id')  # Link to current user if logged in
            )
            
            # Save to database
            db.session.add(new_message)
            db.session.commit()
            
            # Success feedback
            flash(f'Thank you {name}! Your message has been saved successfully.', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash('Sorry, there was an error saving your message. Please try again.', 'error')
            print(f"Database error: {e}")
            return render_template('contact.html')
        
        return redirect(url_for('contact'))
    
    return render_template('contact.html')

@app.route('/profile')
@login_required
def profile():
    current_user = get_current_user()
    user_messages = ContactMessage.query.filter_by(user_id=current_user.id).order_by(ContactMessage.timestamp.desc()).all()
    
    return render_template('profile.html', current_user=current_user, messages=user_messages)

@app.route('/admin')
@login_required
def admin():
    current_user = get_current_user()
    
    # For now, let's make admin available to all logged-in users
    # In a real app, you'd check for admin role
    messages = ContactMessage.query.order_by(ContactMessage.timestamp.desc()).all()
    total_messages = ContactMessage.query.count()
    
    return render_template('admin.html', messages=messages, total=total_messages, current_user=current_user)

@app.route('/admin/message/<int:message_id>')
@login_required
def view_message(message_id):
    message = ContactMessage.query.get_or_404(message_id)
    return render_template('message_detail.html', message=message)

@app.route('/admin/delete/<int:message_id>', methods=['POST'])
@login_required
def delete_message(message_id):
    message = ContactMessage.query.get_or_404(message_id)
    
    try:
        db.session.delete(message)
        db.session.commit()
        flash(f'Message from {message.name} has been deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error deleting message. Please try again.', 'error')
        print(f"Delete error: {e}")
    
    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(debug=True)