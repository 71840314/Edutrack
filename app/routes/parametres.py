"""routes/parametres.py — Configuration des seuils (SC-9)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.db import get_db

parametres_bp = Blueprint('parametres', __name__, url_prefix='/parametres')


@parametres_bp.before_request
def require_admin():
    from flask import session, redirect, url_for, flash
    if 'user_id' not in session:
        flash("Connexion requise.", "warning")
        return redirect(url_for('auth.login'))
    if session.get('role') != 'admin':
        flash("Accès réservé à l'administrateur.", "danger")
        return redirect(url_for('dashboard.index'))


@parametres_bp.route('/', methods=['GET', 'POST'])
def index():
    """Page de configuration des paramètres."""
    db = get_db()
    if request.method == 'POST':
        seuil   = request.form.get('seuil_difficulte', '10.0')
        inactif = request.form.get('nb_seances_inactif', '14')
        try:
            s = float(seuil)
            assert 0 < s <= 20
            db.execute("UPDATE parametres SET valeur=? WHERE cle='seuil_difficulte'", (str(s),))
        except Exception:
            flash("Seuil invalide.", "danger")
        try:
            i = int(inactif)
            assert 0 < i <= 365
            db.execute("UPDATE parametres SET valeur=? WHERE cle='nb_seances_inactif'", (str(i),))
        except Exception:
            flash("Delai inactif invalide.", "danger")
        db.commit()
        db.close()
        flash("Parametres sauvegardes.", "success")
        return redirect(url_for('parametres.index'))

    params = {row['cle']: row['valeur'] for row in db.execute("SELECT cle, valeur FROM parametres").fetchall()}
    db.close()
    return render_template('parametres/index.html', params=params)
