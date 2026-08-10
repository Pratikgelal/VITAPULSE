"""app/controllers/profile_controller.py — Profile & unified Settings | Feature: Profile/Settings"""
from flask import session, request
from app.controllers.base_controller import BaseController
from app.models.user import UserModel
from app.auth import verify_password
from app.helpers import is_strong_password, sanitize
from app.constants import ACTIVITY_LEVELS


class ProfileController(BaseController):

    # ── My Profile (read-only summary view) ─────────────────────────
    @classmethod
    def show_profile(cls):
        uid = cls.uid()
        user = UserModel.find_by_id(uid)
        return cls.render('profile/profile.html', user=user)

    # ── Unified Settings (Profile / Notifications / Security tabs) ──
    @classmethod
    def show_settings(cls):
        uid = cls.uid()
        user = UserModel.find_by_id(uid)
        tab = request.args.get('tab', 'profile')
        if tab not in ('profile', 'notifications', 'security'):
            tab = 'profile'
        return cls.render('settings.html', user=user, active_tab=tab,
                           activity_levels=ACTIVITY_LEVELS)

    @classmethod
    def update_profile(cls):
        """Save both the basic info AND the health profile fields together.
        Fixes the previous bug where gender/goal silently reset to defaults
        because the old standalone edit-profile form never sent them."""
        uid = cls.uid()
        name = sanitize(request.form.get('full_name', '')).strip()
        phone = sanitize(request.form.get('phone', '')).strip()
        bio = sanitize(request.form.get('bio', '')).strip()

        if not name:
            cls.flash_err('Name is required.')
            return cls.redirect_to('profile.settings', tab='profile')

        UserModel.update_profile(uid, name, phone, bio)

        age = cls.form_int('age')
        weight = cls.form_float('weight_kg')
        height = cls.form_float('height_cm')
        activity = cls.form_float('activity_level', 1.55)
        gender = request.form.get('gender') or 'male'
        goal = request.form.get('goal') or 'maintain'

        if age and weight and height:
            UserModel.update_health(uid, age, gender, weight, height, goal, activity)

        session['full_name'] = name
        cls.flash_ok('Profile updated successfully!')
        return cls.redirect_to('profile.settings', tab='profile')

    @classmethod
    def update_notifications(cls):
        uid = cls.uid()
        enabled = request.form.get('notify_enabled') == 'on'
        UserModel.update_notifications(uid, enabled)
        cls.flash_ok('Notification preferences saved.')
        return cls.redirect_to('profile.settings', tab='notifications')

    @classmethod
    def change_password(cls):
        uid = cls.uid()
        current = request.form.get('current_password')
        new_pwd = request.form.get('new_password')
        confirm = request.form.get('confirm_password')

        user = UserModel.find_by_id(uid)

        if user.get('password_hash'):
            if not current or not verify_password(current, user['password_hash']):
                cls.flash_err('Current password is incorrect.')
                return cls.redirect_to('profile.settings', tab='security')
        # Google-only accounts have no password_hash yet — allow setting one directly.

        if not is_strong_password(new_pwd):
            cls.flash_err('New password needs 8+ characters with uppercase, lowercase and a number.')
            return cls.redirect_to('profile.settings', tab='security')

        if new_pwd != confirm:
            cls.flash_err('New passwords do not match.')
            return cls.redirect_to('profile.settings', tab='security')

        UserModel.update_password(uid, new_pwd)
        cls.flash_ok('Password changed successfully!')
        return cls.redirect_to('profile.settings', tab='security')

    # ── Legacy routes kept alive so old links/bookmarks still work ──
    @classmethod
    def edit_profile_redirect(cls):
        """The old standalone /profile/edit page is retired (it had its own
        off-brand styling with no nav and was missing gender/goal fields).
        Anything that still links here lands on the new Settings → Profile tab."""
        if request.method == 'POST':
            return cls.update_profile()
        return cls.redirect_to('profile.settings', tab='profile')
