# Technique IB : OOP Encapsulation + getters/setters — SC-1
# Technique IB : Héritage + Polymorphisme — SC-4

from __future__ import annotations


class Eleve:
    """Représente un élève suivi par M. Koffi."""

    def __init__(
        self,
        id: int,
        nom: str,
        prenom: str,
        niveau: str,
        email_parent: str = '',
        actif: int = 1,
    ) -> None:
        """Initialise un élève avec des propriétés privées.

        Args:
            id: Identifiant unique en base.
            nom: Nom de famille de l'élève.
            prenom: Prénom de l'élève.
            niveau: Niveau scolaire (ex. '3ème', 'Terminale').
            email_parent: Adresse email du parent ou tuteur.
            actif: 1 si actif, 0 si archivé.
        """
        self._id = id
        self._nom = nom
        self._prenom = prenom
        self._niveau = niveau
        self._email_parent = email_parent or ''
        self._actif = actif

    # ── Getters ───────────────────────────────────────────────────────────────

    @property
    def id(self) -> int:
        """Identifiant de l'élève."""
        return self._id

    @property
    def nom(self) -> str:
        """Nom de famille."""
        return self._nom

    @property
    def prenom(self) -> str:
        """Prénom."""
        return self._prenom

    @property
    def niveau(self) -> str:
        """Niveau scolaire."""
        return self._niveau

    @property
    def email_parent(self) -> str:
        """Email du parent."""
        return self._email_parent

    @property
    def actif(self) -> int:
        """Statut actif (1) ou archivé (0)."""
        return self._actif

    # ── Setters ───────────────────────────────────────────────────────────────

    @nom.setter
    def nom(self, valeur: str) -> None:
        """Définit le nom de famille.

        Args:
            valeur: Nouveau nom (non vide).
        """
        if not valeur:
            raise ValueError("Le nom ne peut pas être vide.")
        self._nom = valeur

    @prenom.setter
    def prenom(self, valeur: str) -> None:
        """Définit le prénom.

        Args:
            valeur: Nouveau prénom (non vide).
        """
        if not valeur:
            raise ValueError("Le prénom ne peut pas être vide.")
        self._prenom = valeur

    @niveau.setter
    def niveau(self, valeur: str) -> None:
        """Définit le niveau scolaire.

        Args:
            valeur: Nouveau niveau (non vide).
        """
        if not valeur:
            raise ValueError("Le niveau ne peut pas être vide.")
        self._niveau = valeur

    @email_parent.setter
    def email_parent(self, valeur: str) -> None:
        """Définit l'email du parent.

        Args:
            valeur: Nouvelle adresse email (peut être vide).
        """
        self._email_parent = valeur or ''

    # ── Méthodes statiques ────────────────────────────────────────────────────

    @staticmethod
    def fetch_all(db, inclure_archives: bool = False) -> list[Eleve]:
        """Récupère tous les élèves, archivés inclus si demandé.

        Args:
            db: Connexion SQLite active.
            inclure_archives: Si True, retourne aussi les élèves archivés.

        Returns:
            Liste d'élèves triés par nom puis prénom.
        """
        if inclure_archives:
            rows = db.execute("SELECT * FROM eleves ORDER BY nom, prenom").fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM eleves WHERE actif = 1 ORDER BY nom, prenom"
            ).fetchall()
        return [
            Eleve(r['id'], r['nom'], r['prenom'], r['niveau'], r['email_parent'], r['actif'])
            for r in rows
        ]

    @staticmethod
    def fetch_by_id(db, id: int) -> Eleve | None:
        """Récupère un élève par son identifiant.

        Args:
            db: Connexion SQLite active.
            id: Identifiant de l'élève.

        Returns:
            Instance Eleve ou None si introuvable.
        """
        row = db.execute("SELECT * FROM eleves WHERE id = ?", (id,)).fetchone()
        if row is None:
            return None
        return Eleve(row['id'], row['nom'], row['prenom'], row['niveau'], row['email_parent'], row['actif'])

    @staticmethod
    def delete(db, id):
        """Supprime définitivement un élève et toutes ses données."""
        db.execute("DELETE FROM eleve_matiere WHERE id_eleve=?", (id,))
        db.execute("DELETE FROM notes WHERE id_eleve=?", (id,))
        db.execute("DELETE FROM eleves WHERE id=?", (id,))
        db.commit()

    @staticmethod
    def save(db, nom: str, prenom: str, niveau: str, email_parent: str = '') -> int:
        """Insère un nouvel élève en base.

        Args:
            db: Connexion SQLite active.
            nom: Nom de famille.
            prenom: Prénom.
            niveau: Niveau scolaire.
            email_parent: Email du parent (optionnel).

        Returns:
            Identifiant de l'élève inséré.
        """
        with db:
            cursor = db.execute(
                "INSERT INTO eleves (nom, prenom, niveau, email_parent) VALUES (?, ?, ?, ?)",
                (nom, prenom, niveau, email_parent)
            )
        return cursor.lastrowid

    @staticmethod
    def update(db, id: int, nom: str, prenom: str, niveau: str, email_parent: str) -> bool:
        """Met à jour les informations d'un élève existant.

        Args:
            db: Connexion SQLite active.
            id: Identifiant de l'élève à modifier.
            nom: Nouveau nom.
            prenom: Nouveau prénom.
            niveau: Nouveau niveau.
            email_parent: Nouvel email parent.

        Returns:
            True si la mise à jour a affecté au moins une ligne.
        """
        with db:
            cursor = db.execute(
                "UPDATE eleves SET nom=?, prenom=?, niveau=?, email_parent=? WHERE id=?",
                (nom, prenom, niveau, email_parent, id)
            )
        return cursor.rowcount > 0

    # ── Méthodes d'instance ───────────────────────────────────────────────────

    def archiver(self, db) -> bool:
        """Archive l'élève (actif=0) sans le supprimer.

        Args:
            db: Connexion SQLite active.

        Returns:
            True si l'archivage a réussi.
        """
        with db:
            cursor = db.execute(
                "UPDATE eleves SET actif=0, archived_at=datetime('now') WHERE id=?",
                (self._id,)
            )
        if cursor.rowcount > 0:
            self._actif = 0
            return True
        return False

    def reactiver(self, db) -> bool:
        """Réactive un élève archivé (actif=1, archived_at=NULL).

        Args:
            db: Connexion SQLite active.

        Returns:
            True si la réactivation a réussi.
        """
        with db:
            cursor = db.execute(
                "UPDATE eleves SET actif=1, archived_at=NULL WHERE id=?",
                (self._id,)
            )
        if cursor.rowcount > 0:
            self._actif = 1
            return True
        return False

    def get_matieres(self, db) -> list:
        """Retourne les matières associées à cet élève.

        Args:
            db: Connexion SQLite active.

        Returns:
            Liste d'instances Matiere.
        """
        from app.models.matiere import Matiere
        return Matiere.fetch_by_eleve(db, self._id)

    def get_notes(self, db, id_matiere: int | None = None) -> list:
        """Retourne les notes de l'élève, filtrées optionnellement par matière.

        Args:
            db: Connexion SQLite active.
            id_matiere: Si fourni, filtre sur cette matière.

        Returns:
            Liste d'instances Note triées par date croissante.
        """
        from app.models.note import Note
        return Note.fetch_by_eleve(db, self._id, id_matiere)

    def get_moyenne(self, db, id_matiere: int | None = None) -> float | None:
        """Calcule la moyenne des notes en Python (sans SQL AVG).

        Args:
            db: Connexion SQLite active.
            id_matiere: Si fourni, moyenne pour cette matière uniquement.

        Returns:
            Moyenne arrondie à 2 décimales, ou None si aucune note.
        """
        notes = self.get_notes(db, id_matiere)
        if not notes:
            return None
        return round(sum(n.valeur for n in notes) / len(notes), 2)

    def to_dict(self) -> dict:
        """Sérialise l'élève en dictionnaire pour les réponses JSON.

        Returns:
            Dictionnaire avec tous les champs de l'élève (actif en bool).
        """
        return {
            'id': self._id,
            'nom': self._nom,
            'prenom': self._prenom,
            'niveau': self._niveau,
            'email_parent': self._email_parent,
            'actif': bool(self._actif),
        }


