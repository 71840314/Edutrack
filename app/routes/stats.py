"""routes/stats.py — Statistiques globales de la classe."""

from flask import Blueprint, render_template
from app.db import get_db
from app.models.eleve import Eleve
from app.services.algorithmes import bubble_sort_eleves

stats_bp = Blueprint('stats', __name__, url_prefix='/stats')


@stats_bp.before_request
def require_login():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))


@stats_bp.route('/')
def index():
    from flask import session
    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])

    db = get_db()
    eleves = Eleve.fetch_all(db, inclure_archives=False)

    all_matieres = db.execute("SELECT id, nom, couleur FROM matieres").fetchall()
    if role in ('prof', 'adjoint') and mats_ids:
        matieres_rows = [m for m in all_matieres if m['id'] in mats_ids]
    else:
        matieres_rows = list(all_matieres)

    # 2 requêtes GROUP BY au lieu de 2 par matière
    if role in ('prof', 'adjoint') and mats_ids:
        ph = ','.join(['%s'] * len(mats_ids))
        note_stats_rows = db.execute(f"""
            SELECT n.id_matiere, COUNT(*) AS nb_notes, AVG(n.valeur) AS moyenne
            FROM notes n JOIN eleves e ON e.id=n.id_eleve
            WHERE n.id_matiere IN ({ph}) AND e.actif=1 AND n.validee=1
            GROUP BY n.id_matiere
        """, mats_ids).fetchall()
        eleve_count_rows = db.execute(f"""
            SELECT id_matiere, COUNT(DISTINCT id_eleve) AS nb_eleves
            FROM eleve_matiere WHERE id_matiere IN ({ph})
            GROUP BY id_matiere
        """, mats_ids).fetchall()
    else:
        note_stats_rows = db.execute("""
            SELECT n.id_matiere, COUNT(*) AS nb_notes, AVG(n.valeur) AS moyenne
            FROM notes n JOIN eleves e ON e.id=n.id_eleve
            WHERE e.actif=1 AND n.validee=1
            GROUP BY n.id_matiere
        """).fetchall()
        eleve_count_rows = db.execute("""
            SELECT id_matiere, COUNT(DISTINCT id_eleve) AS nb_eleves
            FROM eleve_matiere GROUP BY id_matiere
        """).fetchall()

    note_stats_map  = {r['id_matiere']: r for r in note_stats_rows}
    eleve_count_map = {r['id_matiere']: r['nb_eleves'] for r in eleve_count_rows}

    stats_matieres = {}
    for m in matieres_rows:
        ns = note_stats_map.get(m['id'])
        stats_matieres[m['nom']] = {
            'couleur':   m['couleur'],
            'nb_notes':  int(ns['nb_notes']) if ns else 0,
            'nb_eleves': eleve_count_map.get(m['id'], 0),
            'moyenne':   round(float(ns['moyenne']), 1) if ns and ns['moyenne'] else None,
        }

    all_notes = db.execute(
        "SELECT id_eleve, id_matiere, valeur FROM notes n "
        "JOIN eleves e ON e.id=n.id_eleve WHERE e.actif=1"
    ).fetchall()

    notes_map = {}
    for row in all_notes:
        eid, mid, val = row['id_eleve'], row['id_matiere'], row['valeur']
        notes_map.setdefault(eid, {}).setdefault(mid, []).append(val)

    for e in eleves:
        e_notes = notes_map.get(e.id, {})
        all_vals = [v for vals in e_notes.values() for v in vals]
        e._moyenne_cache  = round(sum(all_vals) / len(all_vals), 2) if all_vals else 0.0
        e._nb_notes_cache = len(all_vals)
        e._moy_par_matiere = {}
        for m in matieres_rows:
            vals = e_notes.get(m['id'], [])
            e._moy_par_matiere[m['nom']] = round(sum(vals) / len(vals), 2) if vals else None

    eleves_tri = bubble_sort_eleves(list(eleves), critere='moyenne', ordre='desc')

    nb_notes_total = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    row = db.execute(
        "SELECT AVG(n.valeur) FROM notes n JOIN eleves e ON e.id=n.id_eleve WHERE e.actif=1"
    ).fetchone()
    moy_generale = round(row[0], 1) if row[0] is not None else 0.0

    return render_template(
        'stats/index.html',
        eleves=eleves_tri,
        stats_matieres=stats_matieres,
        matieres_noms=[m['nom'] for m in matieres_rows],
        nb_notes_total=nb_notes_total,
        moy_generale=moy_generale,
        nb_eleves=len(eleves),
    )
