from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Donation, Coupon, DeletedUser
import os
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here' # Change this in production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///frugra.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def log_user_activity(user, action):
    log_file = 'user_logs.txt'
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Check if file exists, if not create with header
    if not os.path.exists(log_file):
        with open(log_file, 'w') as f:
            f.write(f"{'Timestamp':<20} {'Action':<10} {'ID':<5} {'Username':<20} {'Email':<30} {'Type':<15}\n")
            f.write("-" * 100 + "\n")
    
    # Read existing logs
    with open(log_file, 'r') as f:
        lines = f.readlines()
    
    # Find if user already exists in logs
    user_found = False
    updated_lines = []
    
    for i, line in enumerate(lines):
        # Skip header and separator lines
        if i < 2:
            updated_lines.append(line)
            continue
        
        # Check if this line contains the current user's ID
        parts = line.split()
        if len(parts) >= 3:
            try:
                line_user_id = int(parts[2])
                if line_user_id == user.id:
                    # Update this user's entry with new timestamp and action
                    updated_line = f"{timestamp:<20} {action:<10} {user.id:<5} {user.username:<20} {user.email:<30} {user.user_type:<15}\n"
                    updated_lines.append(updated_line)
                    user_found = True
                else:
                    updated_lines.append(line)
            except (ValueError, IndexError):
                updated_lines.append(line)
        else:
            updated_lines.append(line)
    
    # If user not found, add new entry
    if not user_found:
        new_line = f"{timestamp:<20} {action:<10} {user.id:<5} {user.username:<20} {user.email:<30} {user.user_type:<15}\n"
        updated_lines.append(new_line)
    
    # Write back to file
    with open(log_file, 'w') as f:
        f.writelines(updated_lines)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            log_user_activity(user, 'LOGIN')
            return redirect(url_for('dashboard'))
        else:
            flash('Login failed. Check your email and password.', 'danger')
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type')
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email already exists.', 'warning')
            return redirect(url_for('signup'))
        
        new_user = User(username=username, email=email, password=generate_password_hash(password, method='sha256'), user_type=user_type)
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        log_user_activity(new_user, 'SIGNUP')
        return redirect(url_for('dashboard'))
    return render_template('signup.html')

@app.route('/dashboard')
@login_required
def dashboard():
    # Weekly challenge: compute donations made in the current week (Mon-Sun, UTC)
    now = datetime.utcnow()
    start_of_week = now - timedelta(days=now.weekday())
    start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

    weekly_donations = Donation.query.filter(
        Donation.donor_id == current_user.id,
        Donation.created_at >= start_of_week
    ).all()
    weekly_count = len(weekly_donations)

    # Monthly goals: compute donations made in the current month (UTC)
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    monthly_count = Donation.query.filter(
        Donation.donor_id == current_user.id,
        Donation.created_at >= start_of_month
    ).count()

    # Check if this week's bonus coupon is already claimed
    week_code = now.strftime('%Y%W')
    weekly_bonus_code = f"WEEKLY3BONUS-{current_user.id}-{week_code}"
    weekly_bonus_claimed = Coupon.query.filter_by(
        user_id=current_user.id,
        code=weekly_bonus_code
    ).first() is not None

    return render_template(
        'dashboard.html',
        user=current_user,
        weekly_count=weekly_count,
        weekly_bonus_claimed=weekly_bonus_claimed,
        monthly_count=monthly_count
    )

