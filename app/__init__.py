"""app/__init__.py — Application factory with global OAuth"""
from datetime import timedelta
from authlib.integrations.flask_client import OAuth
from config import get_config
from flask import Flask, render_template, redirect, url_for, session, jsonify, request
from dotenv import load_dotenv
load_dotenv()

oauth = OAuth()

# ─── GLOBAL SEARCH INDEX ──────────────────────────────────────
SEARCH_INDEX = [
    # ─── LANDING PAGE SECTIONS (anchor links) ────────────────
    {'name': 'Home', 'category': 'Landing', 'icon': 'home', 'url': '#hero-section'},
    {'name': 'Fitness', 'category': 'Landing',
        'icon': 'dumbbell', 'url': '#fitness-section'},
    {'name': 'Health', 'category': 'Landing',
        'icon': 'heart', 'url': '#health-section'},
    {'name': 'Wellness', 'category': 'Landing',
        'icon': 'sparkles', 'url': '#wellness'},
    {'name': 'About', 'category': 'Landing',
        'icon': 'users', 'url': '#team-section'},
    {'name': 'About Us', 'category': 'Landing',
        'icon': 'users', 'url': '#team-section'},
    {'name': 'Team', 'category': 'Landing',
        'icon': 'users', 'url': '#team-section'},
    {'name': 'Contact', 'category': 'Landing',
        'icon': 'mail', 'url': '#contact-section'},
    {'name': 'Get Started', 'category': 'Landing',
        'icon': 'rocket', 'url': '#cta-section'},

    # ─── FITNESS FEATURES ────────────────────────────────────
    {'name': 'Workout Plan', 'category': 'Fitness',
        'icon': 'dumbbell', 'url': '/wellness/workout-plan'},
    {'name': 'Workout Tracker', 'category': 'Fitness',
        'icon': 'heart-pulse', 'url': '/health/workout'},
    {'name': 'BMI Calculator', 'category': 'Fitness',
        'icon': 'scale', 'url': '/nutrition/bmi'},

    # ─── HEALTH FEATURES ─────────────────────────────────────
    {'name': 'Sleep Tracker', 'category': 'Health',
        'icon': 'moon', 'url': '/health/sleep'},
    {'name': 'Mood Tracker', 'category': 'Health',
        'icon': 'smile', 'url': '/health/mood'},
    {'name': 'Weight Tracker', 'category': 'Health',
        'icon': 'trending-up', 'url': '/health/weight'},
    {'name': 'Health Risk Predictor', 'category': 'Health',
        'icon': 'activity', 'url': '/wellness/health-risk'},

    # ─── NUTRITION FEATURES ──────────────────────────────────
    {'name': 'Meal Tracker', 'category': 'Nutrition',
        'icon': 'utensils', 'url': '/nutrition/meals'},
    {'name': 'Food Database', 'category': 'Nutrition',
        'icon': 'search', 'url': '/nutrition/foods'},
    {'name': 'Macro Targets', 'category': 'Nutrition',
        'icon': 'target', 'url': '/nutrition/macro-targets'},
    {'name': 'Calorie Calculator', 'category': 'Nutrition',
        'icon': 'flame', 'url': '/nutrition/calories'},

    # ─── WELLNESS FEATURES ───────────────────────────────────
    {'name': 'Medicine Checker', 'category': 'Wellness',
        'icon': 'pill', 'url': '/wellness/medicine'},
    {'name': 'Expense Tracker', 'category': 'Wellness',
        'icon': 'wallet', 'url': '/wellness/expenses'},
    {'name': 'Healthcare Finder', 'category': 'Wellness',
        'icon': 'map-pin', 'url': '/wellness/healthcare-finder'},
    {'name': 'Specialist Navigator', 'category': 'Wellness',
        'icon': 'stethoscope', 'url': '/wellness/specialist-navigator'},
    {'name': 'First Aid Guide', 'category': 'Wellness',
        'icon': 'cross', 'url': '/wellness/first-aid'},
    {'name': 'Contact Support', 'category': 'Wellness',
        'icon': 'mail', 'url': '/wellness/support'},

    # ─── GENERAL ─────────────────────────────────────────────
    {'name': 'Dashboard', 'category': 'General',
        'icon': 'layout-dashboard', 'url': '/dashboard/'},
    {'name': 'Health Reports', 'category': 'General',
        'icon': 'bar-chart-2', 'url': '/nutrition/reports'},
    {'name': 'Profile', 'category': 'General', 'icon': 'user', 'url': '/profile'},
    {'name': 'AI Chatbot', 'category': 'General',
        'icon': 'message-circle', 'url': '#chatbot'},
]


