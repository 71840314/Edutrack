"""services/algorithmes.py
Algorithmes custom implémentés manuellement en Python.
Techniques IB démontrées :
  - Bubble Sort (tri personnalisé)          -> SC-5
  - Recherche séquentielle                  -> SC-5
  - Calcul de progression (tendance)        -> SC-3, SC-4
  - Détection élèves en difficulté         -> SC-4
Aucun ORDER BY SQL ni statistics.* utilisé pour ces calculs.
"""

import unicodedata

# ── Constantes de détection (validées avec M. Koffi — SC-4) ─────────────────
SEUIL_DIFFICULTE = 10.0   # Moyenne < 10 → alerte
NB_NOTES_ALERTE  = 4      # Fenêtre glissante des dernières notes
NB_CONSECUTIF    = 3      # Séances consécutives en baisse déclenchant alerte
SEUIL_PENTE      = 0.3    # Seuil de détection tendance (points/séance)


# ── Algorithme 1 : Bubble Sort ───────────────────────────────────────────────

def bubble_sort_eleves(eleves: list, critere: str, ordre: str = 'asc') -> list:
    """Trie une liste d'objets Eleve (ou EleveEnDifficulte) selon un critère.

    Implémente l'algorithme Bubble Sort (tri à bulles) avec double boucle
    imbriquée. Choix justifié : liste courte (< 25 élèves), lisibilité de
    l'algorithme pour démonstration IB, pas de bibliothèque externe requise.

    Args:
        eleves: Liste d'objets Eleve ou EleveEnDifficulte.
        critere: Clé de tri — 'nom', 'prenom', 'niveau', 'moyenne',
                 'nb_notes' ou 'score_difficulte'.
        ordre: 'asc' pour ordre croissant, 'desc' pour décroissant.

    Returns:
        La même liste triée en place (et retournée pour chaînage).
    """
    n = len(eleves)

    def get_valeur(eleve):
        """Extrait la valeur de comparaison selon le critère choisi.

        Args:
            eleve: Objet Eleve ou EleveEnDifficulte.

        Returns:
            Valeur comparable (str ou float).
        """
        def norm(s):
            return unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode('ascii').lower()

        if critere == 'nom':
            return norm(eleve.nom)
        elif critere == 'prenom':
            return norm(eleve.prenom)
        elif critere == 'niveau':
            return norm(eleve.niveau)
        elif critere == 'moyenne':
            # Attribut temporaire calculé par la route dashboard
            return eleve._moyenne_cache if hasattr(eleve, '_moyenne_cache') else 0.0
        elif critere == 'nb_notes':
            return eleve._nb_notes_cache if hasattr(eleve, '_nb_notes_cache') else 0
        elif critere == 'score_difficulte':
            # Attribut propre à EleveEnDifficulte
            return eleve.score_difficulte if hasattr(eleve, 'score_difficulte') else 0.0
        return eleve.nom.lower()    # critère par défaut : nom

    # Bubble Sort : double boucle — O(n²) intentionnel pour démonstration IB
    for i in range(n - 1):
        # Après chaque passe i, les i plus grands éléments sont en place
        for j in range(n - 1 - i):
            valeur_j  = get_valeur(eleves[j])
            valeur_j1 = get_valeur(eleves[j + 1])

            # Condition de swap selon l'ordre demandé
            doit_swapper = (valeur_j > valeur_j1) if ordre == 'asc' \
                           else (valeur_j < valeur_j1)

            if doit_swapper:
                # Swap Python par unpacking (sans variable temporaire)
                eleves[j], eleves[j + 1] = eleves[j + 1], eleves[j]

    return eleves


# ── Algorithme 2 : Recherche séquentielle ────────────────────────────────────

def recherche_sequentielle(eleves: list, terme: str) -> list:
    """Recherche des élèves par nom, prénom ou niveau (recherche partielle).

    Parcourt séquentiellement chaque élève — O(n).
    Choix justifié : liste courte, recherche partielle (pas exact match),
    pas de structure de données indexée requise.

    Args:
        eleves: Liste d'objets Eleve.
        terme: Chaîne recherchée (insensible à la casse).

    Returns:
        Liste des Eleve dont nom, prenom ou niveau contient le terme.
        Retourne toute la liste si le terme est vide.
    """
    terme_lower = terme.lower().strip()

    if not terme_lower:
        return eleves   # terme vide → retourne tout sans filtrage

    resultats = []

    for eleve in eleves:
        # Champs texte à inspecter
        champs = [
            eleve.nom.lower(),
            eleve.prenom.lower(),
            eleve.niveau.lower(),
        ]

        # Recherche partielle : le terme peut être n'importe où dans le champ
        if any(terme_lower in champ for champ in champs):
            resultats.append(eleve)

    return resultats


# ── Algorithme 3 : Calcul de progression (régression linéaire manuelle) ─────

