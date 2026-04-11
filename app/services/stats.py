"""services/stats.py — Agrégation des données pour les graphiques."""

from app.db import get_db


def get_tendance_mensuelle(db, matieres_ids=None) -> dict:
    """Moyenne mensuelle de la classe. Retourne labels, moyennes_classe, nb_notes."""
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

    mois_data = {}

    for row in rows:
        mois_key = row['date'][:7]
        if mois_key not in mois_data:
            mois_data[mois_key] = []
        mois_data[mois_key].append(row['valeur'])

    cles_triees = sorted(mois_data.keys())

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
        moyennes_classe.append(round(sum(valeurs) / len(valeurs), 2))
        nb_notes.append(len(valeurs))

    return {
        'labels':          labels,
        'moyennes_classe': moyennes_classe,
        'nb_notes':        nb_notes,
    }


def get_tendance_par_eleve(db, ids_eleves: list) -> dict:
    """Évolution mensuelle pour une sélection d'élèves. Retourne labels et eleves."""
    if not ids_eleves:
        return {}

    placeholders = ','.join('?' * len(ids_eleves))
    rows = db.execute(f"""
        SELECT n.id_eleve, e.prenom, e.nom, n.valeur, n.date
        FROM notes n
        JOIN eleves e ON e.id = n.id_eleve
        WHERE n.id_eleve IN ({placeholders})
        ORDER BY n.date ASC
    """, ids_eleves).fetchall()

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
                data.append(None)
        result[eid] = {
            'label': noms[eid],
            'data':  data,
        }

    return {
        'labels':  tous_mois,
        'eleves':  result,
    }
