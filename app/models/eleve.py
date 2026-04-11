from __future__ import annotations


class Eleve:
    """Représente un élève suivi."""

    def __init__(
        self,
        id: int,
        nom: str,
        prenom: str,
        niveau: str,
        email_parent: str = '',
        actif: int = 1,
    ) -> None:
        self._id = id
        self._nom = nom
        self._prenom = prenom
        self._niveau = niveau
        self._email_parent = email_parent or ''
        self._actif = actif

    @property
    def id(self) -> int:
        return self._id

    @property
    def nom(self) -> str:
        return self._nom

    @property
    def prenom(self) -> str:
        return self._prenom

    @property
    def niveau(self) -> str:
        return self._niveau

    @property
    def email_parent(self) -> str:
        return self._email_parent

    @property
    def actif(self) -> int:
        return self._actif

    @nom.setter
    def nom(self, valeur: str) -> None:
        if not valeur:
            raise ValueError("Le nom ne peut pas être vide.")
        self._nom = valeur

    @prenom.setter
    def prenom(self, valeur: str) -> None:
        if not valeur:
            raise ValueError("Le prénom ne peut pas être vide.")
        self._prenom = valeur

    @niveau.setter
    def niveau(self, valeur: str) -> None:
        if not valeur:
            raise ValueError("Le niveau ne peut pas être vide.")
        self._niveau = valeur

    @email_parent.setter
    def email_parent(self, valeur: str) -> None:
        self._email_parent = valeur or ''

    @staticmethod
    def fetch_all(db, inclure_archives: bool = False) -> list[Eleve]:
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
        with db:
            cursor = db.execute(
                "INSERT INTO eleves (nom, prenom, niveau, email_parent) VALUES (?, ?, ?, ?)",
                (nom, prenom, niveau, email_parent)
            )
        return cursor.lastrowid

    @staticmethod
    def update(db, id: int, nom: str, prenom: str, niveau: str, email_parent: str) -> bool:
        with db:
            cursor = db.execute(
                "UPDATE eleves SET nom=?, prenom=?, niveau=?, email_parent=? WHERE id=?",
                (nom, prenom, niveau, email_parent, id)
            )
        return cursor.rowcount > 0

    def archiver(self, db) -> bool:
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
        from app.models.matiere import Matiere
        return Matiere.fetch_by_eleve(db, self._id)

    def get_notes(self, db, id_matiere: int | None = None) -> list:
        from app.models.note import Note
        return Note.fetch_by_eleve(db, self._id, id_matiere)

    def get_moyenne(self, db, id_matiere: int | None = None) -> float | None:
        notes = self.get_notes(db, id_matiere)
        if not notes:
            return None
        return round(sum(n.valeur for n in notes) / len(notes), 2)

    def to_dict(self) -> dict:
        return {
            'id': self._id,
            'nom': self._nom,
            'prenom': self._prenom,
            'niveau': self._niveau,
            'email_parent': self._email_parent,
            'actif': bool(self._actif),
        }


class EleveEnDifficulte(Eleve):
    """Hérite de Eleve — ajoute score de difficulté et raisons."""

    def __init__(self, eleve: Eleve, score: float, raisons: list[str]) -> None:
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
        if self.score_difficulte > 0.7:
            return 'danger'
        elif self.score_difficulte > 0.4:
            return 'warning'
        return 'info'

    def get_label(self) -> str:
        if self.score_difficulte > 0.7:
            return 'Alerte'
        elif self.score_difficulte > 0.4:
            return 'À surveiller'
        return 'À vérifier'

    def afficher_resume(self) -> str:
        if not self.raisons:
            return 'Aucune raison détectée.'
        return '\n'.join(f'- {raison}' for raison in self.raisons)