def calculer_progression(valeurs: list) -> dict:
    """Calcule la tendance d'une série de notes par régression linéaire.

    Formule de la pente :
        pente = (n · Σ(i · yᵢ) − Σi · Σyᵢ) / (n · Σi² − (Σi)²)

    Implémentée en Python pur avec des boucles for — sans NumPy ni statistics.

    Args:
        valeurs: Liste de notes dans l'ordre chronologique
                 (la note la plus ancienne en premier, la plus récente en fin).

    Returns:
        dict avec les clés :
            'pente'     (float)  — positive = hausse, négative = baisse
            'direction' (str)    — 'hausse' | 'stable' | 'baisse'
            'amplitude' (float)  — variation totale estimée sur la période
            'fiable'    (bool)   — True si au moins 3 points de données
    """
    n = len(valeurs)

    if n < 2:
        return {
            'pente': 0.0,
            'direction': 'stable',
            'amplitude': 0.0,
            'fiable': False,
        }

    # Indices temporels x = 0, 1, 2, …
    indices = list(range(n))

    # Sommes nécessaires à la régression linéaire (toutes calculées en Python)
    somme_x  = sum(indices)
    somme_y  = sum(valeurs)
    somme_xy = sum(indices[i] * valeurs[i] for i in range(n))
    somme_x2 = sum(indices[i] ** 2 for i in range(n))

    # Dénominateur de la pente
    denominateur = n * somme_x2 - somme_x ** 2

    if denominateur == 0:
        # Toutes les notes à la même date (cas dégénéré)
        return {
            'pente': 0.0,
            'direction': 'stable',
            'amplitude': 0.0,
            'fiable': n >= 3,
        }

    # Calcul de la pente (coefficient directeur de la droite de régression)
    pente = (n * somme_xy - somme_x * somme_y) / denominateur

    # Amplitude estimée sur toute la période
    amplitude = pente * (n - 1)

    # Classification selon le seuil de pente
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


# ── Algorithme 4 : Détection des élèves en difficulté ───────────────────────

def detecter_eleves_en_difficulte(db, eleves: list, seuil: float = None, matieres_ids=None) -> list:
    """Identifie les élèves en difficulté selon les critères de M. Koffi (SC-4).

    Critères appliqués :
        Critère A — Moyenne des NB_NOTES_ALERTE dernières notes < SEUIL_DIFFICULTE
        Critère B — Tendance calculée par calculer_progression() = 'baisse'
                    sur au moins NB_CONSECUTIF points fiables

    Les imports locaux (EleveEnDifficulte, Note) évitent les imports circulaires
    au niveau module.

    Args:
        db: Connexion SQLite active (sqlite3.Connection).
        eleves: Liste d'objets Eleve actifs à analyser.

    Returns:
        list[EleveEnDifficulte] triée par score_difficulte décroissant
        (l'élève le plus en difficulté en premier).
    """
    # Imports locaux pour éviter les dépendances circulaires
    from app.models.eleve import EleveEnDifficulte
    from app.models.note import Note

    # seuil configurable, fallback sur la constante
    seuil_actif = seuil if seuil is not None else SEUIL_DIFFICULTE

    eleves_en_difficulte = []

    for eleve in eleves:
        raisons = []
        score   = 0.0

        # Récupère les dernières notes (filtrées par matière si fourni)
        notes_recentes = Note.fetch_recentes(db, eleve.id, n=NB_NOTES_ALERTE, matieres_ids=matieres_ids)
        valeurs = [note.valeur for note in notes_recentes]

        if len(valeurs) < 2:
            # Pas assez de données pour analyser cet élève
            continue

        # ── Critère A : Moyenne récente < seuil ─────────────────────────────
        # Calcul manuel — pas de statistics.mean()
        moyenne_recente = sum(valeurs) / len(valeurs)

        if moyenne_recente < seuil_actif:
            raisons.append(
                f"Moyenne récente : {moyenne_recente:.1f}/20 "
                f"(seuil : {seuil_actif:.0f}/20)"
            )
            # Score proportionnel à l'écart au seuil (entre 0 et 1)
            score += (seuil_actif - moyenne_recente) / seuil_actif

        # ── Critère B : Tendance à la baisse ────────────────────────────────
        # Les notes de fetch_recentes() sont en ordre DESC → on inverse pour
        # avoir l'ordre chronologique croissant requis par calculer_progression()
        valeurs_chrono = list(reversed(valeurs))
        progression    = calculer_progression(valeurs_chrono)

        if progression['direction'] == 'baisse' and progression['fiable']:
            raisons.append(
                f"Tendance en baisse sur les {len(valeurs)} dernières séances "
                f"(pente : {progression['pente']:+.2f} pts/séance)"
            )
            # Score partiel plafonné à 0.5 pour ce critère
            score += min(abs(progression['pente']) / 2.0, 0.5)

        # Ajoute l'élève à la liste si au moins un critère est déclenché
        if raisons:
            eleves_en_difficulte.append(
                EleveEnDifficulte(eleve, round(score, 3), raisons)
            )

    # Tri par score décroissant via Bubble Sort (plus en difficulté en premier)
    return bubble_sort_eleves(
        eleves_en_difficulte,
        critere='score_difficulte',
        ordre='desc',
    )
