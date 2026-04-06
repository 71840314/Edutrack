"""routes/dashboard.py — Dashboard principal (SC-5).

Application locale — pas d'authentification requise.
"""

from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, redirect, render_template, request, url_for

from app.db import get_db
from app.models.eleve import Eleve
from app.routes.auth import login_required
from app.services.algorithmes import (
    bubble_sort_eleves,
    detecter_eleves_en_difficulte,
)

# Blueprint monté à la racine
dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/')

# Noms des jours et mois en français
_JOURS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
_MOIS  = [
    'janvier', 'février', 'mars', 'avril', 'mai', 'juin',
    'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre',
]


def _date_fr_longue():
    """Retourne la date du jour au format long en français.

    Returns:
        str: Exemple — 'Jeudi 26 mars 2026'
    """
    d = datetime.now()
    return f"{_JOURS[d.weekday()]} {d.day} {_MOIS[d.month - 1]} {d.year}"


@dashboard_bp.route('/')
@login_required
def home():
    """Redirige la racine vers /dashboard."""
    return redirect(url_for('dashboard.index'))


@dashboard_bp.route('/dashboard')
@login_required
def index():
    """Page principale du dashboard — affiche le statut de tous les élèves (SC-5).

    Calcule pour chaque élève actif :
        - moyenne générale (_moyenne_cache)
        - nombre de notes total (_nb_notes_cache)
        - dernière note (_derniere_note_cache)
        - tendance mensuelle de la classe (graphique ligne/aire SC-3)

    Returns:
        Response: Rendu du template dashboard/index.html.
    """
    from app.services.stats import get_tendance_mensuelle, get_tendance_par_eleve
    from flask import session

    db = get_db()

    matieres_ids = session.get('matieres_ids', [])
    role         = session.get('role', 'prof')
    is_restricted = role in ('prof', 'adjoint') and matieres_ids

    # ── Élèves actifs ────────────────────────────────────────────────────────
    eleves = Eleve.fetch_all(db, inclure_archives=False)

    for eleve in eleves:
        if is_restricted:
            notes = []
            for mid in matieres_ids:
                notes.extend(eleve.get_notes(db, mid))
            notes.sort(key=lambda n: n.date)
        else:
            notes = eleve.get_notes(db)
        eleve._nb_notes_cache      = len(notes)
        eleve._moyenne_cache       = round(sum(n.valeur for n in notes) / len(notes), 2) if notes else 0.0
        eleve._derniere_note_cache = max(notes, key=lambda n: n.date) if notes else None

    mats_filter = matieres_ids if is_restricted else None
    en_difficulte  = detecter_eleves_en_difficulte(db, eleves, matieres_ids=mats_filter)
    ids_difficulte = {e.id for e in en_difficulte}

    # SC-10 : alertes en premier, puis par nom
    eleves_tries = sorted(
        eleves,
        key=lambda e: (0 if e.id in ids_difficulte else 1, e.nom.lower())
    )

    nb_actifs   = len(eleves)
    nb_archives = db.execute("SELECT COUNT(*) FROM eleves WHERE actif=0").fetchone()[0]
    if is_restricted:
        ph = ','.join('?' * len(matieres_ids))
        nb_notes = db.execute(f"SELECT COUNT(*) FROM notes WHERE id_matiere IN ({ph})", matieres_ids).fetchone()[0]
    else:
        nb_notes = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]

    # ── Tendance mensuelle (filtrée pour prof) ────────────────────────────────
    tendance = get_tendance_mensuelle(db, matieres_ids=mats_filter)

    # ── Courbes individuelles des 2 élèves les plus en difficulté ────────────
    ids_diff_list   = [e.id for e in en_difficulte[:2]]
    tendance_eleves = get_tendance_par_eleve(db, ids_diff_list) if ids_diff_list else {}

    # ── SC-19 : élèves inactifs ───────────────────────────────────────────────
    seuil_inactif = 14
    row_param = db.execute("SELECT valeur FROM parametres WHERE cle='nb_seances_inactif'").fetchone()
    if row_param:
        try:
            seuil_inactif = int(row_param['valeur'])
        except Exception:
            pass

    date_limite = (date.today() - timedelta(days=seuil_inactif)).isoformat()
    eleves_inactifs = [
        e for e in eleves
        if (e._derniere_note_cache is None or str(e._derniere_note_cache.date) < date_limite)
        and e._nb_notes_cache > 0
    ]

    db.close()

    return render_template(
        'dashboard/index.html',
        eleves           = eleves_tries,
        en_difficulte    = en_difficulte,
        ids_difficulte   = ids_difficulte,
        nb_actifs        = nb_actifs,
        nb_archives      = nb_archives,
        nb_notes         = nb_notes,
        date_fr          = _date_fr_longue(),
        tendance         = tendance,
        tendance_eleves  = tendance_eleves,
        eleves_inactifs  = eleves_inactifs,
        seuil_inactif    = seuil_inactif,
        is_restricted    = is_restricted,
    )