def generate_coupon_for_user(user, donation_count):
    """Generate varied coupons based on donation milestones"""
    import random
    
    # Define coupon pools based on donation tiers
    coupon_types = {
        # Tier 1: First donation (1)
        1: [
            {"code": f"WELCOME{random.randint(100,999)}", "description": "🎉 Welcome Bonus: 10% off at Zomato"},
            {"code": f"FIRST{random.randint(100,999)}", "description": "🌟 First Timer: 15% off at Swiggy"},
            {"code": f"STARTER{random.randint(100,999)}", "description": "🎁 Starter Pack: ₹50 off on BigBasket"},
        ],
        # Tier 2: Bronze (3)
        3: [
            {"code": f"BRONZE{random.randint(100,999)}", "description": "🥉 Bronze Reward: 20% off at Domino's Pizza"},
            {"code": f"HELPER{random.randint(100,999)}", "description": "🤝 Community Helper: ₹100 off at Amazon Fresh"},
            {"code": f"FOOD{random.randint(100,999)}", "description": "🍕 Food Lover: 25% off at McDonald's"},
        ],
        # Tier 3: Silver (5)
        5: [
            {"code": f"SILVER{random.randint(100,999)}", "description": "🥈 Silver Status: 30% off at Burger King"},
            {"code": f"GENEROUS{random.randint(100,999)}", "description": "💝 Generous Soul: ₹200 off at Blinkit"},
            {"code": f"SHOP{random.randint(100,999)}", "description": "🛍️ Shopping Spree: 20% off at Flipkart Grocery"},
            {"code": f"DMART{random.randint(100,999)}", "description": "🏪 DMart Special: ₹150 off on ₹500+"},
        ],
        # Tier 4: Gold (10)
        10: [
            {"code": f"GOLD{random.randint(100,999)}", "description": "🥇 Gold Member: 40% off at KFC"},
            {"code": f"CHAMPION{random.randint(100,999)}", "description": "🏆 Champion Deal: ₹300 off at Zepto"},
            {"code": f"VIP{random.randint(100,999)}", "description": "⭐ VIP Access: 35% off at Starbucks"},
            {"code": f"PREMIUM{random.randint(100,999)}", "description": "💎 Premium: Free delivery on Dunzo for 1 month"},
            {"code": f"ELITE{random.randint(100,999)}", "description": "🌟 Elite Reward: ₹500 off at Nature's Basket"},
        ],
        # Tier 5: Platinum (25)
        25: [
            {"code": f"PLATINUM{random.randint(100,999)}", "description": "💎 Platinum Elite: 50% off at Pizza Hut"},
            {"code": f"LEGEND{random.randint(100,999)}", "description": "👑 Legend Status: ₹1000 off at Spencer's"},
            {"code": f"MEGA{random.randint(100,999)}", "description": "🎯 Mega Saver: 45% off at Subway"},
            {"code": f"ULTRA{random.randint(100,999)}", "description": "⚡ Ultra Premium: Free Gold membership on Swiggy"},
            {"code": f"ROYAL{random.randint(100,999)}", "description": "👑 Royal Treatment: ₹750 off at Godrej Nature's Basket"},
            {"code": f"SUPER{random.randint(100,999)}", "description": "🚀 Super Saver: 40% off at Taco Bell"},
        ],
        # Tier 6: Diamond (50)
        50: [
            {"code": f"DIAMOND{random.randint(1000,9999)}", "description": "💎 Diamond Club: 60% off at any partner restaurant"},
            {"code": f"HERO{random.randint(1000,9999)}", "description": "🦸 Community Hero: ₹2000 shopping voucher"},
            {"code": f"MASTER{random.randint(1000,9999)}", "description": "🎖️ Master Donor: Lifetime 50% discount card"},
            {"code": f"ULTIMATE{random.randint(1000,9999)}", "description": "👑 Ultimate Reward: Free annual Zomato Gold membership"},
        ],
    }
    
    # Special milestone coupons
    special_milestones = {
        7: {"code": f"WEEK{random.randint(100,999)}", "description": "🎊 Week Warrior: ₹250 bonus voucher"},
        15: {"code": f"HALFWAY{random.randint(100,999)}", "description": "🎯 Halfway Hero: 30% off at Costa Coffee"},
        20: {"code": f"SCORE{random.randint(100,999)}", "description": "🏅 Score Milestone: ₹400 off at More Megastore"},
        30: {"code": f"TRIPLE{random.randint(100,999)}", "description": "🎉 Triple Ten: 45% off at Baskin Robbins"},
        40: {"code": f"FOUR{random.randint(100,999)}", "description": "🌟 Fantastic Forty: ₹600 off at Reliance Fresh"},
        75: {"code": f"LEGEND75{random.randint(1000,9999)}", "description": "👑 Legendary: ₹3000 mega voucher pack"},
        100: {"code": f"CENTURY{random.randint(1000,9999)}", "description": "🏆 Century Club: Lifetime VIP benefits + ₹5000 voucher"},
    }
    
    coupons_to_add = []
    
    # Check for special milestones first
    if donation_count in special_milestones:
        special = special_milestones[donation_count]
        coupons_to_add.append(Coupon(code=special["code"], description=special["description"], user_id=user.id))
    
    # Add tier-based coupons
    for tier, coupon_list in coupon_types.items():
        if donation_count == tier:
            # Give multiple coupons at certain milestones
            if tier >= 10:
                # Gold and above get 2 coupons
                selected_coupons = random.sample(coupon_list, min(2, len(coupon_list)))
            else:
                # Lower tiers get 1 coupon
                selected_coupons = [random.choice(coupon_list)]
            
            for coupon_data in selected_coupons:
                coupons_to_add.append(Coupon(code=coupon_data["code"], description=coupon_data["description"], user_id=user.id))
            break
    
    # Regular donation coupon (for non-milestone donations)
    if not coupons_to_add:
        regular_coupons = [
            {"code": f"SAVE{random.randint(10,99)}", "description": "🎁 Thank You: 10% off at partner stores"},
            {"code": f"FRESH{random.randint(10,99)}", "description": "🥗 Fresh Deal: ₹50 off on groceries"},
            {"code": f"DAILY{random.randint(10,99)}", "description": "☀️ Daily Reward: 15% off at local cafes"},
            {"code": f"BONUS{random.randint(10,99)}", "description": "🌟 Bonus Points: ₹75 off at supermarkets"},
        ]
        selected = random.choice(regular_coupons)
        coupons_to_add.append(Coupon(code=selected["code"], description=selected["description"], user_id=user.id))
    
    return coupons_to_add

