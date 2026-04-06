"""routes/auth.py — Authentification et décorateur login_required."""

import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Blueprint, flash, redirect, render_template,
    request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_db

# ── Blueprint ────────────────────────────────────────────────────────────────
auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


# ── Décorateur ───────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash("Connexion requise.", "warning")
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash("Connexion requise.", "warning")
            return redirect(url_for('auth.login'))
        if session.get('role') != 'admin':
            flash("Accès réservé à l'administrateur.", "danger")
            return redirect(url_for('dashboard.index'))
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
            "SELECT id, username, password_hash, role, nom_affiche, actif FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        matieres_ids  = []
        matieres_noms = []
        if row:
            for m in db.execute(
                "SELECT m.id, m.nom FROM matieres m "
                "JOIN user_matiere um ON um.id_matiere=m.id "
                "WHERE um.id_user=? ORDER BY m.nom",
                (row['id'],)
            ).fetchall():
                matieres_ids.append(m['id'])
                matieres_noms.append(m['nom'])
        db.close()

        if row and not row['actif']:
            flash("Ce compte est désactivé. Contactez l'administrateur.", "danger")
        elif row and check_password_hash(row['password_hash'], password):
            session.permanent    = False
            session['user_id']   = row['id']
            session['username']  = row['username']
            session['role']      = row['role'] or 'prof'
            session['nom_affiche']    = row['nom_affiche'] or row['username']
            session['matieres_ids']   = matieres_ids
            session['matieres_noms']  = matieres_noms
            return redirect(url_for('dashboard.index'))
        else:
            flash("Identifiants incorrects.", "danger")

    return render_template('auth/login.html')


@auth_bp.route('/profil/reset', methods=['POST'])
def demander_reset():
    """Prof soumet une demande de réinitialisation de mot de passe."""
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    db = get_db()
    # annule les demandes précédentes en attente
    db.execute(
        "UPDATE reset_tokens SET statut='annule' WHERE id_user=? AND statut='pending'",
        (session['user_id'],)
    )
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO reset_tokens (id_user, token, statut) VALUES (?, ?, 'pending')",
        (session['user_id'], token)
    )
    db.commit()
    db.close()
    flash("Demande envoyée à l'administrateur. Revenez ici une fois qu'il l'a approuvée.", "info")
    return redirect(url_for('auth.profil'))


@auth_bp.route('/profil')
def profil():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    db = get_db()
    # vérifie si une demande est approuvée
    token_row = db.execute(
        "SELECT token FROM reset_tokens WHERE id_user=? AND statut='approved' ORDER BY created_at DESC LIMIT 1",
        (session['user_id'],)
    ).fetchone()
    db.close()
    return render_template('auth/profil.html', reset_token=token_row['token'] if token_row else None)


@auth_bp.route('/nouveau-mdp/<token>', methods=['GET', 'POST'])
def nouveau_mdp(token):
    db = get_db()
    row = db.execute(
        "SELECT rt.id, rt.id_user, rt.created_at FROM reset_tokens rt "
        "WHERE rt.token=? AND rt.statut='approved'", (token,)
    ).fetchone()

    if not row:
        db.close()
        flash("Lien invalide ou déjà utilisé.", "danger")
        return redirect(url_for('auth.login'))

    # lien valide 30 min
    created = datetime.fromisoformat(row['created_at'])
    if datetime.now() - created > timedelta(minutes=30):
        db.execute("UPDATE reset_tokens SET statut='expire' WHERE id=?", (row['id'],))
        db.commit()
        db.close()
        flash("Lien expiré (30 min). Faites une nouvelle demande.", "warning")
        return redirect(url_for('auth.profil'))

    if request.method == 'POST':
        mdp  = request.form.get('password', '')
        mdp2 = request.form.get('password2', '')
        if len(mdp) < 6:
            flash("Mot de passe trop court (6 caractères min).", "danger")
        elif mdp != mdp2:
            flash("Les mots de passe ne correspondent pas.", "danger")
        else:
            db.execute(
                "UPDATE users SET password_hash=? WHERE id=?",
                (generate_password_hash(mdp), row['id_user'])
            )
            db.execute("UPDATE reset_tokens SET statut='used' WHERE id=?", (row['id'],))
            db.commit()
            db.close()
            session.clear()
            flash("Mot de passe mis à jour. Reconnectez-vous.", "success")
            return redirect(url_for('auth.login'))

    db.close()
    return render_template('auth/nouveau_mdp.html', token=token)


@auth_bp.route('/logout')
def logout():
    """Déconnecte l'utilisateur et redirige vers la page de login.

    Returns:
        Response: Redirection vers /auth/login.
    """
    session.clear()
    flash("Vous avez été déconnecté.", "info")
    return redirect(url_for('auth.login'))
