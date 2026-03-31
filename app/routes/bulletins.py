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
    db = get_db()
    eleves = Eleve.fetch_all(db, inclure_archives=False)
    for e in eleves:
        e._moyenne_cache  = e.get_moyenne(db) or 0.0
        e._nb_notes_cache = len(e.get_notes(db))
    db.close()
    return render_template('bulletins/apercu.html', eleves=eleves)


@bulletins_bp.route('/<int:id>/apercu', methods=['GET', 'POST'])
def apercu(id):
    """Prévisualisation et génération du bulletin PDF d'un élève."""
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        abort(404)

    periode     = request.form.get('periode', 'Trimestre 1 — 2025/2026') \
                  if request.method == 'POST' else 'Trimestre 1 — 2025/2026'
    commentaire = request.form.get('commentaire', '') \
                  if request.method == 'POST' else ''

    bulletin = Bulletin(eleve, commentaire, periode)
    donnees  = bulletin.preparer_donnees(db)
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

    bulletin = Bulletin(eleve, commentaire, periode)

    # Génère dans un fichier temporaire
    tmp = tempfile.NamedTemporaryFile(
        suffix='.pdf',
        prefix=f'bulletin_{eleve.nom}_{eleve.prenom}_',
        delete=False,
    )
    tmp.close()

    try:
        chemin = bulletin.generer_pdf(db, tmp.name)
        db.close()
        nom_fichier = f"Bulletin_{eleve.nom}_{eleve.prenom}.pdf"
        return send_file(chemin, as_attachment=True, download_name=nom_fichier,
                         mimetype='application/pdf')
    except Exception as exc:
        db.close()
        flash(f"Erreur lors de la génération du PDF : {exc}", "danger")
        return redirect(url_for('bulletins.apercu', id=id))