@app.route('/donate', methods=['GET', 'POST'])
@login_required
def donate():
    if request.method == 'POST':
        food_item = request.form.get('food_item')
        quantity = request.form.get('quantity')
        expiry_date_str = request.form.get('expiry_date')
        expiry_date = datetime.strptime(expiry_date_str, '%Y-%m-%d')
        
        new_donation = Donation(food_item=food_item, quantity=quantity, expiry_date=expiry_date, donor_id=current_user.id)
        db.session.add(new_donation)
        db.session.flush()  # Get the donation count after adding
        
        # Get current donation count
        donation_count = len(current_user.donations)
        
        # Incentive Logic
        if current_user.user_type == 'restaurant':
            # Restaurants get carbon credits
            credits_earned = 10
            # Bonus credits at milestones
            if donation_count in [10, 25, 50, 100]:
                credits_earned += 50
                flash(f'🎉 Milestone Bonus! You earned {credits_earned} Carbon Credits!', 'success')
            else:
                flash(f'Thank you! You earned {credits_earned} Carbon Credits.', 'success')
            current_user.carbon_credits += credits_earned
        else:
            # Public users get coupons
            new_coupons = generate_coupon_for_user(current_user, donation_count)
            
            for coupon in new_coupons:
                db.session.add(coupon)
            
            # Flash message based on milestone
            if donation_count in [1, 3, 5, 10, 25, 50, 100]:
                flash(f'🎉 Milestone Unlocked! You earned {len(new_coupons)} special coupon(s)!', 'success')
            elif donation_count in [7, 15, 20, 30, 40, 75]:
                flash(f'🌟 Special Milestone! You earned a bonus coupon!', 'success')
            else:
                flash(f'Thank you! You earned a new coupon!', 'success')
            
        db.session.commit()
        return redirect(url_for('dashboard'))
    return render_template('donate.html')

@app.route('/explore')
def explore():
    # Get only active (available) donations with donor information
    query = Donation.query.join(User).filter(Donation.status == 'Available')

    # When logged in, hide your own donations on the explore feed
    if current_user.is_authenticated:
        query = query.filter(Donation.donor_id != current_user.id)

    donations = query.order_by(Donation.created_at.desc()).all()

    # Unique active donors for stats
    donor_ids = {d.donor_id for d in donations}
    donor_count = len(donor_ids)

    return render_template('explore.html', donations=donations, donor_count=donor_count)

