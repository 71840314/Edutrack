"""routes/eleves.py — Gestion complète des élèves (SC-1)."""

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
    """Liste des élèves avec recherche séquentielle et filtre archives."""
    from flask import session
    db = get_db()
    inclure_archives = request.args.get('archives') == '1'
    terme = request.args.get('q', '').strip()

    role      = session.get('role', 'prof')
    mats_ids  = session.get('matieres_ids', [])

    eleves = Eleve.fetch_all(db, inclure_archives=inclure_archives)

    # filtre : prof ne voit que ses élèves (inscrits dans sa matière)
    if role == 'prof' and mats_ids:
        ids_eleves_autorises = {
            row['id_eleve']
            for mat_id in mats_ids
            for row in db.execute(
                "SELECT id_eleve FROM eleve_matiere WHERE id_matiere=?", (mat_id,)
            ).fetchall()
        }
        eleves = [e for e in eleves if e.id in ids_eleves_autorises]

    # Recherche séquentielle — Technique IB
    if terme:
        eleves = recherche_sequentielle(eleves, terme)

    # Tri par nom — Bubble Sort — Technique IB
    eleves = bubble_sort_eleves(list(eleves), critere='nom')

    # Enrichissement : moyenne cache pour affichage
    for e in eleves:
        e._moyenne_cache = e.get_moyenne(db) or 0.0
        e._nb_notes_cache = len(e.get_notes(db))

    return render_template(
        'eleves/liste.html',
        eleves=eleves,
        terme=terme,
        inclure_archives=inclure_archives,
    )


PERIODES = {
    '1m':  ('Dernier mois',    30),
    '3m':  ('3 derniers mois', 90),
    '6m':  ('6 derniers mois', 180),
    '1a':  ('Cette année',     365),
    'tout': ('Tout', None),
}

@eleves_bp.route('/<int:id>')
def detail(id):
    """Fiche détail d'un élève — notes par matière, moyennes, progression. SC-3."""
    from flask import session
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        abort(404)

    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])

    # filtre période (SC-3 : période sélectionnable)
    periode_key = request.args.get('periode', 'tout')
    if periode_key not in PERIODES:
        periode_key = 'tout'
    _, jours = PERIODES[periode_key]
    date_min = (date.today() - timedelta(days=jours)).isoformat() if jours else None

    matieres = eleve.get_matieres(db)
    # prof ne voit que sa/ses matières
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
            'matiere': m,
            'notes': notes,
            'moyenne': moy,
            'progression': prog,
        })

    # Détection difficulté — toujours sur toutes les notes (non filtrée)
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
    """Formulaire de création d'un élève (GET) et traitement (POST)."""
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
            return render_template('eleves/form.html', eleve=None,
                                   matieres=matieres_all, ids_eleve=set())

        eleve_id = Eleve.save(db, nom, prenom, niveau, email)

        # Associations matières
        for mid in matieres_ids:
            try:
                db.execute(
                    "INSERT OR IGNORE INTO eleve_matiere (id_eleve, id_matiere) VALUES (?, ?)",
                    (eleve_id, int(mid))
                )
                db.commit()
            except Exception:
                pass

        flash(f"{prenom} {nom} a été ajouté(e) avec succès.", "success")
        return redirect(url_for('eleves.detail', id=eleve_id))

    return render_template('eleves/form.html', eleve=None,
                           matieres=matieres_all, ids_eleve=set())


def _eleve_accessible(db, id_eleve, role, mats_ids):
    """Vérifie qu'un prof a accès à cet élève (inscrit dans au moins une de ses matières)."""
    if role != 'prof' or not mats_ids:
        return True
    ph = ','.join('?' * len(mats_ids))
    row = db.execute(
        f"SELECT 1 FROM eleve_matiere WHERE id_eleve=? AND id_matiere IN ({ph})",
        [id_eleve] + list(mats_ids)
    ).fetchone()
    return row is not None


@eleves_bp.route('/<int:id>/modifier', methods=['GET', 'POST'])
def modifier(id):
    """Formulaire de modification d'un élève."""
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
            return render_template('eleves/form.html', eleve=eleve,
                                   matieres=matieres_all, ids_eleve=ids_eleve)

        Eleve.update(db, id, nom, prenom, niveau, email)

        # Réinitialisation partielle : un prof ne touche qu'aux matières qui lui appartiennent,
        # afin de ne pas supprimer les associations avec d'autres matières/profs.
        if role == 'admin' or not mats_ids:
            db.execute("DELETE FROM eleve_matiere WHERE id_eleve = ?", (id,))
        else:
            ph = ','.join('?' * len(mats_ids))
            db.execute(
                f"DELETE FROM eleve_matiere WHERE id_eleve=? AND id_matiere IN ({ph})",
                [id] + list(mats_ids)
            )
        db.commit()
        for mid in matieres_ids:
            try:
                db.execute(
                    "INSERT OR IGNORE INTO eleve_matiere (id_eleve, id_matiere) VALUES (?, ?)",
                    (id, int(mid))
                )
                db.commit()
            except Exception:
                pass

        flash(f"Profil de {prenom} {nom} mis à jour.", "success")
        return redirect(url_for('eleves.detail', id=id))

    return render_template('eleves/form.html', eleve=eleve,
                           matieres=matieres_all, ids_eleve=ids_eleve)


@eleves_bp.route('/<int:id>/matieres')
def matieres_json(id):
    """Retourne les matières d'un élève au format JSON (utilisé par charts.js)."""
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if not eleve:
        return jsonify([]), 404
    result = [m.to_dict() for m in eleve.get_matieres(db)]
    return jsonify(result)


@eleves_bp.route('/<int:id>/archiver', methods=['POST'])
def archiver(id):
    """Archive un élève (actif → 0) sans le supprimer définitivement."""
    from flask import session
    db = get_db()
    role     = session.get('role', 'prof')
    mats_ids = session.get('matieres_ids', [])
    if not _eleve_accessible(db, id, role, mats_ids):
        abort(403)
    eleve = Eleve.fetch_by_id(db, id)
    if eleve:
        eleve.archiver(db)
        flash(f"{eleve.prenom} {eleve.nom} a été archivé(e).", "info")
    return redirect(url_for('eleves.liste'))


@eleves_bp.route('/<int:id>/supprimer', methods=['POST'])
def supprimer(id):
    """Supprime définitivement un élève archivé et toutes ses notes."""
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
    """Réactive un élève archivé."""
    db = get_db()
    eleve = Eleve.fetch_by_id(db, id)
    if eleve:
        eleve.reactiver(db)
        flash(f"{eleve.prenom} {eleve.nom} a été réactivé(e).", "success")
    return redirect(url_for('eleves.detail', id=id))
