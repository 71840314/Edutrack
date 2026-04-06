"""routes/aide.py - Guide d'utilisation (SC-9)."""

from flask import Blueprint, render_template

aide_bp = Blueprint('aide', __name__, url_prefix='/aide')


@aide_bp.before_request
def require_login():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))


@aide_bp.route('/')
def index():
    return render_template('aide/index.html')
