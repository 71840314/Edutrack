from datetime import date, timedelta

from flask import (
    Blueprint, abort, flash, jsonify, redirect,
    render_template, request, url_for,
)

from app.db import get_db
from app.models.eleve import Eleve
from app.models.matiere import Matiere
from app.routes.auth import login_required
from app.services.algorithmes import (
    bubble_sort_eleves,
    calculer_progression,
    detecter_eleves_en_difficulte,
    recherche_sequentielle,
)

eleves_bp = Blueprint('eleves', __name__, url_prefix='/eleves')


@eleves_bp.before_request
def require_login():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))


@eleves_bp.route('/')
def liste():
    from flask import session
    from app.cache import cache, _gv

    inclure_archives = request.args.get('archives') == '1'
    terme  = request.args.get('q', '').strip()
    tri    = request.args.get('tri', 'nom')
    ordre  = request.args.get('ordre', 'asc')
    if tri not in ('nom', 'prenom', 'niveau', 'moyenne', 'nb_notes'):
        tri = 'nom'
    if ordre not in ('asc', 'desc'):
        ordre = 'asc'

    uid      = session.get('user_id')
    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])

    params = f"{inclure_archives}-{terme}-{tri}-{ordre}-{','.join(str(m) for m in mats_ids)}"
    ck  = f'_el_{uid}_{_gv()}_{params}'
    bak = f'_el_{uid}_{params}_bak'
    cached = cache.get(ck)
    if cached is not None:
        return render_template('eleves/liste.html', **cached)

    try:
        db = get_db()

        if role in ('prof', 'adjoint') and mats_ids:
            ph = ','.join(['%s'] * len(mats_ids))
            actif_cond = "" if inclure_archives else "AND e.actif=1"
            rows = db.execute(f"""
                SELECT DISTINCT e.id, e.nom, e.prenom, e.niveau, e.email_parent, e.actif,
                       COALESCE(agg.nb_notes, 0) AS nb_notes,
                       agg.moyenne
                FROM eleves e
                JOIN eleve_matiere em ON em.id_eleve=e.id AND em.id_matiere IN ({ph})
                LEFT JOIN (
                    SELECT id_eleve, COUNT(*) AS nb_notes, AVG(valeur) AS moyenne
                    FROM notes WHERE validee=1 GROUP BY id_eleve
                ) agg ON agg.id_eleve=e.id
                WHERE 1=1 {actif_cond}
                ORDER BY e.nom, e.prenom
            """, mats_ids).fetchall()
        else:
            actif_cond = "" if inclure_archives else "WHERE e.actif=1"
            rows = db.execute(f"""
                SELECT e.id, e.nom, e.prenom, e.niveau, e.email_parent, e.actif,
                       COALESCE(agg.nb_notes, 0) AS nb_notes,
                       agg.moyenne
                FROM eleves e
                LEFT JOIN (
                    SELECT id_eleve, COUNT(*) AS nb_notes, AVG(valeur) AS moyenne
                    FROM notes WHERE validee=1 GROUP BY id_eleve
                ) agg ON agg.id_eleve=e.id
                {actif_cond}
                ORDER BY e.nom, e.prenom
            """).fetchall()

        eleves = []
        for r in rows:
            e = Eleve(r['id'], r['nom'], r['prenom'], r['niveau'], r['email_parent'], r['actif'])
            e._nb_notes_cache = int(r['nb_notes'])
            e._moyenne_cache  = round(float(r['moyenne']), 2) if r['moyenne'] else 0.0
            eleves.append(e)

        if terme:
            eleves = recherche_sequentielle(eleves, terme)

        eleves = bubble_sort_eleves(list(eleves), critere=tri, ordre=ordre)

        ctx = dict(eleves=eleves, terme=terme, inclure_archives=inclure_archives, tri=tri, ordre=ordre)
        cache.set(ck, ctx, timeout=300)
        cache.set(bak, ctx, timeout=7200)

    except Exception:
        ctx = cache.get(bak)
        if ctx is None:
            raise

    return render_template('eleves/liste.html', **ctx)


PERIODES = {
    '1m':  ('Dernier mois',    30),
    '3m':  ('3 derniers mois', 90),
    '6m':  ('6 derniers mois', 180),
    '1a':  ('Cette année',     365),
    'tout': ('Tout', None),
}


@eleves_bp.route('/<int:id>')
def detail(id):
    from flask import session
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        abort(404)

    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])

    periode_key = request.args.get('periode', 'tout')
    if periode_key not in PERIODES:
        periode_key = 'tout'
    _, jours = PERIODES[periode_key]
    date_min = (date.today() - timedelta(days=jours)).isoformat() if jours else None

    matieres = eleve.get_matieres(db)
    if role == 'prof' and mats_ids:
        matieres = [m for m in matieres if m.id in mats_ids]

    notes_par_matiere = []

    for m in matieres:
        notes = eleve.get_notes(db, m.id)
        if date_min:
            notes = [n for n in notes if str(n.date) >= date_min]
        valeurs = [n.valeur for n in notes]
        moy = round(sum(valeurs) / len(valeurs), 1) if valeurs else None
        if len(valeurs) >= 2:
            prog = calculer_progression(valeurs)
        else:
            prog = {'direction': 'stable', 'fiable': False, 'pente': 0.0, 'amplitude': 0.0}

        notes_par_matiere.append({
            'matiere': m, 'notes': notes, 'moyenne': moy, 'progression': prog,
        })

    diff_list = detecter_eleves_en_difficulte(db, [eleve])
    eleve_diff = diff_list[0] if diff_list else None

    return render_template(
        'eleves/detail.html',
        eleve=eleve,
        notes_par_matiere=notes_par_matiere,
        eleve_diff=eleve_diff,
        periode_key=periode_key,
        periodes=PERIODES,
    )


