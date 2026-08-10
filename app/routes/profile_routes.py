"""app/routes/profile_routes.py — Profile & Settings URL mapping | Feature: Profile/Settings"""
from flask import Blueprint
from app.controllers.profile_controller import ProfileController
from app.auth import login_required

profile_bp = Blueprint('profile', __name__)

# ---- My Profile (read-only summary) ----
@profile_bp.route('/profile')
@login_required
def profile():
    return ProfileController.show_profile()

# ---- Unified Settings: Profile / Notifications / Security tabs ----
@profile_bp.route('/settings', methods=['GET'])
@login_required
def settings():
    return ProfileController.show_settings()

@profile_bp.route('/settings/profile', methods=['POST'])
@login_required
def settings_profile():
    return ProfileController.update_profile()

@profile_bp.route('/settings/notifications', methods=['POST'])
@login_required
def settings_notifications():
    return ProfileController.update_notifications()

@profile_bp.route('/settings/password', methods=['POST'])
@login_required
def settings_password():
    return ProfileController.change_password()

# ---- Legacy routes kept alive so old bookmarks/links never 404/500 ----
@profile_bp.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    return ProfileController.edit_profile_redirect()

@profile_bp.route('/profile/change-password', methods=['POST'])
@login_required
def change_password():
    return ProfileController.change_password()

@profile_bp.route('/profile/change-password-form', methods=['GET'])
@login_required
def change_password_form():
    from flask import redirect, url_for
    return redirect(url_for('profile.settings', tab='security'))
