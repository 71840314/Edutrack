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
    """Formulaire de saisie d'une note (SC-2 : < 60 secondes)."""
    from flask import session
    role         = session.get('role', 'prof')
    mats_ids     = session.get('matieres_ids', [])
    is_restricted = role in ('prof', 'adjoint') and mats_ids

    db = get_db()
    eleves = Eleve.fetch_all(db, inclure_archives=False)

    # pré-calcul matières par élève — filtré si prof/adjoint
    eleves_matieres = {}
    for e in eleves:
        matieres = e.get_matieres(db)
        mats = [m.to_dict() for m in matieres]
        if is_restricted:
            mats = [m for m in mats if m['id'] in mats_ids]
        eleves_matieres[e.id] = mats

    id_eleve_pre = request.args.get('eleve', type=int)

    if request.method == 'POST':
        id_eleve    = request.form.get('id_eleve', type=int)
        id_matiere  = request.form.get('id_matiere', type=int)
        valeur_str  = request.form.get('valeur', '').strip()
        date_note   = request.form.get('date', '').strip()
        commentaire = request.form.get('commentaire', '').strip()

        erreurs = []
        if not id_eleve:
            erreurs.append("Sélectionnez un élève.")
        if not id_matiere:
            erreurs.append("Sélectionnez une matière.")
        # sécurité : prof/adjoint limité à ses matières
        if is_restricted and id_matiere not in mats_ids:
            erreurs.append("Vous ne pouvez saisir des notes que pour vos matières.")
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
            # adjoint : validee=0 sauf si auto_valider activé par un prof de cette matière
            uid = session.get('user_id')
            validee = 1
            if role == 'adjoint' and uid and id_matiere:
                row_auto = db.execute(
                    "SELECT pa.auto_valider FROM prof_adjoint pa "
                    "JOIN user_matiere um ON um.id_user=pa.id_prof AND um.id_matiere=? "
                    "WHERE pa.id_adjoint=? AND pa.auto_valider=1 LIMIT 1",
                    (id_matiere, uid)
                ).fetchone()
                validee = 1 if row_auto else 0

            Note.save(db, id_eleve, id_matiere, valeur, date_note, commentaire,
                      validee=validee, id_auteur=session.get('user_id'))
            db.close()
            if validee == 0:
                flash("Note soumise — en attente de validation par le professeur.", "info")
            else:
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
        mats_ids=mats_ids,
    )


@notes_bp.route('/<int:id>/modifier', methods=['GET', 'POST'])
def modifier(id):
    """Modification d'une note existante."""
    from flask import session
    db = get_db()
    row = db.execute(
        "SELECT n.*, m.nom as matiere_nom, e.id as eleve_id, e.prenom, e.nom as eleve_nom "
        "FROM notes n JOIN matieres m ON m.id=n.id_matiere JOIN eleves e ON e.id=n.id_eleve "
        "WHERE n.id=?", (id,)
    ).fetchone()
    if not row:
        db.close()
        abort(404)

    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])
    if role == 'prof' and mats_ids and row['id_matiere'] not in mats_ids:
        db.close()
        abort(403)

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
    from flask import session
    db = get_db()
    row = db.execute("SELECT id_eleve, id_matiere FROM notes WHERE id = ?", (id,)).fetchone()
    id_eleve = row['id_eleve'] if row else None

    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])
    if role == 'prof' and mats_ids and row and row['id_matiere'] not in mats_ids:
        db.close()
        abort(403)

    Note.delete(db, id)
    db.close()
    flash("Note supprimée.", "info")
    if id_eleve:
        return redirect(url_for('eleves.detail', id=id_eleve))
    return redirect(url_for('dashboard.index'))


@notes_bp.route('/en-attente')
def en_attente():
    """Notes en attente de validation pour le prof courant."""
    from flask import session
    db = get_db()
    uid  = session.get('user_id')
    role = session.get('role', 'prof')

    if role not in ('prof', 'admin'):
        db.close()
        abort(403)

    # notes en attente pour les matières du prof
    if role == 'admin':
        rows = db.execute(
            "SELECT n.*, m.nom as matiere_nom, e.prenom, e.nom as eleve_nom, "
            "u.nom_affiche as auteur_nom "
            "FROM notes n "
            "JOIN matieres m ON m.id=n.id_matiere "
            "JOIN eleves e ON e.id=n.id_eleve "
            "LEFT JOIN users u ON u.id=n.id_auteur "
            "WHERE n.validee=0 ORDER BY n.date DESC"
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT n.*, m.nom as matiere_nom, e.prenom, e.nom as eleve_nom, "
            "u.nom_affiche as auteur_nom "
            "FROM notes n "
            "JOIN matieres m ON m.id=n.id_matiere "
            "JOIN eleves e ON e.id=n.id_eleve "
            "LEFT JOIN users u ON u.id=n.id_auteur "
            "JOIN user_matiere um ON um.id_matiere=n.id_matiere AND um.id_user=? "
            "WHERE n.validee=0 ORDER BY n.date DESC",
            (uid,)
        ).fetchall()

    # adjoints liés au prof courant
    if role == 'admin':
        adjoints = []
    else:
        adjoints = db.execute(
            "SELECT pa.id_adjoint, pa.auto_valider, u.nom_affiche, "
            "GROUP_CONCAT(m.nom, ', ') as matieres_noms "
            "FROM prof_adjoint pa "
            "JOIN users u ON u.id=pa.id_adjoint "
            "JOIN user_matiere um ON um.id_user=pa.id_adjoint "
            "JOIN matieres m ON m.id=um.id_matiere "
            "WHERE pa.id_prof=? "
            "GROUP BY pa.id_adjoint",
            (uid,)
        ).fetchall()

        # candidats pour ajouter un adjoint (adjoints qui partagent une matière)
    if role == 'admin':
        candidats = []
    else:
        candidats = db.execute(
            "SELECT DISTINCT u.id, u.nom_affiche FROM users u "
            "JOIN user_matiere um ON um.id_user=u.id "
            "JOIN user_matiere um2 ON um2.id_matiere=um.id_matiere AND um2.id_user=? "
            "WHERE u.role='adjoint' AND u.actif=1 "
            "AND u.id NOT IN (SELECT id_adjoint FROM prof_adjoint WHERE id_prof=?)",
            (uid, uid)
        ).fetchall()

    db.close()
    return render_template('notes/en_attente.html',
                           notes_attente=rows,
                           adjoints=adjoints,
                           candidats=candidats)