@app.route('/rewards')
@login_required
def rewards():
    # Get user's coupons and rewards
    user_coupons = Coupon.query.filter_by(user_id=current_user.id).all()
    return render_template('rewards.html', user=current_user, coupons=user_coupons)


def build_recipe_plan(food_name, mode):
    """Return a simple structured plan: intro text, ingredients list, and steps list."""
    base_name = food_name.title()
    name_lower = food_name.lower()

    ingredients = []
    steps = []

    if 'biryani' in name_lower:
        if mode == 'gym':
            ingredients = [
                "Basmati rice (small portion)",
                "Lean protein (chicken breast / paneer / tofu)",
                "Onions",
                "Tomatoes",
                "Low-fat curd / yogurt",
                "Ginger-garlic paste",
                "Green chillies",
                "Whole spices (bay leaf, cardamom, cloves, cinnamon)",
                "Biryani masala / garam masala",
                "Minimal oil / ghee",
                "Fresh coriander and mint leaves",
                "Salt",
            ]
        else:
            ingredients = [
                "Basmati rice",
                "Chicken / mixed vegetables",
                "Onions",
                "Tomatoes",
                "Curd / yogurt",
                "Ginger-garlic paste",
                "Green chillies",
                "Whole spices (bay leaf, cardamom, cloves, cinnamon)",
                "Biryani masala / garam masala",
                "Oil / ghee",
                "Fresh coriander and mint leaves",
                "Salt",
            ]
        steps = [
            "Rinse and soak basmati rice for 20–30 minutes.",
            "Marinate the protein with curd, ginger-garlic paste, chilli, salt and biryani masala.",
            "Fry sliced onions in a heavy pan until golden.",
            "Add tomatoes and spices, cook until soft, then add the marinated protein and cook.",
            "Parboil the soaked rice with whole spices until 70–80% cooked and drain.",
            "Layer rice and masala in a pot (masala at bottom, rice on top).",
            "Top with coriander, mint and a little ghee or oil.",
            "Cover tightly and cook on low heat (dum) for 15–20 minutes, then rest before serving.",
        ]
    elif 'oats' in name_lower:
        ingredients = [
            "Rolled oats",
            "Milk or water",
            "Fresh fruits (banana, apple, berries)",
            "Nuts (almonds, walnuts)",
            "Seeds (chia, flax, pumpkin)",
            "Honey / jaggery (optional)",
            "Pinch of cinnamon or cardamom",
        ]
        steps = [
            "Add oats and milk/water to a saucepan.",
            "Cook on low heat, stirring, until the oats are soft and creamy.",
            "Sweeten lightly with honey or jaggery if you like.",
            "Top with chopped fruits, nuts and seeds.",
            "Finish with a pinch of cinnamon or cardamom and serve warm.",
        ]
    elif 'salad' in name_lower:
        ingredients = [
            "Base greens (lettuce, spinach, mixed leaves)",
            "Protein (chicken, paneer, tofu, chana)",
            "Colourful vegetables (tomato, cucumber, capsicum, carrots)",
            "Healthy fat (olive oil, nuts, seeds)",
            "Lemon juice or light dressing",
            "Salt and pepper",
        ]
        steps = [
            "Wash and chop all vegetables and greens.",
            "Cook or grill the protein (chicken/paneer/tofu) with minimal oil.",
            "Add everything to a large bowl.",
            "Drizzle with olive oil and lemon juice or a light dressing.",
            "Season with salt and pepper, toss gently and serve immediately.",
        ]
    else:
        ingredients = [
            f"Main ingredient for {base_name}",
            "Onions",
            "Tomatoes",
            "Basic spices (turmeric, chilli, coriander, garam masala)",
            "Oil or ghee",
            "Salt",
            "Fresh herbs for garnish",
        ]
        steps = [
            f"Prepare the main ingredient for {base_name} (wash, peel, cut as needed).",
            "Chop onions and tomatoes.",
            "Heat oil in a pan, sauté onions until golden.",
            "Add ginger-garlic (if using) and tomatoes, cook to a thick masala.",
            "Add spices and the main ingredient, cook until done.",
            "Garnish with herbs and adjust seasoning before serving.",
        ]

    if mode == 'gym':
        intro = (
            f"Gym-focused version of {base_name}: this plan keeps protein higher and oil lower, "
            "while still keeping the core taste of the dish."
        )
    else:
        intro = (
            f"Here is a simple, step-by-step plan to prepare {base_name}. "
            "You can adjust spices and oil to match your taste."
        )

    return intro, ingredients, steps


