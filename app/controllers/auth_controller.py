"""app/controllers/auth_controller.py — Fixed Google OAuth with global oauth"""
from flask import request, session, current_app, redirect, url_for, jsonify
from app.controllers.base_controller import BaseController
from app.models.user import UserModel
from app.models.password_reset import PasswordResetModel, generate_otp
from app.mailer import send_otp_email, send_password_changed_email, send_admin_new_message_email
try:
    from app.models.notification import NotificationModel as _NM
except Exception:
    _NM = None
from app.auth import login_user, logout_user
from app.helpers import is_valid_email, is_strong_password, sanitize
from app import oauth
import secrets
import logging
import threading

logger = logging.getLogger(__name__)


class AuthController(BaseController):

    # ── Login ────────────────────────────────────────────────
    @classmethod
    def show_login(cls):
        return cls.render('login.html')

    @classmethod
    def process_login(cls):
        email = sanitize(cls.form('email')).lower().strip()
        pwd = cls.form('password')
        if not email or not pwd:
            cls.flash_err('Please enter both your email and password.')
            return cls.render('login.html', email=email)
        if not is_valid_email(email):
            cls.flash_err('Please enter a valid email address.')
            return cls.render('login.html', email=email)
        user = UserModel.authenticate(email, pwd)
        if not user:
            cls.flash_err('Incorrect email or password. Please try again.')
            return cls.render('login.html', email=email)
        if user.get('is_active') is not None and user.get('is_active') == 0:
            cls.flash_err('Your account has been deactivated. Please contact support.')
            return cls.render('login.html', email=email)
        login_user(user)
        # ─── UPDATE LAST SEEN ──────────────────────────────────
        UserModel.update_last_seen(user['id'])
        # ────────────────────────────────────────────────────────
        session.permanent = True
        cls.flash_ok(f'Welcome back, {user["full_name"].split()[0]}!')
        nxt = request.args.get('next', '')
        if nxt and nxt.startswith('/'):
            return redirect(nxt)
        return cls.redirect_to('dashboard.index')

    # ── Register ─────────────────────────────────────────────
    @classmethod
    def show_register(cls):
        return cls.render('register.html', errors={}, form_data={})

    @classmethod
    def process_register(cls):
        name = sanitize(cls.form('full_name')).strip()
        email = sanitize(cls.form('email')).lower().strip()
        pwd = cls.form('password')
        cpwd = cls.form('confirm_password')
        terms = cls.form('terms')

        errors = {}
        form_data = {'full_name': name, 'email': email, 'terms': terms}

        if not name:
            errors['full_name'] = 'Full name is required.'
        if not email:
            errors['email'] = 'Email address is required.'
        elif not is_valid_email(email):
            errors['email'] = 'Please enter a valid email address (e.g., name@example.com).'
        if not pwd:
            errors['password'] = 'Password is required.'
        elif not is_strong_password(pwd):
            errors['password'] = 'Password needs 8+ chars with uppercase, lowercase and a number.'
        if not cpwd:
            errors['confirm_password'] = 'Please confirm your password.'
        elif pwd != cpwd:
            errors['confirm_password'] = 'Passwords do not match.'
        if not terms:
            errors['terms'] = 'You must agree to the Terms of Service and Privacy Policy.'

        if not errors.get('email') and UserModel.email_exists(email):
            errors['email'] = 'This email is already registered. Please sign in.'

        if errors:
            return cls.render('register.html', errors=errors, form_data=form_data)

        uid = UserModel.create(name, email, pwd)
        if not uid:
            cls.flash_err('Registration failed. Please try again.')
            return cls.render('register.html', errors={}, form_data=form_data)

        cls.flash_ok('Account created successfully! Please log in with your credentials.')
        return cls.redirect_to('auth.login')

    # ── Google OAuth ─────────────────────────────────────────
    @classmethod
    def google_login(cls):
        try:
            state = secrets.token_urlsafe(32)
            session['oauth_state'] = state
            redirect_uri = url_for('auth.google_callback', _external=True)
            return oauth.google.authorize_redirect(redirect_uri, state=state)
        except Exception as e:
            current_app.logger.error(f'Google login init error: {str(e)}', exc_info=True)
            cls.flash_err('Unable to start Google sign‑in. Please try again later.')
            return redirect(url_for('auth.login'))

    @classmethod
    def google_callback(cls):
        stored_state = session.pop('oauth_state', None)
        request_state = request.args.get('state')
        if not stored_state or stored_state != request_state:
            current_app.logger.error(f'State mismatch: stored={stored_state}, received={request_state}')
            cls.flash_err('Security validation failed. Please try again.')
            return redirect(url_for('auth.login'))

        try:
            token = oauth.google.authorize_access_token()
            resp = oauth.google.get('https://www.googleapis.com/oauth2/v3/userinfo')
            if resp.status_code != 200:
                current_app.logger.error(f'Google userinfo failed: {resp.status_code} - {resp.text}')
                cls.flash_err('Could not retrieve your profile from Google. Please try again.')
                return redirect(url_for('auth.login'))

            user_info = resp.json()
            email = user_info.get('email', '').lower()
            full_name = user_info.get('name', '')
            avatar = user_info.get('picture', '')

            if not email:
                cls.flash_err('Google login failed: no email provided.')
                return redirect(url_for('auth.login'))

            user = UserModel.find_by_email(email)

            if user:
                login_user(user)
                # ─── UPDATE LAST SEEN ──────────────────────────────────
                UserModel.update_last_seen(user['id'])
                # ────────────────────────────────────────────────────────
                session.permanent = True
                cls.flash_ok(f'Welcome back, {user["full_name"].split()[0]}!')
                return redirect(url_for('dashboard.index'))
            else:
                temp_password = secrets.token_urlsafe(16)
                uid = UserModel.create(full_name, email, temp_password)
                if uid:
                    user = UserModel.find_by_id(uid)
                    login_user(user)
                    # ─── UPDATE LAST SEEN ──────────────────────────────────
                    UserModel.update_last_seen(user['id'])
                    # ────────────────────────────────────────────────────────
                    session.permanent = True
                    cls.flash_ok('Account created with Google! Welcome to VitaPulse 🎉')
                    return redirect(url_for('dashboard.index'))
                else:
                    cls.flash_err('Could not create account. Please try again.')
                    return redirect(url_for('auth.register'))

        except Exception as e:
            current_app.logger.error(f'Google OAuth callback error: {str(e)}', exc_info=True)
            cls.flash_err('Google authentication failed. Please try again.')
            return redirect(url_for('auth.login'))

    # ── Logout ───────────────────────────────────────────────
    @classmethod
    def logout(cls):
        logout_user()
        cls.flash_ok('You have been logged out.')
        return cls.redirect_to('index')

    # ── Forgot Password (OTP flow) ──────────────────────────
    @classmethod
    def show_forgot(cls):
        return cls.render('forgot_password.html')

    @classmethod
    def process_forgot(cls):
        email = sanitize(cls.form('email')).lower().strip()
        if not email or not is_valid_email(email):
            cls.flash_err('Please enter a valid email address.')
            return cls.render('forgot_password.html', email=email)

        user = UserModel.find_by_email(email)
        session['pwreset_email'] = email
        session['pwreset_user_id'] = user['id'] if user else None
        session.pop('pwreset_verified', None)

        if user:
            otp = generate_otp(current_app.config.get('OTP_LENGTH', 6))
            PasswordResetModel.create(user['id'], otp, current_app.config.get('OTP_EXPIRY_SECONDS', 120))
            sent = send_otp_email(user['email'], user['full_name'], otp,
                                   expiry_minutes=current_app.config.get('OTP_EXPIRY_SECONDS', 120) // 60)
            if current_app.config.get('DEBUG'):
                current_app.logger.info('[DEV ONLY] OTP for %s is %s', email, otp)
            if not sent:
                current_app.logger.error('OTP email failed to send for %s — check MAIL_* settings in .env', email)

        cls.flash_ok(f"If an account exists for {email}, we've sent a 6-digit code.")
        return cls.redirect_to('auth.forgot_verify')

    @classmethod
    def show_verify_otp(cls):
        email = session.get('pwreset_email')
        if not email:
            cls.flash_err('Please enter your email to start the password reset.')
            return cls.redirect_to('auth.forgot_password')
        uid = session.get('pwreset_user_id')
        seconds_left = PasswordResetModel.seconds_remaining(uid) if uid else 0
        return cls.render('otp_verify.html', email=email, seconds_left=seconds_left,
                           otp_length=current_app.config.get('OTP_LENGTH', 6))

    @classmethod
    def process_verify_otp(cls):
        email = session.get('pwreset_email')
        uid = session.get('pwreset_user_id')
        if not email:
            cls.flash_err('Your session expired. Please start again.')
            return cls.redirect_to('auth.forgot_password')

        otp_code = sanitize(cls.form('otp')).strip()
        if not otp_code:
            cls.flash_err('Please enter the 6-digit code.')
            return cls.redirect_to('auth.forgot_verify')

        if not uid:
            cls.flash_err('Incorrect or expired code. Please try again or resend.')
            return cls.redirect_to('auth.forgot_verify')

        result = PasswordResetModel.verify(uid, otp_code, current_app.config.get('OTP_MAX_ATTEMPTS', 5))
        if result == 'ok':
            session['pwreset_verified'] = True
            cls.flash_ok('Code verified! Set your new password below.')
            return cls.redirect_to('auth.reset_password')
        elif result == 'expired':
            cls.flash_err('That code has expired. Tap "Resend code" to get a new one.')
        elif result == 'too_many_attempts':
            cls.flash_err('Too many incorrect attempts. Please request a new code.')
        elif result == 'none':
            cls.flash_err('No active code found. Please request a new one.')
        else:
            cls.flash_err('Incorrect code. Please check and try again.')
        return cls.redirect_to('auth.forgot_verify')

    @classmethod
    def resend_otp(cls):
        email = session.get('pwreset_email')
        uid = session.get('pwreset_user_id')
        if not email:
            cls.flash_err('Please enter your email to start the password reset.')
            return cls.redirect_to('auth.forgot_password')
        if uid:
            user = UserModel.find_by_id(uid)
            if user:
                otp = generate_otp(current_app.config.get('OTP_LENGTH', 6))
                PasswordResetModel.create(uid, otp, current_app.config.get('OTP_EXPIRY_SECONDS', 120))
                send_otp_email(user['email'], user['full_name'], otp,
                                expiry_minutes=current_app.config.get('OTP_EXPIRY_SECONDS', 120) // 60)
                if current_app.config.get('DEBUG'):
                    current_app.logger.info('[DEV ONLY] OTP resent for %s is %s', email, otp)
        cls.flash_ok('A new code has been sent.')
        return cls.redirect_to('auth.forgot_verify')

    @classmethod
    def show_reset(cls):
        if not session.get('pwreset_verified') or not session.get('pwreset_email'):
            cls.flash_err('Please verify your email code first.')
            return cls.redirect_to('auth.forgot_password')
        return cls.render('reset_password.html')

    @classmethod
    def process_reset(cls):
        if not session.get('pwreset_verified') or not session.get('pwreset_email'):
            cls.flash_err('Your session expired. Please start again.')
            return cls.redirect_to('auth.forgot_password')

        uid = session.get('pwreset_user_id')
        new_pwd = cls.form('new_password')
        confirm = cls.form('confirm_password')

        if not is_strong_password(new_pwd):
            cls.flash_err('Password needs 8+ characters with uppercase, lowercase and a number.')
            return cls.render('reset_password.html')
        if new_pwd != confirm:
            cls.flash_err('Passwords do not match.')
            return cls.render('reset_password.html')

        user = UserModel.find_by_id(uid) if uid else None
        if not user:
            cls.flash_err('Something went wrong. Please start again.')
            return cls.redirect_to('auth.forgot_password')

        UserModel.update_password(uid, new_pwd)
        PasswordResetModel.consume(uid)
        send_password_changed_email(user['email'], user['full_name'])

        session.pop('pwreset_user_id', None)
        session.pop('pwreset_email', None)
        session.pop('pwreset_verified', None)

        cls.flash_ok('Password reset successfully! Please sign in with your new password.')
        return cls.redirect_to('auth.login')

    # ── Contact Form (Thread‑safe, Fast) ────────────────────
    @classmethod
    def contact_form(cls):
        """Public contact form – saves to DB, sends email in background thread."""
        from flask import request, redirect, url_for, flash, jsonify
        from app.models.support import SupportModel

        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        message = request.form.get('message', '').strip()

        errors = []
        if not full_name:
            errors.append('Full name is required.')
        if not email:
            errors.append('Email address is required.')
        elif not is_valid_email(email):
            errors.append('Please enter a valid email address.')
        if not message:
            errors.append('Message is required.')

        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        if errors:
            if is_ajax:
                return jsonify({'success': False, 'errors': errors}), 400
            else:
                for err in errors:
                    flash(err, 'danger')
                return redirect(url_for('index') + '#contact-section')

        # Save to database (fast)
        subject = f"[Website] Message from {full_name} <{email}>"
        SupportModel.create_guest(full_name, email, subject, message)

        # ─── THREADING WITH PROPER APP CONTEXT ────────────────
        admin_email = current_app.config.get('ADMIN_EMAIL')
        app = current_app._get_current_object()  # get the Flask app instance

        def send_email_async():
            with app.app_context():  # push app context so current_app is available
                if admin_email:
                    send_admin_new_message_email(admin_email, full_name, email, subject, message)

        threading.Thread(target=send_email_async, daemon=True).start()
        # ────────────────────────────────────────────────────────

        if is_ajax:
            return jsonify({'success': True, 'message': 'Message sent successfully! We\'ll get back to you within 24 hours.'})

        flash('Thank you! Your message has been sent. We will get back to you soon.', 'success')
        return redirect(url_for('index') + '#contact-section')