"""routes/auth.py — Auth via Supabase Auth."""

from functools import wraps

from flask import (
    Blueprint, flash, redirect, render_template,
    request, session, url_for,
)

from app.db import get_db
from app.supabase_auth import sign_in, update_user_password

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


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
            flash("Acces reserve a l'administrateur.", "danger")
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        db  = get_db()
        row = db.execute(
            "SELECT id, username, role, nom_affiche, actif, auth_id FROM users WHERE username=%s",
            (username,)
        ).fetchone()

        if row and not row['actif']:
            flash("Ce compte est desactive. Contactez l'administrateur.", "danger")
        elif row and row['auth_id']:
            email  = f"{username}@edutrack.local"
            result = sign_in(email, password)
            if result:
                matieres_ids, matieres_noms = [], []
                for m in db.execute(
                    "SELECT m.id, m.nom FROM matieres m "
                    "JOIN user_matiere um ON um.id_matiere=m.id "
                    "WHERE um.id_user=%s ORDER BY m.nom",
                    (row['id'],)
                ).fetchall():
                    matieres_ids.append(m['id'])
                    matieres_noms.append(m['nom'])

                session.permanent         = False
                session['user_id']        = row['id']
                session['username']       = row['username']
                session['role']           = row['role'] or 'prof'
                session['nom_affiche']    = row['nom_affiche'] or username
                session['matieres_ids']   = matieres_ids
                session['matieres_noms']  = matieres_noms
                session['auth_id']        = str(row['auth_id'])
                return redirect(url_for('dashboard.index'))
            else:
                flash("Identifiants incorrects.", "danger")
        else:
            flash("Identifiants incorrects.", "danger")

    return render_template('auth/login.html')


@auth_bp.route('/profil')
def profil():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    return render_template('auth/profil.html')


@auth_bp.route('/profil/changer-mdp', methods=['POST'])
def changer_mdp():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    mdp  = request.form.get('password', '')
    mdp2 = request.form.get('password2', '')

    if len(mdp) < 6:
        flash("Mot de passe trop court (6 car. min).", "danger")
    elif mdp != mdp2:
        flash("Les mots de passe ne correspondent pas.", "danger")
    else:
        auth_id = session.get('auth_id')
        # fallback : récupère auth_id depuis la DB si absent de la session
        if not auth_id:
            db  = get_db()
            row = db.execute("SELECT auth_id FROM users WHERE id=%s", (session['user_id'],)).fetchone()
            if row and row['auth_id']:
                auth_id = str(row['auth_id'])
                session['auth_id'] = auth_id  # met en cache pour la suite
        if auth_id:
            update_user_password(auth_id, mdp)
            flash("Mot de passe mis a jour.", "success")
        else:
            flash("Erreur : compte non lié à Supabase Auth.", "danger")

    return redirect(url_for('auth.profil'))


@auth_bp.route('/logout')
def logout():
    session.clear()
    flash("Vous avez été déconnecté.", "info")
    return redirect(url_for('auth.login'))