@app.route('/ai_helper', methods=['GET', 'POST'])
@login_required
def ai_helper():
    food_name = None
    # Default mode is regular; can be overridden by GET or POST
    mode = 'regular'
    ai_result = None
    ingredients = []
    steps = []
    youtube_query = None

    if request.method == 'POST':
        food_name = (request.form.get('food_name') or '').strip()
        mode = request.form.get('mode') or mode

        if food_name:
            return redirect(url_for('ai_helper', food=food_name, mode=mode))
        else:
            return redirect(url_for('ai_helper', mode=mode))
    else:
        # Support pre-filling via query params from other pages
        food_name = (request.args.get('food') or request.args.get('food_name') or '').strip()
        mode = request.args.get('mode') or mode

    if food_name:
        ai_result, ingredients, steps = build_recipe_plan(food_name, mode)
        if mode == 'gym':
            youtube_query = f"{food_name} healthy high protein gym recipe".replace(' ', '+')
        else:
            youtube_query = f"{food_name} recipe in English".replace(' ', '+')

    return render_template(
        'ai_helper.html',
        food_name=food_name,
        mode=mode,
        ai_result=ai_result,
        ingredients=ingredients,
        steps=steps,
        youtube_query=youtube_query
    )


@app.route('/gym_ai')
def gym_ai():
    # Predefined gym-friendly dishes
    gym_foods = [
        {
            'name': 'High protein chicken salad',
            'description': 'Grilled chicken, crunchy veggies and light dressing.',
        },
        {
            'name': 'Paneer and veggie power bowl',
            'description': 'Indian veg protein bowl with paneer, veggies and brown rice.',
        },
        {
            'name': 'Oats bowl with fruits and nuts',
            'description': 'Complex carbs with fibre, fruits and healthy fats.',
        },
        {
            'name': 'Tofu stir fry with brown rice',
            'description': 'Plant-protein rich stir fry for lunch or dinner.',
        },
        {
            'name': 'Egg white omelette with veggies',
            'description': 'Breakfast option with lean protein and colourful vegetables.',
        },
        {
            'name': 'Grilled fish with steamed vegetables',
            'description': 'Low-carb dinner with lean fish protein and micronutrient-rich veggies.',
        },
        {
            'name': 'Chickpea and cucumber salad',
            'description': 'High-fibre, high-protein veg salad with a light lemon dressing.',
        },
        {
            'name': 'Greek yogurt parfait with fruits',
            'description': 'Quick snack or breakfast with protein, fruits and a bit of crunch.',
        },
        {
            'name': 'Protein smoothie bowl',
            'description': 'Blended oats, milk and protein toppings for post-workout recovery.',
        },
    ]

    # If a specific food is requested, build its gym-focused plan on this page
    selected_food = (request.args.get('food') or '').strip()
    mode = 'gym'
    ai_result = None
    ingredients = []
    steps = []
    youtube_query = None

    if selected_food:
        ai_result, ingredients, steps = build_recipe_plan(selected_food, mode)
        youtube_query = f"{selected_food} recipe how to make healthy high protein".replace(' ', '+')

    return render_template(
        'gym_ai.html',
        gym_foods=gym_foods,
        selected_food=selected_food,
        mode=mode,
        ai_result=ai_result,
        ingredients=ingredients,
        steps=steps,
        youtube_query=youtube_query,
    )

