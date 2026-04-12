"""routes/admin.py — Gestion des profs, matières et réinitialisations (admin only)."""

import re
import secrets
import unicodedata

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from app.db import get_db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.before_request
def require_admin():
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))
    if session.get('role') != 'admin':
        flash("Accès réservé à l'administrateur.", "danger")
        return redirect(url_for('dashboard.index'))


def _slugify(s):
    s = unicodedata.normalize('NFKD', s.lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]', '', s)


def _gen_username(prenom, nom, db):
    base = f"{_slugify(prenom[0])}.{_slugify(nom)}"
    username = base
    i = 2
    while db.execute("SELECT id FROM users WHERE username=%s", (username,)).fetchone():
        username = f"{base}{i}"
        i += 1
    return username


def _gen_password(length=10):
    import string
    chars = string.ascii_letters + string.digits + '!@#'
    return ''.join(secrets.choice(chars) for _ in range(length))


@admin_bp.route('/profs')
def profs():
    db = get_db()
    users = db.execute(
        "SELECT id, username, nom_affiche, prenom, role, actif, created_at FROM users "
        "WHERE role != 'admin' ORDER BY actif DESC, nom_affiche"
    ).fetchall()

    matieres_map = {}
    for row in db.execute(
        "SELECT um.id_user, m.nom, m.couleur FROM user_matiere um "
        "JOIN matieres m ON m.id=um.id_matiere"
    ).fetchall():
        matieres_map.setdefault(row['id_user'], []).append({'nom': row['nom'], 'couleur': row['couleur']})

    notes_map = {}
    for row in db.execute(
        "SELECT id_auteur, COUNT(*) as n FROM notes WHERE id_auteur IS NOT NULL GROUP BY id_auteur"
    ).fetchall():
        notes_map[row['id_auteur']] = row['n']

    matieres_all = db.execute("SELECT id, nom, couleur FROM matieres ORDER BY nom").fetchall()

    return render_template(
        'admin/profs.html',
        users=users,
        matieres_map=matieres_map,
        notes_map=notes_map,
        matieres_all=matieres_all,
    )


@admin_bp.route('/profs/nouveau', methods=['POST'])
def nouveau_prof():
    nom    = request.form.get('nom', '').strip()
    prenom = request.form.get('prenom', '').strip()
    role   = request.form.get('role', 'prof')
    mats   = request.form.getlist('matieres')

    if not nom or not prenom:
        flash("Nom et prénom obligatoires.", "danger")
        return redirect(url_for('admin.profs'))
    if role not in ('prof', 'adjoint'):
        role = 'prof'

    from app.supabase_auth import create_user as sb_create
    import httpx

    db = get_db()
    username    = _gen_username(prenom, nom, db)
    password    = _gen_password()
    nom_affiche = f"{prenom} {nom}"
    email       = f"{username}@edutrack.local"

    # créer dans Supabase Auth
    auth_id = None
    try:
        result  = sb_create(email, password, metadata={'role': role, 'nom_affiche': nom_affiche})
        auth_id = result['id']
    except httpx.HTTPStatusError as e:
        flash(f"Erreur Supabase Auth : {e.response.text[:120]}", "danger")
        return redirect(url_for('admin.profs'))

    db.execute(
        "INSERT INTO users (username, password_hash, role, nom_affiche, prenom, actif, auth_id) "
        "VALUES (%s, %s, %s, %s, %s, 1, %s)",
        (username, '', role, nom_affiche, prenom, auth_id)
    )
    uid = db.execute("SELECT id FROM users WHERE username=%s", (username,)).fetchone()['id']

    for id_mat in mats:
        db.execute(
            "INSERT INTO user_matiere (id_user, id_matiere) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (uid, int(id_mat))
        )

    db.commit()
    flash(f"Compte créé — login : {username} / mdp provisoire : {password}", "success")
    return redirect(url_for('admin.profs'))


@admin_bp.route('/profs/<int:id>/toggle', methods=['POST'])
def toggle_prof(id):
    db = get_db()
    row = db.execute("SELECT actif, nom_affiche FROM users WHERE id=%s AND role!='admin'", (id,)).fetchone()
    if not row:
        flash("Utilisateur introuvable.", "danger")
        return redirect(url_for('admin.profs'))
    new_actif = 0 if row['actif'] else 1
    db.execute("UPDATE users SET actif=%s WHERE id=%s", (new_actif, id))
    db.commit()
    etat = "réactivé" if new_actif else "désactivé"
    flash(f"{row['nom_affiche']} {etat}.", "info")
    return redirect(url_for('admin.profs'))


