"""routes/sauvegarde.py — Export CSV des notes (admin only)."""

import csv
import io

from flask import Blueprint, Response, flash, redirect, render_template, url_for
from app.db import get_db

sauvegarde_bp = Blueprint('sauvegarde', __name__, url_prefix='/sauvegarde')


@sauvegarde_bp.before_request
def require_admin():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))
    if session.get('role') != 'admin':
        flash("Accès réservé à l'administrateur.", "danger")
        return redirect(url_for('dashboard.index'))


@sauvegarde_bp.route('/')
def index():
    db = get_db()
    nb_eleves = db.execute("SELECT COUNT(*) FROM eleves WHERE actif=1").fetchone()[0]
    nb_notes  = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    return render_template('sauvegarde/index.html', nb_eleves=nb_eleves, nb_notes=nb_notes)


@sauvegarde_bp.route('/exporter-csv', methods=['POST'])
def exporter_csv():
    db = get_db()
    rows = db.execute("""
        SELECT e.prenom, e.nom, e.niveau, m.nom as matiere,
               n.valeur, n.date, n.commentaire
        FROM notes n
        JOIN eleves e ON e.id = n.id_eleve
        JOIN matieres m ON m.id = n.id_matiere
        ORDER BY e.nom, e.prenom, m.nom, n.date
    """).fetchall()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Prenom', 'Nom', 'Niveau', 'Matiere', 'Note', 'Date', 'Commentaire'])
    for r in rows:
        writer.writerow([r['prenom'], r['nom'], r['niveau'], r['matiere'],
                         r['valeur'], r['date'], r['commentaire'] or ''])

    return Response(
        '\ufeff' + output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=edutrack_notes.csv'}
    )