@eleves_bp.route('/nouveau', methods=['GET', 'POST'])
def nouveau():
    db = get_db()
    matieres_all = Matiere.fetch_all(db)

    if request.method == 'POST':
        nom          = request.form.get('nom', '').strip()
        prenom       = request.form.get('prenom', '').strip()
        niveau       = request.form.get('niveau', '').strip()
        email        = request.form.get('email_parent', '').strip()
        matieres_ids = request.form.getlist('matieres')

        if not nom or not prenom or not niveau:
            flash("Nom, prénom et niveau sont obligatoires.", "danger")
            return render_template('eleves/form.html', eleve=None, matieres=matieres_all, ids_eleve=set())

        eleve_id = Eleve.save(db, nom, prenom, niveau, email)

        for mid in matieres_ids:
            try:
                db.execute(
                    "INSERT INTO eleve_matiere (id_eleve, id_matiere) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (eleve_id, int(mid))
                )
                db.commit()
            except Exception:
                pass

        from app.cache import bust; bust()
        flash(f"{prenom} {nom} a été ajouté(e) avec succès.", "success")
        return redirect(url_for('eleves.detail', id=eleve_id))

    return render_template('eleves/form.html', eleve=None, matieres=matieres_all, ids_eleve=set())


def _eleve_accessible(db, id_eleve, role, mats_ids):
    if role != 'prof' or not mats_ids:
        return True
    ph = ','.join(['%s'] * len(mats_ids))
    row = db.execute(
        f"SELECT 1 FROM eleve_matiere WHERE id_eleve=%s AND id_matiere IN ({ph})",
        [id_eleve] + list(mats_ids)
    ).fetchone()
    return row is not None


@eleves_bp.route('/<int:id>/modifier', methods=['GET', 'POST'])
def modifier(id):
    from flask import session
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        abort(404)

    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])
    if not _eleve_accessible(db, id, role, mats_ids):
        abort(403)

    matieres_all   = Matiere.fetch_all(db)
    matieres_eleve = eleve.get_matieres(db)
    ids_eleve      = {m.id for m in matieres_eleve}

    if request.method == 'POST':
        nom          = request.form.get('nom', '').strip()
        prenom       = request.form.get('prenom', '').strip()
        niveau       = request.form.get('niveau', '').strip()
        email        = request.form.get('email_parent', '').strip()
        matieres_ids = request.form.getlist('matieres')

        if not nom or not prenom or not niveau:
            flash("Nom, prénom et niveau sont obligatoires.", "danger")
            return render_template('eleves/form.html', eleve=eleve, matieres=matieres_all, ids_eleve=ids_eleve)

        Eleve.update(db, id, nom, prenom, niveau, email)

        if role == 'admin' or not mats_ids:
            db.execute("DELETE FROM eleve_matiere WHERE id_eleve = %s", (id,))
        else:
            ph = ','.join(['%s'] * len(mats_ids))
            db.execute(
                f"DELETE FROM eleve_matiere WHERE id_eleve=%s AND id_matiere IN ({ph})",
                [id] + list(mats_ids)
            )
        db.commit()
        for mid in matieres_ids:
            try:
                db.execute(
                    "INSERT INTO eleve_matiere (id_eleve, id_matiere) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (id, int(mid))
                )
                db.commit()
            except Exception:
                pass

        from app.cache import bust; bust()
        flash(f"Profil de {prenom} {nom} mis à jour.", "success")
        return redirect(url_for('eleves.detail', id=id))

    return render_template('eleves/form.html', eleve=eleve, matieres=matieres_all, ids_eleve=ids_eleve)


@eleves_bp.route('/<int:id>/matieres')
def matieres_json(id):
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        return jsonify([]), 404
    result = [m.to_dict() for m in eleve.get_matieres(db)]
    return jsonify(result)


@eleves_bp.route('/<int:id>/archiver', methods=['POST'])
def archiver(id):
    from flask import session
    db = get_db()
    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])
    if not _eleve_accessible(db, id, role, mats_ids):
        abort(403)
    eleve = Eleve.fetch_by_id(db, id)
    if eleve:
        eleve.archiver(db)
        from app.cache import bust; bust()
        flash(f"{eleve.prenom} {eleve.nom} a été archivé(e).", "info")
    return redirect(url_for('eleves.liste'))


@eleves_bp.route('/<int:id>/supprimer', methods=['POST'])
def supprimer(id):
    from flask import session
    db = get_db()
    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])
    if not _eleve_accessible(db, id, role, mats_ids):
        abort(403)
    eleve = Eleve.fetch_by_id(db, id)
    if eleve and not eleve.actif:
        nom = f"{eleve.prenom} {eleve.nom}"
        Eleve.delete(db, id)
        flash(f"{nom} a été supprimé(e) définitivement.", "info")
    return redirect(url_for('eleves.liste', archives='1'))


@eleves_bp.route('/<int:id>/reactiver', methods=['POST'])
def reactiver(id):
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if eleve:
        eleve.reactiver(db)
        from app.cache import bust; bust()
        flash(f"{eleve.prenom} {eleve.nom} a été réactivé(e).", "success")
    return redirect(url_for('eleves.detail', id=id))
