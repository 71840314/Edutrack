"""routes/notes.py — Saisie et suppression des notes (SC-2)."""

from datetime import date

from flask import (
    Blueprint, abort, flash, jsonify, redirect,
    render_template, request, url_for,
)

from app.db import get_db
from app.models.eleve import Eleve
from app.models.note import Note

notes_bp = Blueprint('notes', __name__, url_prefix='/notes')


@notes_bp.before_request
def require_login():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))


@notes_bp.route('/saisir', methods=['GET', 'POST'])
def saisir():
    """Formulaire de saisie d'une note (SC-2 : < 60 secondes).

    GET  : Affiche le formulaire avec sélection élève + matière.
    POST : Valide et enregistre la note, redirige vers la fiche élève.
    """
    db = get_db()
    eleves = Eleve.fetch_all(db, inclure_archives=False)

    # Pré-calcul des matières par élève pour le JS de filtrage dynamique
    eleves_matieres = {}
    for e in eleves:
        matieres = e.get_matieres(db)
        eleves_matieres[e.id] = [m.to_dict() for m in matieres]

    id_eleve_pre = request.args.get('eleve', type=int)

    if request.method == 'POST':
        id_eleve    = request.form.get('id_eleve', type=int)
        id_matiere  = request.form.get('id_matiere', type=int)
        valeur_str  = request.form.get('valeur', '').strip()
        date_note   = request.form.get('date', '').strip()
        commentaire = request.form.get('commentaire', '').strip()

        # Validation
        erreurs = []
        if not id_eleve:
            erreurs.append("Sélectionnez un élève.")
        if not id_matiere:
            erreurs.append("Sélectionnez une matière.")
        try:
            valeur = float(valeur_str.replace(',', '.'))
            if not 0 <= valeur <= 20:
                erreurs.append("La note doit être entre 0 et 20.")
        except (ValueError, AttributeError):
            erreurs.append("Note invalide — saisissez un nombre entre 0 et 20.")
            valeur = None
        if not date_note:
            erreurs.append("La date de séance est obligatoire.")

        if erreurs:
            for msg in erreurs:
                flash(msg, "danger")
        else:
            Note.save(db, id_eleve, id_matiere, valeur, date_note, commentaire)
            db.close()
            flash("Note enregistrée avec succès.", "success")
            action = request.form.get('action', 'enregistrer')
            if action == 'encore':
                return redirect(url_for('notes.saisir', eleve=id_eleve))
            return redirect(url_for('eleves.detail', id=id_eleve))

    db.close()
    return render_template(
        'notes/saisie.html',
        eleves=eleves,
        eleves_matieres=eleves_matieres,
        id_eleve_pre=id_eleve_pre,
        today=date.today().isoformat(),
    )


@notes_bp.route('/<int:id>/modifier', methods=['GET', 'POST'])
def modifier(id):
    """Modification d'une note existante."""
    db = get_db()
    row = db.execute(
        "SELECT n.*, m.nom as matiere_nom, e.id as eleve_id, e.prenom, e.nom as eleve_nom "
        "FROM notes n JOIN matieres m ON m.id=n.id_matiere JOIN eleves e ON e.id=n.id_eleve "
        "WHERE n.id=?", (id,)
    ).fetchone()
    if not row:
        db.close()
        abort(404)

    if request.method == 'POST':
        valeur_str  = request.form.get('valeur', '').strip()
        date_note   = request.form.get('date', '').strip()
        commentaire = request.form.get('commentaire', '').strip()
        try:
            valeur = float(valeur_str.replace(',', '.'))
            assert 0 <= valeur <= 20
        except Exception:
            flash("Note invalide (0-20).", "danger")
            db.close()
            return redirect(url_for('notes.modifier', id=id))

        Note.update(db, id, valeur, date_note, commentaire)
        db.close()
        flash("Note modifiée.", "success")
        return redirect(url_for('eleves.detail', id=row['eleve_id']))

    db.close()
    return render_template('notes/modifier.html', note=row)


@notes_bp.route('/<int:id>/supprimer', methods=['POST'])
def supprimer(id):
    """Supprime une note et redirige vers la fiche de l'élève concerné."""
    db = get_db()
    row = db.execute("SELECT id_eleve FROM notes WHERE id = ?", (id,)).fetchone()
    id_eleve = row['id_eleve'] if row else None
    Note.delete(db, id)
    db.close()
    flash("Note supprimée.", "info")
    if id_eleve:
        return redirect(url_for('eleves.detail', id=id_eleve))
    return redirect(url_for('dashboard.index'))


@notes_bp.route('/data/<int:id_eleve>')
def data(id_eleve):
    """Retourne les notes d'un élève au format JSON pour Chart.js (SC-3)."""
    db = get_db()
    from app.models.matiere import Matiere
    eleve = Eleve.fetch_by_id(db, id_eleve)
    if not eleve:
        db.close()
        return jsonify({'error': 'Élève introuvable'}), 404

    matieres = eleve.get_matieres(db)
    datasets = []

    for m in matieres:
        notes = eleve.get_notes(db, m.id)
        notes_tri = sorted(notes, key=lambda n: n.date)
        datasets.append({
            'matiere': m.nom,
            'couleur': m.couleur,
            'notes': [{'date': n.date, 'valeur': n.valeur} for n in notes_tri],
        })

    db.close()
    return jsonify({'datasets': datasets})