# Admin credentials
ADMIN_EMAIL = 'girishreddy7004@gmail.com'
ADMIN_PASSWORD = 'girish'

@app.route('/admin')
def admin_login_page():
    # If already logged in as admin, redirect to dashboard
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_panel'))
    return render_template('admin_login.html')

@app.route('/admin/login', methods=['POST'])
def admin_login():
    email = request.form.get('email')
    password = request.form.get('password')
    
    if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
        session['admin_logged_in'] = True
        flash('Welcome Admin!', 'success')
        return redirect(url_for('admin_panel'))
    else:
        flash('Invalid admin credentials!', 'danger')
        return redirect(url_for('admin_login_page'))

@app.route('/admin/dashboard')
def admin_panel():
    # Check if admin is logged in
    if not session.get('admin_logged_in'):
        flash('Please login as admin first.', 'danger')
        return redirect(url_for('admin_login_page'))
    
    # Get all users and their donations
    users = User.query.all()
    donations = Donation.query.all()
    deleted_users = DeletedUser.query.all()
    
    return render_template('admin.html', users=users, donations=donations, deleted_users=deleted_users)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Admin logged out successfully.', 'success')
    return redirect(url_for('index'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'update_profile':
            current_user.username = request.form.get('username')
            current_user.email = request.form.get('email')
            db.session.commit()
            flash('Profile updated successfully!', 'success')
        
        elif action == 'change_password':
            old_password = request.form.get('old_password')
            new_password = request.form.get('new_password')
            
            if check_password_hash(current_user.password, old_password):
                current_user.password = generate_password_hash(new_password, method='sha256')
                db.session.commit()
                flash('Password changed successfully!', 'success')
            else:
                flash('Incorrect old password!', 'danger')
        
        elif action == 'delete_account':
            user_id = current_user.id
            # Save user info to DeletedUser before deleting
            deleted_user = DeletedUser(
                original_id=current_user.id,
                username=current_user.username,
                email=current_user.email,
                user_type=current_user.user_type,
                carbon_credits=current_user.carbon_credits,
                total_donations=len(current_user.donations)
            )
            db.session.add(deleted_user)
            # Delete user's donations and coupons first
            Donation.query.filter_by(donor_id=user_id).delete()
            Coupon.query.filter_by(user_id=user_id).delete()
            # Delete user
            db.session.delete(current_user)
            db.session.commit()
            logout_user()
            flash('Your account has been deleted successfully.', 'success')
            return redirect(url_for('index'))
        
        return redirect(url_for('profile'))
    
    return render_template('profile.html', user=current_user)

@app.route('/donation/<int:donation_id>')
@login_required
def donation_details(donation_id):
    donation = Donation.query.get_or_404(donation_id)
    # Check if user owns this donation
    if donation.donor_id != current_user.id:
        flash('You do not have permission to view this donation.', 'danger')
        return redirect(url_for('dashboard'))
    return render_template('donation_details.html', donation=donation)

@app.route('/donation/<int:donation_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_donation(donation_id):
    donation = Donation.query.get_or_404(donation_id)
    # Check if user owns this donation
    if donation.donor_id != current_user.id:
        flash('You do not have permission to edit this donation.', 'danger')
        return redirect(url_for('dashboard'))
    # Prevent editing if the donation has already been claimed
    if donation.status == 'Claimed':
        flash('This donation has already been claimed and can no longer be edited.', 'warning')
        return redirect(url_for('donation_details', donation_id=donation.id))

    if request.method == 'POST':
        donation.food_item = request.form.get('food_item')
        donation.quantity = request.form.get('quantity')
        expiry_date_str = request.form.get('expiry_date')
        donation.expiry_date = datetime.strptime(expiry_date_str, '%Y-%m-%d')
        donation.status = request.form.get('status')
        
        db.session.commit()
        flash('Donation updated successfully!', 'success')
        return redirect(url_for('donation_details', donation_id=donation.id))
    
    return render_template('edit_donation.html', donation=donation)

@app.route('/donation/<int:donation_id>/delete', methods=['POST'])
@login_required
def delete_donation(donation_id):
    donation = Donation.query.get_or_404(donation_id)
    # Check if user owns this donation
    if donation.donor_id != current_user.id:
        flash('You do not have permission to delete this donation.', 'danger')
        return redirect(url_for('dashboard'))
    
    db.session.delete(donation)
    db.session.commit()
    flash('Donation deleted successfully!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/request_food/<int:donation_id>', methods=['POST'])
def request_food(donation_id):
    # Allow any logged-in user to request an available donation
    if not current_user.is_authenticated:
        flash('Please log in to request food.', 'warning')
        return redirect(url_for('login'))

    donation = Donation.query.get_or_404(donation_id)

    # Prevent requesting own donation
    if donation.donor_id == current_user.id:
        flash('You cannot request your own donation.', 'info')
        return redirect(url_for('explore'))

    # Check availability
    if donation.status != 'Available':
        flash('This donation is no longer available.', 'warning')
        return redirect(url_for('explore'))

    # Do not mark as claimed yet; let the user complete delivery details first
    return redirect(url_for('request_confirmation', donation_id=donation.id))

@app.route('/confirm_delivery/<int:donation_id>', methods=['POST'])
@login_required
def confirm_delivery(donation_id):
    donation = Donation.query.get_or_404(donation_id)

    # Prevent confirming own donation
    if donation.donor_id == current_user.id:
        flash('You cannot confirm delivery for your own donation.', 'info')
        return redirect(url_for('explore'))

    # Ensure the donation is still available when confirming
    if donation.status != 'Available':
        flash('This donation is no longer available.', 'warning')
        return redirect(url_for('explore'))

    # Mark as claimed only after the user confirms delivery
    donation.status = 'Claimed'
    db.session.commit()

    return render_template('request_confirmation.html', donation=donation, order_confirmed=True)

@app.route('/request_confirmation/<int:donation_id>')
@login_required
def request_confirmation(donation_id):
    donation = Donation.query.get_or_404(donation_id)
    return render_template('request_confirmation.html', donation=donation)

@app.route('/donations/history')
@login_required
def donation_history():
    donations = Donation.query.filter_by(donor_id=current_user.id).order_by(Donation.created_at.desc()).all()
    return render_template('donation_history.html', donations=donations)

@app.route('/weekly_bonus')
@login_required
def weekly_bonus():
    # Weekly challenge: share 3 meals THIS WEEK to get a bonus reward
    now = datetime.utcnow()
    start_of_week = now - timedelta(days=now.weekday())
    start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

    weekly_count = Donation.query.filter(
        Donation.donor_id == current_user.id,
        Donation.created_at >= start_of_week
    ).count()

    if weekly_count < 3:
        flash('Complete this week\'s challenge by sharing 3 meals to unlock the bonus reward.', 'warning')
        return redirect(url_for('dashboard'))

    # Bonus can be claimed once per user per week
    week_code = now.strftime('%Y%W')
    bonus_code = f"WEEKLY3BONUS-{current_user.id}-{week_code}"

    existing = Coupon.query.filter_by(user_id=current_user.id, code=bonus_code).first()
    if existing:
        flash('You have already claimed this week\'s bonus reward.', 'info')
        return redirect(url_for('rewards'))

    bonus_coupon = Coupon(
        code=bonus_code,
        description='Weekly Challenge: Bonus reward for sharing 3 meals this week!',
        user_id=current_user.id
    )
    db.session.add(bonus_coupon)
    db.session.commit()
    flash('Weekly bonus reward unlocked! Check your rewards.', 'success')
    return redirect(url_for('rewards'))

@app.route('/best_practices')
@login_required
def best_practices():
    return render_template('best_practices.html')

@app.route('/partners/city-food-bank')
@login_required
def city_food_bank():
    return render_template('city_food_bank.html')

@app.route('/partners/community-helpers')
@login_required
def community_helpers():
    return render_template('community_helpers.html')

@app.route('/partners/hope-shelter')
@login_required
def hope_shelter():
    return render_template('hope_shelter.html')

@app.route('/partner_network')
@login_required
def partner_network():
    return render_template('partner_network.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
