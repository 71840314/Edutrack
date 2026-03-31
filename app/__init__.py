"""app/__init__.py — Factory de l'application Flask EduTrack.

Application locale mono-utilisateur (M. Koffi).
Pas d'authentification requise — l'app tourne uniquement sur 127.0.0.1.
"""

import os
from flask import Flask


def create_app():
    """Crée et configure l'application Flask EduTrack.

    Initialise la BDD, enregistre tous les blueprints et ajoute
    les filtres Jinja2 utiles.

    Returns:
        Flask: Instance configurée de l'application.
    """
    app = Flask(__name__)
    # Clé secrète pour les sessions Flask (messages flash, CSRF)
    app.secret_key = os.environ.get('SECRET_KEY', 'edutrack-local-x-2024')

    # ── CSRF (formulaires) ───────────────────────────────────────────────────
    from flask_wtf.csrf import CSRFProtect
    CSRFProtect(app)

    # ── Initialisation de la BDD au démarrage ────────────────────────────────
    with app.app_context():
        from app.db import init_db, seed_db
        init_db()
        seed_db()

    # ── Enregistrement des blueprints ────────────────────────────────────────
    from app.routes.auth       import auth_bp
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
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(eleves_bp)
    app.register_blueprint(notes_bp)
    app.register_blueprint(bulletins_bp)
    app.register_blueprint(sauvegarde_bp)
    app.register_blueprint(stats_bp)
    app.register_blueprint(aide_bp)
    app.register_blueprint(parametres_bp)
    app.register_blueprint(matieres_bp)

    # filtre date FR — gère YYYY-MM-DD et DD/MM/YYYY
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

    # ── Context processor : alertes injectées dans tous les templates ────────
    @app.context_processor
    def inject_alertes():
        """Injecte nb_alertes dans le contexte de chaque template.

        Returns:
            dict: {'nb_alertes': int}
        """
        from app.db import get_db
        from app.models.eleve import Eleve
        from app.services.algorithmes import detecter_eleves_en_difficulte
        db      = get_db()
        eleves  = Eleve.fetch_all(db)
        alertes = detecter_eleves_en_difficulte(db, eleves)
        db.close()
        return {'nb_alertes': len(alertes)}

    # debug endpoint — vérification rapide après seed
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