@notes_bp.route('/<int:id>/valider', methods=['POST'])
def valider(id):
    db = get_db()
    row = db.execute("SELECT id_eleve FROM notes WHERE id=?", (id,)).fetchone()
    if not row:
        db.close()
        abort(404)
    db.execute("UPDATE notes SET validee=1 WHERE id=?", (id,))
    db.commit()
    db.close()
    flash("Note validée.", "success")
    return redirect(url_for('notes.en_attente'))


@notes_bp.route('/<int:id>/rejeter', methods=['POST'])
def rejeter(id):
    db = get_db()
    row = db.execute("SELECT id_eleve FROM notes WHERE id=?", (id,)).fetchone()
    if not row:
        db.close()
        abort(404)
    db.execute("DELETE FROM notes WHERE id=?", (id,))
    db.commit()
    db.close()
    flash("Note rejetée et supprimée.", "info")
    return redirect(url_for('notes.en_attente'))


@notes_bp.route('/en-attente/tout-valider', methods=['POST'])
def tout_valider():
    from flask import session
    db  = get_db()
    uid = session.get('user_id')
    role = session.get('role', 'prof')

    if role == 'admin':
        db.execute("UPDATE notes SET validee=1 WHERE validee=0")
    else:
        db.execute(
            "UPDATE notes SET validee=1 WHERE validee=0 AND id_matiere IN "
            "(SELECT id_matiere FROM user_matiere WHERE id_user=?)",
            (uid,)
        )
    db.commit()
    db.close()
    flash("Toutes les notes en attente ont été validées.", "success")
    return redirect(url_for('notes.en_attente'))


@notes_bp.route('/adjoints/ajouter', methods=['POST'])
def adjoints_ajouter():
    from flask import session
    uid         = session.get('user_id')
    id_adjoint  = request.form.get('id_adjoint', type=int)
    if not id_adjoint or not uid:
        abort(400)
    db = get_db()
    # vérif que l'adjoint partage bien une matière
    shared = db.execute(
        "SELECT 1 FROM user_matiere um1 JOIN user_matiere um2 "
        "ON um1.id_matiere=um2.id_matiere "
        "WHERE um1.id_user=? AND um2.id_user=?",
        (uid, id_adjoint)
    ).fetchone()
    if not shared:
        db.close()
        flash("Cet adjoint ne partage aucune matière avec vous.", "danger")
        return redirect(url_for('notes.en_attente'))
    db.execute(
        "INSERT OR IGNORE INTO prof_adjoint (id_prof, id_adjoint, auto_valider) VALUES (?,?,0)",
        (uid, id_adjoint)
    )
    db.commit()
    db.close()
    flash("Adjoint ajouté.", "success")
    return redirect(url_for('notes.en_attente'))


@notes_bp.route('/adjoints/<int:id_adjoint>/toggle-auto', methods=['POST'])
def adjoints_toggle_auto(id_adjoint):
    from flask import session
    uid = session.get('user_id')
    db  = get_db()
    row = db.execute("SELECT * FROM prof_adjoint WHERE id_adjoint=? AND id_prof=?", (id_adjoint, uid)).fetchone()
    if not row:
        db.close()
        abort(404)
    new_val = 0 if row['auto_valider'] else 1
    db.execute("UPDATE prof_adjoint SET auto_valider=? WHERE id_adjoint=? AND id_prof=?", (new_val, id_adjoint, uid))
    db.commit()
    db.close()
    state = "activée" if new_val else "désactivée"
    flash(f"Validation automatique {state}.", "success")
    return redirect(url_for('notes.en_attente'))


@notes_bp.route('/adjoints/<int:id_adjoint>/retirer', methods=['POST'])
def adjoints_retirer(id_adjoint):
    from flask import session
    uid = session.get('user_id')
    db  = get_db()
    row = db.execute("SELECT * FROM prof_adjoint WHERE id_adjoint=? AND id_prof=?", (id_adjoint, uid)).fetchone()
    if not row:
        db.close()
        abort(404)
    db.execute("DELETE FROM prof_adjoint WHERE id_adjoint=? AND id_prof=?", (id_adjoint, uid))
    db.commit()
    db.close()
    flash("Adjoint retiré.", "info")
    return redirect(url_for('notes.en_attente'))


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
