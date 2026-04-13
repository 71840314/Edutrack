"""routes/dashboard.py — Dashboard principal."""

from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, redirect, render_template, request, url_for

from app.db import get_db
from app.models.eleve import Eleve
from app.models.note import Note
from app.routes.auth import login_required
from app.services.algorithmes import (
    bubble_sort_eleves,
    detecter_eleves_en_difficulte,
)

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/')

_JOURS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
_MOIS  = [
    'janvier', 'février', 'mars', 'avril', 'mai', 'juin',
    'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre',
]


def _date_fr_longue():
    d = datetime.now()
    return f"{_JOURS[d.weekday()]} {d.day} {_MOIS[d.month - 1]} {d.year}"


class _LastNote:
    """Tiny wrapper pour les templates qui accèdent à .date et .valeur."""
    def __init__(self, date, valeur):
        self.date = date
        self.valeur = valeur


def _fetch_eleves_avec_stats(db, matieres_ids=None):
    """Charge tous les élèves actifs avec stats agrégées en une seule requête."""
    mat_filter = ''
    params_agg  = []
    params_last = []
    if matieres_ids:
        ph = ','.join(['%s'] * len(matieres_ids))
        mat_filter  = f"AND id_matiere IN ({ph})"
        params_agg  = list(matieres_ids)
        params_last = list(matieres_ids)

    sql = f"""
        WITH agg AS (
            SELECT id_eleve,
                   COUNT(*)    AS nb_notes,
                   AVG(valeur) AS moyenne
            FROM notes
            WHERE validee=1 {mat_filter}
            GROUP BY id_eleve
        ),
        latest AS (
            SELECT DISTINCT ON (id_eleve) id_eleve, date, valeur
            FROM notes
            WHERE validee=1 {mat_filter}
            ORDER BY id_eleve, date DESC
        )
        SELECT e.id, e.nom, e.prenom, e.niveau, e.email_parent, e.actif,
               COALESCE(agg.nb_notes, 0)  AS nb_notes,
               agg.moyenne,
               latest.date   AS derniere_date,
               latest.valeur AS derniere_valeur
        FROM eleves e
        LEFT JOIN agg    ON agg.id_eleve    = e.id
        LEFT JOIN latest ON latest.id_eleve = e.id
        WHERE e.actif = 1
        ORDER BY e.nom, e.prenom
    """
    rows = db.execute(sql, params_agg + params_last).fetchall()

    eleves = []
    for r in rows:
        e = Eleve(r['id'], r['nom'], r['prenom'], r['niveau'], r['email_parent'], r['actif'])
        e._nb_notes_cache      = int(r['nb_notes'])
        e._moyenne_cache       = round(float(r['moyenne']), 2) if r['moyenne'] else 0.0
        e._derniere_note_cache = _LastNote(r['derniere_date'], r['derniere_valeur']) if r['derniere_date'] else None
        eleves.append(e)
    return eleves


@dashboard_bp.route('/')
@login_required
def home():
    return redirect(url_for('dashboard.index'))


@dashboard_bp.route('/dashboard')
@login_required
def index():
    from app.services.stats import get_tendance_mensuelle, get_tendance_par_eleve
    from flask import session

    db = get_db()

    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    is_restricted = role in ('prof', 'adjoint') and bool(matieres_ids)

    mats_filter = matieres_ids if is_restricted else None
    eleves      = _fetch_eleves_avec_stats(db, mats_filter)

    # notes récentes en une requête pour la détection
    notes_map     = Note.fetch_recentes_all(db, n=4, matieres_ids=mats_filter)
    en_difficulte = detecter_eleves_en_difficulte(db, eleves, matieres_ids=mats_filter, notes_map=notes_map)
    ids_difficulte = {e.id for e in en_difficulte}

    eleves_tries = sorted(
        eleves,
        key=lambda e: (0 if e.id in ids_difficulte else 1, e.nom.lower())
    )

    nb_actifs   = len(eleves)
    nb_archives = db.execute("SELECT COUNT(*) FROM eleves WHERE actif=0").fetchone()[0]
    if is_restricted:
        ph = ','.join(['%s'] * len(matieres_ids))
        nb_notes = db.execute(f"SELECT COUNT(*) FROM notes WHERE id_matiere IN ({ph})", matieres_ids).fetchone()[0]
    else:
        nb_notes = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]

    tendance = get_tendance_mensuelle(db, matieres_ids=mats_filter)

    ids_diff_list   = [e.id for e in en_difficulte[:2]]
    tendance_eleves = get_tendance_par_eleve(db, ids_diff_list) if ids_diff_list else {}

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
    is_restricted = role in ('prof', 'adjoint') and bool(matieres_ids)
    mats_filter   = matieres_ids if is_restricted else None

    eleves    = _fetch_eleves_avec_stats(db, mats_filter)
    notes_map = Note.fetch_recentes_all(db, n=4, matieres_ids=mats_filter)
    en_difficulte = detecter_eleves_en_difficulte(db, eleves, matieres_ids=mats_filter, notes_map=notes_map)
    moy_map = {e.id: e._moyenne_cache for e in eleves}
    for e in en_difficulte:
        e._moyenne_cache = moy_map.get(e.id, 0.0)
    return render_template('dashboard/alertes_difficulte.html', en_difficulte=en_difficulte)


@dashboard_bp.route('/alertes/inactifs')
@login_required
def alertes_inactifs():
    from flask import session
    db = get_db()
    matieres_ids  = session.get('matieres_ids', [])
    role          = session.get('role', 'prof')
    is_restricted = role in ('prof', 'adjoint') and bool(matieres_ids)
    mats_filter   = matieres_ids if is_restricted else None

    eleves = _fetch_eleves_avec_stats(db, mats_filter)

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
        if e._nb_notes_cache > 0 and (
            e._derniere_note_cache is None or str(e._derniere_note_cache.date) < date_limite
        ):
            if e._derniere_note_cache:
                d = date.fromisoformat(str(e._derniere_note_cache.date))
                e._jours_inactif = (today - d).days
            else:
                e._jours_inactif = None
            inactifs.append(e)
    return render_template('dashboard/alertes_inactifs.html', eleves_inactifs=inactifs, seuil_inactif=seuil)


@dashboard_bp.route('/api/recherche')
@login_required
def recherche():
    q = request.args.get('q', '').strip().lower()
    if len(q) < 2:
        return jsonify([])
    db = get_db()
    rows = db.execute(
        "SELECT id, prenom, nom, niveau, actif FROM eleves "
        "WHERE (LOWER(nom) LIKE %s OR LOWER(prenom) LIKE %s OR LOWER(niveau) LIKE %s) "
        "ORDER BY actif DESC, nom LIMIT 10",
        (f'%{q}%', f'%{q}%', f'%{q}%')
    ).fetchall()
    return jsonify([{
        'id': r['id'], 'prenom': r['prenom'], 'nom': r['nom'],
        'niveau': r['niveau'], 'actif': bool(r['actif'])
    } for r in rows])