def create_app(env: str = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(env))

    # Session lasts 7 days (browser close doesn't log out)
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

    oauth.init_app(app)

    oauth.register(
        name='google',
        client_id=app.config['GOOGLE_CLIENT_ID'],
        client_secret=app.config['GOOGLE_CLIENT_SECRET'],
        server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
        client_kwargs={'scope': 'openid email profile'},
        redirect_uri=app.config['GOOGLE_REDIRECT_URI']
    )

    _register_blueprints(app)
    _register_error_handlers(app)
    _register_context(app)
    _register_teardown(app)

    # ─── GLOBAL SEARCH API ──────────────────────────────────────
    @app.route('/api/search')
    def search_api():
        query = request.args.get('q', '').strip().lower()
        if len(query) < 2:
            return jsonify([])

        results = []
        matched_urls = set()

        # Split query into words for better matching
        words = query.split()

        # 1. Search the static index (pages, features, tools)
        for item in SEARCH_INDEX:
            name_lower = item['name'].lower()
            category_lower = item['category'].lower()
            # Match if any word is in name OR category (flexible search)
            if any(word in name_lower or word in category_lower for word in words):
                results.append({
                    'type': 'page',
                    'name': item['name'],
                    'category': item['category'],
                    'icon': item['icon'],
                    'url': item['url'],
                })
                matched_urls.add(item['url'])

        # 2. Search Food Database
        from app.models.food import FoodModel
        food_results = FoodModel.search(query, limit=10)
        for f in food_results:
            results.append({
                'type': 'food',
                'name': f['name'],
                'category': f.get('category', 'Food'),
                'icon': 'coffee',
                'url': f"/nutrition/foods?q={query}",
                'calories': f.get('calories', 0),
            })

        # 3. Custom foods (if logged in)
        if session.get('user_id'):
            custom = FoodModel.get_custom_by_user(session['user_id'])
            for cf in custom:
                if query in cf['name'].lower():
                    results.append({
                        'type': 'food',
                        'name': cf['name'],
                        'category': 'Custom Food',
                        'icon': 'coffee',
                        'url': f"/nutrition/foods?q={query}",
                        'calories': cf.get('calories', 0),
                    })

        # Remove exact duplicates by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            url = r.get('url', '')
            if url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(r)

        return jsonify(unique_results[:20])

    return app


def _register_blueprints(app):
    from app.routes.auth_routes import auth_bp
    from app.routes.dashboard_routes import dashboard_bp
    from app.routes.profile_routes import profile_bp
    from app.routes.nutrition_routes import nutrition_bp
    from app.routes.health_routes import health_bp
    from app.routes.wellness_routes import wellness_bp
    from app.routes.admin_routes import admin_bp
    from app.routes.chat_routes import chat_bp

    app.register_blueprint(auth_bp,       url_prefix='/auth')
    app.register_blueprint(dashboard_bp,  url_prefix='/dashboard')
    app.register_blueprint(profile_bp,    url_prefix='')
    app.register_blueprint(nutrition_bp,  url_prefix='/nutrition')
    app.register_blueprint(health_bp,     url_prefix='/health')
    app.register_blueprint(wellness_bp,   url_prefix='/wellness')
    app.register_blueprint(admin_bp,      url_prefix='/admin')
    app.register_blueprint(chat_bp)

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/privacy-policy')
    def privacy_policy():
        return render_template('privacypolicy.html')


def _register_error_handlers(app):
    @app.errorhandler(403)
    def forbidden(e): return render_template('errors/403.html'), 403
    @app.errorhandler(404)
    def not_found(e): return render_template('errors/404.html'), 404
    @app.errorhandler(500)
    def server_error(e): return render_template('errors/500.html'), 500


def _register_context(app):
    @app.context_processor
    def globals():
        return {
            'app_name': app.config.get('APP_NAME', 'VitaPulse'),
            'current_user': {
                'id':        session.get('user_id'),
                'full_name': session.get('full_name', ''),
                'email':     session.get('email', ''),
                'role':      str(session.get('role') or 'user').lower().strip(),
                'avatar':    session.get('avatar', ''),
                'logged_in': 'user_id' in session,
            }
        }


def _register_teardown(app):
    from app.models.database import close_db
    app.teardown_appcontext(close_db)