class EleveEnDifficulte(Eleve):
    """Élève identifié comme étant en difficulté par les algorithmes de détection.

    Hérite de Eleve et ajoute un score de difficulté et les raisons détectées.
    """

    def __init__(self, eleve: Eleve, score: float, raisons: list[str]) -> None:
        """Initialise un élève en difficulté à partir d'un Eleve existant.

        Args:
            eleve: Instance Eleve de base.
            score: Score de difficulté entre 0 et 1 (plus élevé = plus critique).
            raisons: Liste des raisons détectées (ex. ['Moyenne < 10 en Maths']).
        """
        super().__init__(
            eleve.id,
            eleve.nom,
            eleve.prenom,
            eleve.niveau,
            eleve.email_parent,
            eleve.actif,
        )
        self.score_difficulte = score
        self.raisons = raisons

    def get_badge(self) -> str:
        """Retourne la classe Bootstrap du badge selon le score de difficulté.

        Returns:
            'danger' si score > 0.7, 'warning' si > 0.4, 'info' sinon.
        """
        if self.score_difficulte > 0.7:
            return 'danger'
        elif self.score_difficulte > 0.4:
            return 'warning'
        return 'info'

    def get_label(self) -> str:
        """Retourne le libellé textuel du niveau d'alerte.

        Returns:
            'Alerte', 'À surveiller' ou 'À vérifier' selon le score.
        """
        if self.score_difficulte > 0.7:
            return 'Alerte'
        elif self.score_difficulte > 0.4:
            return 'À surveiller'
        return 'À vérifier'

    def afficher_resume(self) -> str:
        """Retourne un résumé lisible des raisons de difficulté.

        Returns:
            Chaîne multi-lignes avec chaque raison préfixée d'un tiret.
        """
        if not self.raisons:
            return 'Aucune raison détectée.'
        return '\n'.join(f'- {raison}' for raison in self.raisons)
