"""services/stats.py — Agrégation des données pour les graphiques.

Calcule les statistiques temporelles (par mois) sans ORDER BY SQL
et sans statistics.* (conformément aux conventions IB).
"""

from app.db import get_db


def get_tendance_mensuelle(db, matieres_ids=None) -> dict:
    """Agrège les moyennes mensuelles de la classe entière (ou d'un sous-ensemble de matières).

    Parcourt toutes les notes chronologiquement et calcule pour chaque
    mois la moyenne générale de la classe — sans SQL AVG, en Python pur.

    Args:
        db: Connexion SQLite active.
        matieres_ids: Liste optionnelle d'IDs de matières pour filtrer.

    Returns:
        dict avec clés :
            'labels'         (list[str])   — Mois formatés ex: ['Nov. 2025', ...]
            'moyennes_classe' (list[float]) — Moyenne de tous les élèves actifs ce mois
            'nb_notes'       (list[int])   — Nombre de notes ce mois
    """
    if matieres_ids:
        ph = ','.join('?' * len(matieres_ids))
        rows = db.execute(f"""
            SELECT n.valeur, n.date
            FROM notes n
            JOIN eleves e ON e.id = n.id_eleve
            WHERE e.actif = 1 AND n.id_matiere IN ({ph})
            ORDER BY n.date ASC
        """, matieres_ids).fetchall()
    else:
        rows = db.execute("""
            SELECT n.valeur, n.date
            FROM notes n
            JOIN eleves e ON e.id = n.id_eleve
            WHERE e.actif = 1
            ORDER BY n.date ASC
        """).fetchall()

    # Agrégation par mois (YYYY-MM) en Python pur — pas d'ORDER BY SQL pour le calcul
    mois_data = {}   # {'2025-11': [valeur, ...], ...}

    for row in rows:
        mois_key = row['date'][:7]   # ex: '2025-11'
        if mois_key not in mois_data:
            mois_data[mois_key] = []
        mois_data[mois_key].append(row['valeur'])

    # Tri chronologique des clés (comparaison string YYYY-MM fonctionne)
    cles_triees = sorted(mois_data.keys())

    # Noms de mois en français
    _MOIS = {
        '01': 'Jan.', '02': 'Fév.', '03': 'Mar.', '04': 'Avr.',
        '05': 'Mai',  '06': 'Juin', '07': 'Juil.','08': 'Août',
        '09': 'Sep.', '10': 'Oct.', '11': 'Nov.', '12': 'Déc.',
    }

    labels          = []
    moyennes_classe = []
    nb_notes        = []

    for cle in cles_triees:
        annee, mois = cle.split('-')
        labels.append(f"{_MOIS[mois]} {annee}")

        valeurs = mois_data[cle]
        # Calcul manuel de la moyenne — pas de statistics.mean()
        moyenne = sum(valeurs) / len(valeurs)
        moyennes_classe.append(round(moyenne, 2))
        nb_notes.append(len(valeurs))

    return {
        'labels':          labels,
        'moyennes_classe': moyennes_classe,
        'nb_notes':        nb_notes,
    }


def get_tendance_par_eleve(db, ids_eleves: list) -> dict:
    """Calcule l'évolution mensuelle pour une sélection d'élèves.

    Utilisé pour afficher les courbes multi-lignes sur la fiche élève
    ou pour comparer les élèves en difficulté vs le reste de la classe.

    Args:
        db: Connexion SQLite active.
        ids_eleves: Liste d'IDs d'élèves à inclure.

    Returns:
        dict {'<id_eleve>': {'label': str, 'data': list[float|None]}}
        Les None indiquent les mois sans note pour cet élève.
    """
    if not ids_eleves:
        return {}

    # Récupère les notes pour ces élèves spécifiques
    placeholders = ','.join('?' * len(ids_eleves))
    rows = db.execute(f"""
        SELECT n.id_eleve, e.prenom, e.nom, n.valeur, n.date
        FROM notes n
        JOIN eleves e ON e.id = n.id_eleve
        WHERE n.id_eleve IN ({placeholders})
        ORDER BY n.date ASC
    """, ids_eleves).fetchall()

    # Structure : {id_eleve: {mois_key: [valeurs]}}
    eleves_data = {}
    noms        = {}

    for row in rows:
        eid  = row['id_eleve']
        mois = row['date'][:7]

        if eid not in eleves_data:
            eleves_data[eid] = {}
            noms[eid] = f"{row['prenom']} {row['nom']}"

        if mois not in eleves_data[eid]:
            eleves_data[eid][mois] = []
        eleves_data[eid][mois].append(row['valeur'])

    # Collecte de tous les mois présents
    tous_mois = sorted({
        mois
        for eid_data in eleves_data.values()
        for mois in eid_data
    })

    result = {}
    for eid, mois_vals in eleves_data.items():
        data = []
        for mois in tous_mois:
            if mois in mois_vals:
                vals = mois_vals[mois]
                data.append(round(sum(vals) / len(vals), 2))
            else:
                data.append(None)   # mois sans note → point vide sur le graphique
        result[eid] = {
            'label': noms[eid],
            'data':  data,
        }

    return {
        'labels':  tous_mois,
        'eleves':  result,
    }
