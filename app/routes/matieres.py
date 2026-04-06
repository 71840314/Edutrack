"""routes/matieres.py — Gestion des matières (SC-2)."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.db import get_db
from app.models.matiere import Matiere

matieres_bp = Blueprint('matieres', __name__, url_prefix='/matieres')


@matieres_bp.before_request
def require_admin():
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))
    if session.get('role') != 'admin':
        flash("Accès réservé à l'administrateur.", "danger")
        return redirect(url_for('dashboard.index'))


@matieres_bp.route('/')
def liste():
    """Liste toutes les matieres avec le nombre d'eleves associes."""
    db = get_db()
    matieres = Matiere.fetch_all(db)

    # nb eleves par matiere
    for m in matieres:
        row = db.execute(
            "SELECT COUNT(*) FROM eleve_matiere WHERE id_matiere=?", (m.id,)
        ).fetchone()
        m._nb_eleves = row[0] if row else 0

    db.close()
    return render_template('matieres/index.html', matieres=matieres)


@matieres_bp.route('/nouvelle', methods=['POST'])
def nouvelle():
    """Cree une nouvelle matiere."""
    db = get_db()
    nom     = request.form.get('nom', '').strip()
    couleur = request.form.get('couleur', '#3B82F6').strip()

    if not nom:
        flash("Le nom de la matiere est obligatoire.", "danger")
        db.close()
        return redirect(url_for('matieres.liste'))

    existing = db.execute("SELECT id FROM matieres WHERE nom=?", (nom,)).fetchone()
    if existing:
        flash(f"La matiere '{nom}' existe deja.", "warning")
        db.close()
        return redirect(url_for('matieres.liste'))

    db.execute("INSERT INTO matieres (nom, couleur) VALUES (?, ?)", (nom, couleur))
    db.commit()
    db.close()
    flash(f"Matiere '{nom}' creee.", "success")
    return redirect(url_for('matieres.liste'))


@matieres_bp.route('/<int:id>/supprimer', methods=['POST'])
def supprimer(id):
    """Supprime une matiere si elle n'a aucune note."""
    db = get_db()
    row = db.execute("SELECT COUNT(*) FROM notes WHERE id_matiere=?", (id,)).fetchone()
    if row and row[0] > 0:
        flash("Impossible de supprimer : des notes existent pour cette matiere.", "danger")
        db.close()
        return redirect(url_for('matieres.liste'))

    db.execute("DELETE FROM eleve_matiere WHERE id_matiere=?", (id,))
    db.execute("DELETE FROM matieres WHERE id=?", (id,))
    db.commit()
    db.close()
    flash("Matiere supprimee.", "info")
    return redirect(url_for('matieres.liste'))
