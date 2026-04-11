"""app/__init__.py — Factory Flask EduTrack."""

import os
from flask import Flask


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get('SECRET_KEY', 'edutrack-local-x-2024')

    from flask_wtf.csrf import CSRFProtect
    CSRFProtect(app)

    with app.app_context():
        from app.db import init_db, migrate_db, seed_db, seed_profs
        init_db()
        migrate_db()
        seed_db()
        seed_profs()

    from app.routes.auth       import auth_bp
    from app.routes.admin      import admin_bp
    from app.routes.dashboard  import dashboard_bp
    from app.routes.eleves     import eleves_bp
    from app.routes.notes      import notes_bp
    from app.routes.bulletins  import bulletins_bp
    from app.routes.sauvegarde import sauvegarde_bp
    from app.routes.stats      import stats_bp
    from app.routes.aide       import aide_bp
    from app.routes.parametres import parametres_bp
    from app.routes.matieres   import matieres_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(eleves_bp)
    app.register_blueprint(notes_bp)
    app.register_blueprint(bulletins_bp)
    app.register_blueprint(sauvegarde_bp)
    app.register_blueprint(stats_bp)
    app.register_blueprint(aide_bp)
    app.register_blueprint(parametres_bp)
    app.register_blueprint(matieres_bp)

    @app.template_filter('date_fr')
    def date_fr_filter(date_str):
        from datetime import datetime
        mois = ['jan.','fév.','mar.','avr.','mai','juin','juil.','août','sep.','oct.','nov.','déc.']
        for fmt in ('%Y-%m-%d', '%d/%m/%Y'):
            try:
                d = datetime.strptime(str(date_str), fmt)
                return f"{d.day} {mois[d.month-1]} {d.year}"
            except ValueError:
                continue
        return str(date_str)

    @app.context_processor
    def inject_globals():
        from flask import session
        from app.db import get_db
        from app.models.eleve import Eleve
        from app.services.algorithmes import detecter_eleves_en_difficulte
        db      = get_db()
        eleves  = Eleve.fetch_all(db)
        uid     = session.get('user_id')
        role    = session.get('role', 'prof')
        mats    = session.get('matieres_ids', [])
        mats_filter = mats if role in ('prof', 'adjoint') and mats else None
        alertes = detecter_eleves_en_difficulte(db, eleves, matieres_ids=mats_filter)
        nb_notes_attente = 0
        if uid and role in ('prof', 'admin'):
            if role == 'admin':
                nb_notes_attente = db.execute(
                    "SELECT COUNT(*) FROM notes WHERE validee=0"
                ).fetchone()[0]
            else:
                nb_notes_attente = db.execute(
                    "SELECT COUNT(*) FROM notes n "
                    "JOIN user_matiere um ON um.id_matiere=n.id_matiere AND um.id_user=? "
                    "WHERE n.validee=0",
                    (uid,)
                ).fetchone()[0]

        db.close()
        matieres_noms = session.get('matieres_noms', [])
        return {
            'nb_alertes':           len(alertes),
            'nb_notes_attente':     nb_notes_attente,
            'current_role':         role,
            'current_matieres_ids': session.get('matieres_ids', []),
            'current_matiere_nom':  ', '.join(matieres_noms) if matieres_noms else None,
            'current_nom_affiche':  session.get('nom_affiche', 'M. X'),
        }

    @app.route('/debug/stats')
    def debug_stats():
        from flask import jsonify
        from app.db import get_db
        from app.models.eleve import Eleve
        from app.services.algorithmes import detecter_eleves_en_difficulte
        db = get_db()
        eleves = Eleve.fetch_all(db)
        diff = detecter_eleves_en_difficulte(db, eleves)
        result = {
            'nb_eleves':   db.execute("SELECT COUNT(*) FROM eleves WHERE actif=1").fetchone()[0],
            'nb_notes':    db.execute("SELECT COUNT(*) FROM notes").fetchone()[0],
            'nb_matieres': db.execute("SELECT COUNT(*) FROM matieres").fetchone()[0],
            'alertes':     [f"{e.prenom} {e.nom}" for e in diff],
        }
        db.close()
        return jsonify(result)

    return app
