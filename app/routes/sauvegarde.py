"""routes/sauvegarde.py — full ZIP backup + CSV export (admin only)."""

import csv
import io
import os
import zipfile
from datetime import datetime

from flask import (Blueprint, Response, flash, redirect,
                   render_template, send_file, url_for)
from app.db import get_db

sauvegarde_bp = Blueprint('sauvegarde', __name__, url_prefix='/sauvegarde')

BACKUP_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'backups')

# toutes les tables à inclure dans le backup complet
TABLES = [
    'users', 'eleves', 'matieres', 'notes',
    'eleve_matiere', 'user_matiere', 'prof_adjoint',
    'parametres', 'sauvegardes',
]


@sauvegarde_bp.before_request
def require_admin():
    from flask import session
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))
    if session.get('role') != 'admin':
        flash("Accès réservé à l'administrateur.", "danger")
        return redirect(url_for('dashboard.index'))


def _ensure_backup_dir():
    os.makedirs(BACKUP_DIR, exist_ok=True)


def _build_zip(db):
    """Dump chaque table en CSV dans un ZIP en mémoire."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for table in TABLES:
            try:
                rows = db.execute(f"SELECT * FROM {table}").fetchall()
                if not rows:
                    continue
                cols = list(rows[0].keys())
                csv_buf = io.StringIO()
                w = csv.writer(csv_buf, delimiter=';')
                w.writerow(cols)
                for r in rows:
                    w.writerow([r[c] for c in cols])
                zf.writestr(f"{table}.csv", '\ufeff' + csv_buf.getvalue())
            except Exception:
                pass
    buf.seek(0)
    return buf


@sauvegarde_bp.route('/')
def index():
    db = get_db()
    nb_eleves = db.execute("SELECT COUNT(*) FROM eleves WHERE actif=1").fetchone()[0]
    nb_notes  = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    nb_users  = db.execute("SELECT COUNT(*) FROM users WHERE actif=1").fetchone()[0]

    rows = db.execute("SELECT * FROM sauvegardes ORDER BY created_at DESC").fetchall()

    _ensure_backup_dir()
    sauvegardes = []
    for s in rows:
        path = os.path.join(BACKUP_DIR, s['nom_fichier'])
        taille = round(os.path.getsize(path) / 1024) if os.path.exists(path) else 0
        sauvegardes.append({
            'nom_fichier': s['nom_fichier'],
            'created_at':  s['created_at'],
            'taille_ko':   taille,
        })

    return render_template('sauvegarde/index.html',
                           nb_eleves=nb_eleves,
                           nb_notes=nb_notes,
                           nb_users=nb_users,
                           sauvegardes=sauvegardes)


@sauvegarde_bp.route('/exporter', methods=['POST'])
def exporter():
    db = get_db()
    _ensure_backup_dir()

    ts  = datetime.now().strftime('%Y%m%d_%H%M%S')
    nom = f"edutrack_backup_{ts}.zip"
    path = os.path.join(BACKUP_DIR, nom)

    buf = _build_zip(db)
    data = buf.read()
    with open(path, 'wb') as f:
        f.write(data)

    db.execute("INSERT INTO sauvegardes (nom_fichier, created_at) VALUES (%s, NOW())", (nom,))
    db.commit()

    flash(f"Sauvegarde {nom} créée et téléchargée.", "success")
    return send_file(
        io.BytesIO(data),
        mimetype='application/zip',
        as_attachment=True,
        download_name=nom,
    )


@sauvegarde_bp.route('/telecharger/<nom_fichier>')
def telecharger(nom_fichier):
    nom_fichier = os.path.basename(nom_fichier)
    path = os.path.join(BACKUP_DIR, nom_fichier)
    if not os.path.exists(path):
        flash("Fichier introuvable.", "danger")
        return redirect(url_for('sauvegarde.index'))
    return send_file(path, as_attachment=True, download_name=nom_fichier)


@sauvegarde_bp.route('/exporter-csv', methods=['POST'])
def exporter_csv():
    db = get_db()
    rows = db.execute("""
        SELECT e.prenom, e.nom, e.niveau, m.nom as matiere,
               n.valeur, n.date, n.commentaire, n.validee
        FROM notes n
        JOIN eleves e ON e.id = n.id_eleve
        JOIN matieres m ON m.id = n.id_matiere
        ORDER BY e.nom, e.prenom, m.nom, n.date
    """).fetchall()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Prenom', 'Nom', 'Niveau', 'Matiere', 'Note', 'Date', 'Commentaire', 'Validee'])
    for r in rows:
        writer.writerow([r['prenom'], r['nom'], r['niveau'], r['matiere'],
                         r['valeur'], r['date'], r['commentaire'] or '', r['validee']])

    return Response(
        '\ufeff' + output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=edutrack_notes.csv'},
    )


@sauvegarde_bp.route('/restaurer', methods=['POST'])
def restaurer():
    # pas de restauration fichier .db en mode Supabase cloud
    flash("Restauration directe non disponible (base cloud Supabase). Utilisez le dashboard Supabase pour importer vos données.", "warning")
    return redirect(url_for('sauvegarde.index'))
