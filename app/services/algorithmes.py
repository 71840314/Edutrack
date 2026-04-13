"""services/algorithmes.py — tri, recherche et analyse des élèves."""

import unicodedata

# seuils de détection
SEUIL_DIFFICULTE = 10.0
NB_NOTES_ALERTE  = 4
NB_CONSECUTIF    = 3
SEUIL_PENTE      = 0.3


def bubble_sort_eleves(eleves: list, critere: str, ordre: str = 'asc') -> list:
    """Bubble Sort sur une liste d'Eleve selon un critère donné."""
    n = len(eleves)

    def get_valeur(eleve):
        def norm(s):
            return unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode('ascii').lower()

        if critere == 'nom':
            return norm(eleve.nom)
        elif critere == 'prenom':
            return norm(eleve.prenom)
        elif critere == 'niveau':
            return norm(eleve.niveau)
        elif critere == 'moyenne':
            return eleve._moyenne_cache if hasattr(eleve, '_moyenne_cache') else 0.0
        elif critere == 'nb_notes':
            return eleve._nb_notes_cache if hasattr(eleve, '_nb_notes_cache') else 0
        elif critere == 'score_difficulte':
            return eleve.score_difficulte if hasattr(eleve, 'score_difficulte') else 0.0
        return eleve.nom.lower()

    # O(n²) intentionnel
    for i in range(n - 1):
        for j in range(n - 1 - i):
            valeur_j  = get_valeur(eleves[j])
            valeur_j1 = get_valeur(eleves[j + 1])

            doit_swapper = (valeur_j > valeur_j1) if ordre == 'asc' \
                           else (valeur_j < valeur_j1)

            if doit_swapper:
                eleves[j], eleves[j + 1] = eleves[j + 1], eleves[j]

    return eleves


def recherche_sequentielle(eleves: list, terme: str) -> list:
    """Recherche partielle sur nom, prénom, niveau — O(n)."""
    terme_lower = terme.lower().strip()

    if not terme_lower:
        return eleves

    resultats = []

    for eleve in eleves:
        champs = [
            eleve.nom.lower(),
            eleve.prenom.lower(),
            eleve.niveau.lower(),
        ]

        if any(terme_lower in champ for champ in champs):
            resultats.append(eleve)

    return resultats


def calculer_progression(valeurs: list) -> dict:
    """Régression linéaire manuelle sur une série de notes (ordre chronologique).

    Retourne dict : pente, direction ('hausse'|'stable'|'baisse'), amplitude, fiable.
    """
    n = len(valeurs)

    if n < 2:
        return {'pente': 0.0, 'direction': 'stable', 'amplitude': 0.0, 'fiable': False}

    indices = list(range(n))

    somme_x  = sum(indices)
    somme_y  = sum(valeurs)
    somme_xy = sum(indices[i] * valeurs[i] for i in range(n))
    somme_x2 = sum(indices[i] ** 2 for i in range(n))

    denominateur = n * somme_x2 - somme_x ** 2

    if denominateur == 0:
        return {'pente': 0.0, 'direction': 'stable', 'amplitude': 0.0, 'fiable': n >= 3}

    pente     = (n * somme_xy - somme_x * somme_y) / denominateur
    amplitude = pente * (n - 1)

    if pente > SEUIL_PENTE:
        direction = 'hausse'
    elif pente < -SEUIL_PENTE:
        direction = 'baisse'
    else:
        direction = 'stable'

    return {
        'pente':     round(pente, 3),
        'direction': direction,
        'amplitude': round(amplitude, 2),
        'fiable':    n >= 3,
    }


def detecter_eleves_en_difficulte(db, eleves: list, seuil: float = None, matieres_ids=None, notes_map=None) -> list:
    """Détecte les élèves en difficulté selon deux critères :
    A — moyenne récente < seuil, B — tendance en baisse fiable.
    notes_map optionnel : dict[id_eleve -> list[Note]] pré-chargé (évite N requêtes).
    """
    from app.models.eleve import EleveEnDifficulte
    from app.models.note import Note

    seuil_actif = seuil if seuil is not None else SEUIL_DIFFICULTE

    # fetch all at once if not provided
    if notes_map is None:
        notes_map = Note.fetch_recentes_all(db, n=NB_NOTES_ALERTE, matieres_ids=matieres_ids)

    eleves_en_difficulte = []

    for eleve in eleves:
        raisons = []
        score   = 0.0

        notes_recentes = notes_map.get(eleve.id, [])
        valeurs = [note.valeur for note in notes_recentes]

        if len(valeurs) < 2:
            continue

        # critère A : moyenne récente
        moyenne_recente = sum(valeurs) / len(valeurs)

        if moyenne_recente < seuil_actif:
            raisons.append(
                f"Moyenne récente : {moyenne_recente:.1f}/20 "
                f"(seuil : {seuil_actif:.0f}/20)"
            )
            score += (seuil_actif - moyenne_recente) / seuil_actif

        # critère B : tendance — fetch_recentes() retourne DESC, on remet en chrono
        valeurs_chrono = list(reversed(valeurs))
        progression    = calculer_progression(valeurs_chrono)

        if progression['direction'] == 'baisse' and progression['fiable']:
            raisons.append(
                f"Tendance en baisse sur les {len(valeurs)} dernières séances "
                f"(pente : {progression['pente']:+.2f} pts/séance)"
            )
            score += min(abs(progression['pente']) / 2.0, 0.5)

        if raisons:
            eleves_en_difficulte.append(
                EleveEnDifficulte(eleve, round(score, 3), raisons)
            )

    return bubble_sort_eleves(
        eleves_en_difficulte,
        critere='score_difficulte',
        ordre='desc',
    )
