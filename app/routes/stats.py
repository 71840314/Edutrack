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

    # stats par matière — tableaux associatifs Python (technique IB)
    all_matieres = db.execute("SELECT id, nom, couleur FROM matieres").fetchall()
    if role in ('prof', 'adjoint') and mats_ids:
        matieres_rows = [m for m in all_matieres if m['id'] in mats_ids]
    else:
        matieres_rows = list(all_matieres)
    stats_matieres = {}
    for m in matieres_rows:
        notes_rows = db.execute(
            "SELECT n.valeur FROM notes n JOIN eleves e ON e.id=n.id_eleve "
            "WHERE n.id_matiere=? AND e.actif=1", (m['id'],)
        ).fetchall()
        valeurs = [r['valeur'] for r in notes_rows]
        nb_eleves_mat = db.execute(
            "SELECT COUNT(DISTINCT id_eleve) FROM eleve_matiere WHERE id_matiere=?",
            (m['id'],)
        ).fetchone()[0]
        stats_matieres[m['nom']] = {
            'couleur':   m['couleur'],
            'nb_notes':  len(valeurs),
            'nb_eleves': nb_eleves_mat,
            'moyenne':   round(sum(valeurs) / len(valeurs), 1) if valeurs else None,
        }

    # batch query : toutes les notes actives en une seule requête
    all_notes = db.execute(
        "SELECT id_eleve, id_matiere, valeur FROM notes n "
        "JOIN eleves e ON e.id=n.id_eleve WHERE e.actif=1"
    ).fetchall()

    # agrégation en Python — dict[id_eleve][id_matiere] = [valeurs]
    notes_map = {}
    for row in all_notes:
        eid, mid, val = row['id_eleve'], row['id_matiere'], row['valeur']
        notes_map.setdefault(eid, {}).setdefault(mid, []).append(val)

    mat_id_to_nom = {m['id']: m['nom'] for m in matieres_rows}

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

    # totaux — AVG SQL, pas de boucle Python
    nb_notes_total = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    row = db.execute(
        "SELECT AVG(n.valeur) FROM notes n JOIN eleves e ON e.id=n.id_eleve WHERE e.actif=1"
    ).fetchone()
    moy_generale = round(row[0], 1) if row[0] is not None else 0.0

    db.close()
    return render_template(
        'stats/index.html',
        eleves=eleves_tri,
        stats_matieres=stats_matieres,
        matieres_noms=[m['nom'] for m in matieres_rows],
        nb_notes_total=nb_notes_total,
        moy_generale=moy_generale,
        nb_eleves=len(eleves),
    )