@dashboard_bp.route('/alertes/difficulte')
@login_required
def alertes_difficulte():
    from flask import session
    db = get_db()
    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    is_restricted = role in ('prof', 'adjoint') and matieres_ids
    mats_filter   = matieres_ids if is_restricted else None

    eleves = Eleve.fetch_all(db, inclure_archives=False)
    moy_map = {}
    for e in eleves:
        if is_restricted:
            notes = []
            for mid in matieres_ids:
                notes.extend(e.get_notes(db, mid))
        else:
            notes = e.get_notes(db)
        e._nb_notes_cache      = len(notes)
        e._moyenne_cache       = round(sum(n.valeur for n in notes) / len(notes), 2) if notes else 0.0
        e._derniere_note_cache = max(notes, key=lambda n: n.date) if notes else None
        moy_map[e.id]          = e._moyenne_cache
    en_difficulte = detecter_eleves_en_difficulte(db, eleves, matieres_ids=mats_filter)
    for e in en_difficulte:
        e._moyenne_cache = moy_map.get(e.id, 0.0)
    db.close()
    return render_template('dashboard/alertes_difficulte.html', en_difficulte=en_difficulte)


@dashboard_bp.route('/alertes/inactifs')
@login_required
def alertes_inactifs():
    from datetime import date, timedelta
    from flask import session
    db = get_db()
    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    is_restricted = role in ('prof', 'adjoint') and matieres_ids

    eleves = Eleve.fetch_all(db, inclure_archives=False)
    seuil = 14
    row = db.execute("SELECT valeur FROM parametres WHERE cle='nb_seances_inactif'").fetchone()
    if row:
        try:
            seuil = int(row['valeur'])
        except Exception:
            pass
    date_limite = (date.today() - timedelta(days=seuil)).isoformat()
    today = date.today()
    inactifs = []
    for e in eleves:
        if is_restricted:
            notes = []
            for mid in matieres_ids:
                notes.extend(e.get_notes(db, mid))
        else:
            notes = e.get_notes(db)
        e._nb_notes_cache      = len(notes)
        e._derniere_note_cache = max(notes, key=lambda n: n.date) if notes else None
        if e._nb_notes_cache > 0 and (
            e._derniere_note_cache is None or str(e._derniere_note_cache.date) < date_limite
        ):
            if e._derniere_note_cache:
                from datetime import date as ddate
                d = ddate.fromisoformat(str(e._derniere_note_cache.date))
                e._jours_inactif = (today - d).days
            else:
                e._jours_inactif = None
            inactifs.append(e)
    db.close()
    return render_template('dashboard/alertes_inactifs.html', eleves_inactifs=inactifs, seuil_inactif=seuil)


@dashboard_bp.route('/api/recherche')
@login_required
def recherche():
    """Recherche globale d'élèves — retourne JSON pour la barre SC-11."""
    q = request.args.get('q', '').strip().lower()
    if len(q) < 2:
        return jsonify([])
    db = get_db()
    rows = db.execute(
        "SELECT id, prenom, nom, niveau, actif FROM eleves "
        "WHERE (lower(nom) LIKE ? OR lower(prenom) LIKE ? OR lower(niveau) LIKE ?) "
        "ORDER BY actif DESC, nom LIMIT 10",
        (f'%{q}%', f'%{q}%', f'%{q}%')
    ).fetchall()
    db.close()
    return jsonify([{
        'id': r['id'], 'prenom': r['prenom'], 'nom': r['nom'],
        'niveau': r['niveau'], 'actif': bool(r['actif'])
    } for r in rows])
