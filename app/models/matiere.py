# TODO : classe Matiere

from __future__ import annotations


class Matiere:
    """Représente une matière enseignée par M. Koffi."""

    def __init__(self, id: int, nom: str, couleur: str, icone: str) -> None:
        """Initialise une matière.

        Args:
            id: Identifiant unique en base.
            nom: Nom de la matière (ex. 'Mathématiques').
            couleur: Code couleur hex (ex. '#EF4444').
            icone: Emoji représentant la matière.
        """
        self.id = id
        self.nom = nom
        self.couleur = couleur
        self.icone = icone

    @staticmethod
    def fetch_all(db) -> list[Matiere]:
        """Récupère toutes les matières triées par nom.

        Args:
            db: Connexion SQLite active.

        Returns:
            Liste de toutes les matières.
        """
        rows = db.execute("SELECT * FROM matieres ORDER BY nom").fetchall()
        return [Matiere(r['id'], r['nom'], r['couleur'], r['icone']) for r in rows]

    @staticmethod
    def fetch_by_id(db, id: int) -> Matiere | None:
        """Récupère une matière par son identifiant.

        Args:
            db: Connexion SQLite active.
            id: Identifiant de la matière.

        Returns:
            Instance Matiere ou None si introuvable.
        """
        row = db.execute("SELECT * FROM matieres WHERE id = ?", (id,)).fetchone()
        if row is None:
            return None
        return Matiere(row['id'], row['nom'], row['couleur'], row['icone'])

    @staticmethod
    def fetch_by_eleve(db, id_eleve: int) -> list[Matiere]:
        """Récupère les matières associées à un élève via eleve_matiere.

        Args:
            db: Connexion SQLite active.
            id_eleve: Identifiant de l'élève.

        Returns:
            Liste des matières de l'élève.
        """
        rows = db.execute("""
            SELECT m.*
            FROM matieres m
            JOIN eleve_matiere em ON em.id_matiere = m.id
            WHERE em.id_eleve = ?
            ORDER BY m.nom
        """, (id_eleve,)).fetchall()
        return [Matiere(r['id'], r['nom'], r['couleur'], r['icone']) for r in rows]

    def to_dict(self) -> dict:
        """Sérialise la matière en dictionnaire pour les réponses JSON.

        Returns:
            Dictionnaire avec les champs id, nom, couleur, icone.
        """
        return {
            'id': self.id,
            'nom': self.nom,
            'couleur': self.couleur,
            'icone': self.icone,
        }