@admin_bp.route('/profs/<int:id>/supprimer', methods=['POST'])
def supprimer_prof(id):
    db = get_db()
    row = db.execute("SELECT nom_affiche FROM users WHERE id=%s AND role!='admin'", (id,)).fetchone()
    if not row:
        flash("Utilisateur introuvable.", "danger")
        return redirect(url_for('admin.profs'))
    db.execute("DELETE FROM user_matiere WHERE id_user=%s", (id,))
    db.execute("DELETE FROM prof_adjoint WHERE id_prof=%s OR id_adjoint=%s", (id, id))
    db.execute("DELETE FROM reset_tokens WHERE id_user=%s", (id,))
    db.execute("DELETE FROM users WHERE id=%s", (id,))
    db.commit()
    flash(f"{row['nom_affiche']} supprimé (notes conservées).", "info")
    return redirect(url_for('admin.profs'))


@admin_bp.route('/matieres')
def matieres_assign():
    db = get_db()
    matieres = db.execute("SELECT id, nom, couleur FROM matieres ORDER BY nom").fetchall()

    profs_par_mat = {}
    for row in db.execute(
        "SELECT um.id_matiere, u.id, u.nom_affiche, u.role, u.actif "
        "FROM user_matiere um JOIN users u ON u.id=um.id_user "
        "WHERE u.role != 'admin' ORDER BY u.nom_affiche"
    ).fetchall():
        profs_par_mat.setdefault(row['id_matiere'], []).append(dict(row))

    all_users = db.execute(
        "SELECT id, nom_affiche, role FROM users WHERE role != 'admin' AND actif=1 ORDER BY nom_affiche"
    ).fetchall()

    return render_template(
        'admin/matieres_assign.html',
        matieres=matieres,
        profs_par_mat=profs_par_mat,
        all_users=all_users,
    )


@admin_bp.route('/matieres/<int:id_mat>/assigner', methods=['POST'])
def assigner_matiere(id_mat):
    id_user = request.form.get('id_user', type=int)
    if not id_user:
        flash("Sélectionnez un utilisateur.", "danger")
        return redirect(url_for('admin.matieres_assign'))
    db = get_db()
    db.execute(
        "INSERT INTO user_matiere (id_user, id_matiere) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (id_user, id_mat)
    )
    db.commit()
    flash("Assignation ajoutée.", "success")
    return redirect(url_for('admin.matieres_assign'))


@admin_bp.route('/matieres/<int:id_mat>/retirer/<int:id_user>', methods=['POST'])
def retirer_matiere(id_mat, id_user):
    db = get_db()
    nb_notes = db.execute(
        "SELECT COUNT(*) FROM notes WHERE id_matiere=%s AND id_auteur=%s", (id_mat, id_user)
    ).fetchone()[0]
    db.execute("DELETE FROM user_matiere WHERE id_user=%s AND id_matiere=%s", (id_user, id_mat))
    db.commit()
    if nb_notes > 0:
        flash(f"Prof retiré de la matière. Attention : {nb_notes} note(s) déjà saisies conservées.", "warning")
    else:
        flash("Prof retiré de la matière.", "info")
    return redirect(url_for('admin.matieres_assign'))


@admin_bp.route('/resets')
def resets():
    db = get_db()
    demandes = db.execute(
        "SELECT rt.id, rt.token, rt.statut, rt.created_at, u.nom_affiche, u.username "
        "FROM reset_tokens rt JOIN users u ON u.id=rt.id_user "
        "WHERE rt.statut IN ('pending','approved') ORDER BY rt.created_at DESC"
    ).fetchall()
    return render_template('admin/resets.html', demandes=demandes)


@admin_bp.route('/resets/<int:id>/approuver', methods=['POST'])
def approuver_reset(id):
    from flask import session
    db = get_db()
    row = db.execute("SELECT * FROM reset_tokens WHERE id=%s AND statut='pending'", (id,)).fetchone()
    if not row:
        flash("Demande introuvable ou déjà traitée.", "warning")
        return redirect(url_for('admin.resets'))
    # un admin ne peut pas approuver sa propre demande
    if row['id_user'] == session.get('user_id'):
        flash("Vous ne pouvez pas approuver votre propre demande de reset.", "danger")
        return redirect(url_for('admin.resets'))
    db.execute("UPDATE reset_tokens SET statut='approved' WHERE id=%s", (id,))
    db.commit()
    flash("Demande approuvée. Le prof peut maintenant changer son mot de passe.", "success")
    return redirect(url_for('admin.resets'))
