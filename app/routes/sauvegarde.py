"""routes/sauvegarde.py — Sauvegarde / restauration BDD (SC-8)."""

import csv
import io
import os
import shutil
from datetime import datetime

from flask import (
    Blueprint, Response, flash, redirect, render_template,
    request, send_file, url_for,
)

from app.db import DB_PATH, get_db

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


# Dossier de stockage des sauvegardes (dans le répertoire racine du projet)
BACKUP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'backups')


def _liste_sauvegardes() -> list[dict]:
    """Retourne la liste des sauvegardes existantes triée par date décroissante.

    Returns:
        Liste de dicts {nom_fichier, chemin, taille_ko, created_at}.
    """
    os.makedirs(BACKUP_DIR, exist_ok=True)
    sauvegardes = []
    for fname in os.listdir(BACKUP_DIR):
        if fname.endswith('.db'):
            chemin = os.path.join(BACKUP_DIR, fname)
            stat   = os.stat(chemin)
            sauvegardes.append({
                'nom_fichier': fname,
                'chemin':      chemin,
                'taille_ko':   round(stat.st_size / 1024, 1),
                'created_at':  datetime.fromtimestamp(stat.st_mtime).strftime('%d/%m/%Y %H:%M'),
            })
    # Tri chronologique décroissant (plus récente en premier)
    sauvegardes.sort(key=lambda x: x['created_at'], reverse=True)
    return sauvegardes


@sauvegarde_bp.route('/')
def index():
    """Page principale de sauvegarde — liste les sauvegardes existantes."""
    sauvegardes = _liste_sauvegardes()
    taille_db   = round(os.path.getsize(DB_PATH) / 1024, 1) if os.path.exists(DB_PATH) else 0
    return render_template('sauvegarde/index.html',
                           sauvegardes=sauvegardes,
                           taille_db=taille_db)


@sauvegarde_bp.route('/exporter', methods=['POST'])
def exporter():
    """Crée une copie horodatée de la BDD et la propose au téléchargement."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    horodatage = datetime.now().strftime('%Y%m%d_%H%M%S')
    nom_backup = f'edutrack_backup_{horodatage}.db'
    chemin_dest = os.path.join(BACKUP_DIR, nom_backup)

    try:
        shutil.copy2(DB_PATH, chemin_dest)

        # Enregistre la sauvegarde en BDD
        db = get_db()
        db.execute("INSERT INTO sauvegardes (nom_fichier) VALUES (?)", (nom_backup,))
        db.commit()
        db.close()

        flash(f"Sauvegarde créée : {nom_backup}", "success")
        return send_file(chemin_dest, as_attachment=True,
                         download_name=nom_backup, mimetype='application/octet-stream')
    except Exception as exc:
        flash(f"Erreur lors de la sauvegarde : {exc}", "danger")
        return redirect(url_for('sauvegarde.index'))


@sauvegarde_bp.route('/telecharger/<nom_fichier>')
def telecharger(nom_fichier):
    """Télécharge une sauvegarde existante."""
    chemin = os.path.join(BACKUP_DIR, nom_fichier)
    if not os.path.isfile(chemin):
        flash("Fichier de sauvegarde introuvable.", "danger")
        return redirect(url_for('sauvegarde.index'))
    return send_file(chemin, as_attachment=True,
                     download_name=nom_fichier, mimetype='application/octet-stream')


@sauvegarde_bp.route('/exporter-csv', methods=['POST'])
def exporter_csv():
    """Exporte toutes les notes au format CSV compatible Excel."""
    db = get_db()
    rows = db.execute("""
        SELECT e.prenom, e.nom, e.niveau, m.nom as matiere,
               n.valeur, n.date, n.commentaire
        FROM notes n
        JOIN eleves e ON e.id = n.id_eleve
        JOIN matieres m ON m.id = n.id_matiere
        ORDER BY e.nom, e.prenom, m.nom, n.date
    """).fetchall()
    db.close()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Prenom', 'Nom', 'Niveau', 'Matiere', 'Note', 'Date', 'Commentaire'])
    for r in rows:
        writer.writerow([r['prenom'], r['nom'], r['niveau'], r['matiere'], r['valeur'], r['date'], r['commentaire'] or ''])

    return Response(
        '\ufeff' + output.getvalue(),  # BOM UTF-8 pour Excel
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=edutrack_notes.csv'}
    )


@sauvegarde_bp.route('/restaurer', methods=['POST'])
def restaurer():
    """Restaure la BDD depuis un fichier uploadé.

    Crée d'abord une sauvegarde de sécurité de la BDD actuelle avant
    d'écraser avec le fichier fourni.
    """
    fichier = request.files.get('fichier_db')
    if not fichier or not fichier.filename.endswith('.db'):
        flash("Sélectionnez un fichier .db valide.", "danger")
        return redirect(url_for('sauvegarde.index'))

    # Sauvegarde de sécurité avant écrasement
    os.makedirs(BACKUP_DIR, exist_ok=True)
    horodatage  = datetime.now().strftime('%Y%m%d_%H%M%S')
    nom_securite = f'edutrack_avant_restauration_{horodatage}.db'
    shutil.copy2(DB_PATH, os.path.join(BACKUP_DIR, nom_securite))

    try:
        fichier.save(DB_PATH)
        flash(
            f"Base de données restaurée avec succès. "
            f"Sauvegarde de sécurité : {nom_securite}",
            "success",
        )
    except Exception as exc:
        flash(f"Erreur lors de la restauration : {exc}", "danger")

    return redirect(url_for('sauvegarde.index'))
