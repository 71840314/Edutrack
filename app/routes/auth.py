"""routes/auth.py — Authentification et décorateur login_required."""

from functools import wraps

from flask import (
    Blueprint, flash, redirect, render_template,
    request, session, url_for,
)
from werkzeug.security import check_password_hash

from app.db import get_db

# ── Blueprint ────────────────────────────────────────────────────────────────
auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


# ── Décorateur ───────────────────────────────────────────────────────────────

def login_required(f):
    """Décorateur : redirige vers /auth/login si l'utilisateur n'est pas connecté.

    Args:
        f: Fonction de vue à protéger.

    Returns:
        Fonction décorée qui vérifie la session avant d'appeler f.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash("Connexion requise.", "warning")
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


# ── Routes ───────────────────────────────────────────────────────────────────

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Affiche le formulaire de connexion (GET) et traite la soumission (POST).

    POST :
        - Récupère username et password du formulaire.
        - Vérifie les identifiants en base (requête préparée).
        - En cas de succès : stocke user_id et username en session, redirige vers /dashboard.
        - En cas d'échec : affiche un message flash d'erreur.

    Returns:
        Response: Redirection ou rendu du template auth/login.html.
    """
    # Si déjà connecté, redirige directement vers le dashboard
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        db  = get_db()
        row = db.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        db.close()

        if row and check_password_hash(row['password_hash'], password):
            # Authentification réussie
            session.permanent = False
            session['user_id']  = row['id']
            session['username'] = row['username']
            return redirect(url_for('dashboard.index'))

        # Authentification échouée
        flash("Identifiants incorrects.", "danger")

    return render_template('auth/login.html')


@auth_bp.route('/logout')
def logout():
    """Déconnecte l'utilisateur et redirige vers la page de login.

    Returns:
        Response: Redirection vers /auth/login.
    """
    session.clear()
    flash("Vous avez été déconnecté.", "info")
    return redirect(url_for('auth.login'))
