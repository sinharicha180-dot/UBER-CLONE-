from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Ride, Payment
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///uber_clone.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/profile')
@login_required
def profile():
    total_earned = 0
    if current_user.is_driver:
        completed_rides = Ride.query.filter_by(driver_id=current_user.id, status='completed').all()
        total_earned = sum(ride.fare for ride in completed_rides)
    return render_template('profile.html', total_earned=total_earned)

@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        vehicle = request.form.get('vehicle', '').strip() if current_user.is_driver else current_user.vehicle

        if not name:
            flash('Please enter your name.', 'error')
        else:
            current_user.name = name
            current_user.phone = phone
            if current_user.is_driver:
                current_user.vehicle = vehicle
            db.session.commit()
            flash('Profile updated successfully.', 'success')
            return redirect(url_for('profile'))

    return render_template('edit_profile.html')

@app.route('/notifications')
@login_required
def notifications():
    notifications = []
    return render_template('notifications.html', notifications=notifications)

@app.route('/ride', methods=['GET', 'POST'])
@login_required
def ride():
    if request.method == 'POST':
        pickup = request.form.get('pickup', '').strip()
        dropoff = request.form.get('dropoff', '').strip()
        ride_type = request.form.get('ride_type', 'Standard')

        if not pickup or not dropoff:
            flash('Please enter both pickup and dropoff locations.', 'error')
        else:
            ride = Ride(
                rider_id=current_user.id,
                pickup=pickup,
                dropoff=dropoff,
                ride_type=ride_type,
                fare=8.99 + len(pickup) % 14,
                distance=round(len(pickup) * 0.5, 1),
                duration=int(len(pickup) * 2.5)
            )
            db.session.add(ride)
            db.session.commit()
            flash('Ride requested successfully!', 'success')
            return redirect(url_for('ride_detail', ride_id=ride.id))

    return render_template('ride.html')

@app.route('/ride/<int:ride_id>')
@login_required
def ride_detail(ride_id):
    ride = Ride.query.get_or_404(ride_id)
    if ride.rider_id != current_user.id and ride.driver_id != current_user.id:
        flash('Not authorized to view this ride.', 'error')
        return redirect(url_for('dashboard'))
    return render_template('ride_detail.html', ride=ride)

@app.route('/drive', methods=['GET', 'POST'])
def drive():
    if request.method == 'POST':
        name = request.form.get('driver_name', '').strip()
        vehicle = request.form.get('vehicle', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if not all([name, vehicle, phone, email, password]):
            flash('Please complete all fields.', 'error')
        elif '@' not in email or '.' not in email:
            flash('Please enter a valid email address.', 'error')
        elif User.query.filter_by(email=email).first():
            flash('Email already registered. Please log in instead.', 'error')
        else:
            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            user = User(name=name, email=email, password=hashed_password, is_driver=True, vehicle=vehicle, phone=phone)
            db.session.add(user)
            db.session.commit()
            flash('Driver account created! Please log in.', 'success')
            return redirect(url_for('login'))

    return render_template('drive.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        
        if not email:
            flash('Please enter an email address.', 'error')
        elif '@' not in email:
            flash('Please enter a valid email address (e.g., user@example.com).', 'error')
        elif not password:
            flash('Please enter your password.', 'error')
        else:
            user = User.query.filter_by(email=email).first()
            if user and check_password_hash(user.password, password):
                login_user(user)
                flash('Logged in successfully!', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid email or password. Please try again or sign up.', 'error')

    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        # Validation
        if not name:
            flash('Please enter your name.', 'error')
        elif not email:
            flash('Please enter an email address.', 'error')
        elif '@' not in email or '.' not in email:
            flash('Please enter a valid email (e.g., user@example.com).', 'error')
        elif not password or len(password) < 3:
            flash('Password must be at least 3 characters long.', 'error')
        elif User.query.filter_by(email=email).first():
            flash('This email is already registered. Please log in instead.', 'error')
        else:
            try:
                hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
                user = User(name=name, email=email, password=hashed_password)
                db.session.add(user)
                db.session.commit()
                flash('Account created successfully! Please log in.', 'success')
                return redirect(url_for('login'))
            except Exception as e:
                db.session.rollback()
                app.logger.exception('Signup failed')
                flash('Error creating account. Please try again.', 'error')

    return render_template('signup.html')

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_driver:
        rides = Ride.query.filter_by(driver_id=current_user.id).all()
        available_rides = Ride.query.filter_by(status='requested').all()
    else:
        rides = Ride.query.filter_by(rider_id=current_user.id).all()
        available_rides = []
    return render_template('dashboard.html', rides=rides, available_rides=available_rides)

@app.route('/wallet')
@login_required
def wallet():
    payments = Payment.query.filter_by(user_id=current_user.id).all()
    return render_template('wallet.html', payments=payments)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('home'))

@app.route('/accept_ride/<int:ride_id>')
@login_required
def accept_ride(ride_id):
    if not current_user.is_driver:
        flash('Only drivers can accept rides.', 'error')
        return redirect(url_for('dashboard'))

    ride = Ride.query.get_or_404(ride_id)
    if ride.status != 'requested':
        flash('Ride is no longer available.', 'error')
    else:
        ride.driver_id = current_user.id
        ride.status = 'accepted'
        db.session.commit()
        flash('Ride accepted!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/cancel_ride/<int:ride_id>', methods=['POST'])
@login_required
def cancel_ride(ride_id):
    ride = Ride.query.get_or_404(ride_id)
    if ride.rider_id != current_user.id and ride.driver_id != current_user.id:
        flash('Not authorized to cancel this ride.', 'error')
        return redirect(url_for('dashboard'))

    if ride.status in ['completed', 'cancelled']:
        flash('This ride cannot be cancelled.', 'error')
    else:
        ride.status = 'cancelled'
        db.session.commit()
        flash('Ride cancelled successfully.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/rate_ride/<int:ride_id>', methods=['POST'])
@login_required
def rate_ride(ride_id):
    ride = Ride.query.get_or_404(ride_id)
    if ride.status != 'completed' or (current_user.id != ride.rider_id and current_user.id != ride.driver_id):
        flash('You cannot rate this ride.', 'error')
        return redirect(url_for('dashboard'))

    try:
        rating_value = int(request.form.get('rating', 5))
        if ride.driver:
            ride.driver.rating = round((ride.driver.rating + rating_value) / 2, 1)
        db.session.commit()
        flash('Thank you for rating the ride.', 'success')
    except Exception:
        db.session.rollback()
        flash('Unable to submit rating. Please try again.', 'error')

    return redirect(url_for('ride_detail', ride_id=ride.id))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)

