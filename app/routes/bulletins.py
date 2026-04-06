"""routes/bulletins.py — Génération des bulletins PDF (SC-6)."""

import os
import tempfile

from flask import (
    Blueprint, abort, redirect, render_template,
    request, send_file, url_for, flash,
)

from app.db import get_db
from app.models.bulletin import Bulletin
from app.models.eleve import Eleve

bulletins_bp = Blueprint('bulletins', __name__, url_prefix='/bulletins')


@bulletins_bp.before_request
def require_login():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))


@bulletins_bp.route('/')
def liste():
    """Affiche la liste des élèves actifs pour sélectionner un bulletin."""
    from flask import session
    db = get_db()
    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    is_restricted = role in ('prof', 'adjoint') and matieres_ids

    eleves = Eleve.fetch_all(db, inclure_archives=False)
    for e in eleves:
        if is_restricted:
            notes = []
            for mid in matieres_ids:
                notes.extend(e.get_notes(db, mid))
            e._nb_notes_cache = len(notes)
            e._moyenne_cache  = round(sum(n.valeur for n in notes) / len(notes), 2) if notes else 0.0
        else:
            e._moyenne_cache  = e.get_moyenne(db) or 0.0
            e._nb_notes_cache = len(e.get_notes(db))
    db.close()
    return render_template('bulletins/apercu.html', eleves=eleves, is_restricted=is_restricted)


@bulletins_bp.route('/<int:id>/apercu', methods=['GET', 'POST'])
def apercu(id):
    """Prévisualisation et génération du bulletin PDF d'un élève."""
    from flask import session
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        abort(404)

    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    mats_filter   = matieres_ids if role in ('prof', 'adjoint') and matieres_ids else None

    periode     = request.form.get('periode', 'Trimestre 1 — 2025/2026') \
                  if request.method == 'POST' else 'Trimestre 1 — 2025/2026'
    commentaire = request.form.get('commentaire', '') \
                  if request.method == 'POST' else ''

    bulletin = Bulletin(eleve, commentaire, periode)
    donnees  = bulletin.preparer_donnees(db, matieres_ids=mats_filter)
    db.close()
    return render_template('bulletins/apercu_detail.html',
                           eleve=eleve,
                           donnees=donnees,
                           periode=periode,
                           commentaire=commentaire)


@bulletins_bp.route('/<int:id>/pdf', methods=['POST'])
def generer_pdf(id):
    """Génère et télécharge le bulletin PDF d'un élève (SC-6)."""
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        abort(404)

    periode     = request.form.get('periode', 'Trimestre 1 — 2025/2026')
    commentaire = request.form.get('commentaire', '')

    from flask import session
    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    mats_filter   = matieres_ids if role in ('prof', 'adjoint') and matieres_ids else None

    bulletin = Bulletin(eleve, commentaire, periode)

    # Génère dans un fichier temporaire
    tmp = tempfile.NamedTemporaryFile(
        suffix='.pdf',
        prefix=f'bulletin_{eleve.nom}_{eleve.prenom}_',
        delete=False,
    )
    tmp.close()

    try:
        chemin = bulletin.generer_pdf(db, tmp.name, matieres_ids=mats_filter)
        db.close()
        nom_fichier = f"Bulletin_{eleve.nom}_{eleve.prenom}.pdf"
        return send_file(chemin, as_attachment=True, download_name=nom_fichier,
                         mimetype='application/pdf')
    except Exception as exc:
        db.close()
        flash(f"Erreur lors de la génération du PDF : {exc}", "danger")
        return redirect(url_for('bulletins.apercu', id=id))
