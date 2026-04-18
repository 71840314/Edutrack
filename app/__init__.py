import os
from flask import Flask


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get('SECRET_KEY', 'edutrack-local-x-2024')

    from flask_wtf.csrf import CSRFProtect
    CSRFProtect(app)

    from app.cache import cache
    cache_dir = os.path.join(os.path.dirname(__file__), '..', 'flask_cache')
    os.makedirs(cache_dir, exist_ok=True)
    cache.init_app(app, config={
        'CACHE_TYPE':            'FileSystemCache',
        'CACHE_DIR':             cache_dir,
        'CACHE_DEFAULT_TIMEOUT': 300,
        'CACHE_THRESHOLD':       2000,
    })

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

    @app.teardown_appcontext
    def close_db(exception=None):
        from app.db import release_db
        release_db(exception)

    @app.context_processor
    def inject_globals():
        from flask import session
        from app.cache import cache

        uid  = session.get('user_id')
        role = session.get('role', 'prof')
        mats = session.get('matieres_ids', [])
        matieres_noms = session.get('matieres_noms', [])

        base = {
            'current_role':         role,
            'current_matieres_ids': mats,
            'current_matiere_nom':  ', '.join(matieres_noms) if matieres_noms else None,
            'current_nom_affiche':  session.get('nom_affiche', 'M. X'),
            'current_username':     session.get('username', ''),
        }

        if not uid:
            return {**base, 'nb_alertes': 0, 'nb_notes_attente': 0}

        # clé sans version — TTL court, jamais busted, toujours dispo
        ck = f'_sb_{uid}'
        hit = cache.get(ck)
        if hit is not None:
            return {**base, **hit}

        try:
            from app.db import get_db
            db = get_db()

            row_s = db.execute("SELECT valeur FROM parametres WHERE cle='seuil_difficulte'").fetchone()
            seuil = float(row_s['valeur']) if row_s else 10.0

            if role in ('prof', 'adjoint') and mats:
                ph = ','.join(['%s'] * len(mats))
                nb_alertes = db.execute(f"""
                    SELECT COUNT(*) FROM (
                        SELECT id_eleve FROM (
                            SELECT id_eleve, valeur,
                                   ROW_NUMBER() OVER (PARTITION BY id_eleve ORDER BY date DESC) AS rn
                            FROM notes WHERE validee=1 AND id_matiere IN ({ph})
                        ) r WHERE rn <= 4
                        GROUP BY id_eleve HAVING AVG(valeur) < %s
                    ) sub
                """, (*mats, seuil)).fetchone()[0]
            else:
                nb_alertes = db.execute("""
                    SELECT COUNT(*) FROM (
                        SELECT id_eleve FROM (
                            SELECT id_eleve, valeur,
                                   ROW_NUMBER() OVER (PARTITION BY id_eleve ORDER BY date DESC) AS rn
                            FROM notes WHERE validee=1
                        ) r WHERE rn <= 4
                        GROUP BY id_eleve HAVING AVG(valeur) < %s
                    ) sub
                """, (seuil,)).fetchone()[0]

            if role == 'admin':
                nb_notes_attente = db.execute(
                    "SELECT COUNT(*) FROM notes WHERE validee=0"
                ).fetchone()[0]
            elif role == 'prof':
                nb_notes_attente = db.execute(
                    "SELECT COUNT(*) FROM notes n "
                    "JOIN user_matiere um ON um.id_matiere=n.id_matiere AND um.id_user=%s "
                    "WHERE n.validee=0", (uid,)
                ).fetchone()[0]
            else:
                nb_notes_attente = 0

            computed = {'nb_alertes': nb_alertes, 'nb_notes_attente': nb_notes_attente}
            cache.set(ck, computed, timeout=90)

        except Exception:
            computed = {'nb_alertes': 0, 'nb_notes_attente': 0}

        return {**base, **computed}

    return app
