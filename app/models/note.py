# Technique IB : Encapsulation OOP — SC-2 (saisie notes)

from __future__ import annotations


class Note:
    """Représente une note attribuée à un élève dans une matière."""

    def __init__(
        self,
        id: int,
        id_eleve: int,
        id_matiere: int,
        valeur: float,
        date: str,
        commentaire: str = '',
    ) -> None:
        """Initialise une note.

        Args:
            id: Identifiant unique en base.
            id_eleve: Identifiant de l'élève concerné.
            id_matiere: Identifiant de la matière.
            valeur: Valeur numérique entre 0 et 20.
            date: Date de la séance au format 'YYYY-MM-DD'.
            commentaire: Remarque optionnelle du professeur.
        """
        self.id = id
        self.id_eleve = id_eleve
        self.id_matiere = id_matiere
        self.valeur = valeur
        self.date = date
        self.commentaire = commentaire

    @staticmethod
    def fetch_by_eleve(
        db,
        id_eleve: int,
        id_matiere: int | None = None,
        limit: int | None = None,
        validee_only: bool = True,
    ) -> list[Note]:
        """Récupère les notes d'un élève, filtrées optionnellement par matière.

        Args:
            db: Connexion SQLite active.
            id_eleve: Identifiant de l'élève.
            id_matiere: Si fourni, filtre sur cette matière uniquement.
            limit: Nombre maximum de résultats à retourner.
            validee_only: Si True (défaut), exclut les notes en attente de validation.

        Returns:
            Liste de notes triées par date croissante.
        """
        cond_validee = " AND validee=1" if validee_only else ""
        if id_matiere is not None:
            sql = f"SELECT * FROM notes WHERE id_eleve=? AND id_matiere=?{cond_validee} ORDER BY date ASC"
            params: tuple = (id_eleve, id_matiere)
        else:
            sql = f"SELECT * FROM notes WHERE id_eleve=?{cond_validee} ORDER BY date ASC"
            params = (id_eleve,)

        if limit is not None:
            sql += f" LIMIT {int(limit)}"

        rows = db.execute(sql, params).fetchall()
        return [
            Note(r['id'], r['id_eleve'], r['id_matiere'], r['valeur'], r['date'], r['commentaire'] or '')
            for r in rows
        ]

    @staticmethod
    def fetch_recentes(db, id_eleve: int, n: int = 4, matieres_ids=None) -> list[Note]:
        if matieres_ids:
            ph = ','.join('?' * len(matieres_ids))
            rows = db.execute(
                f"SELECT * FROM notes WHERE id_eleve=? AND validee=1 AND id_matiere IN ({ph}) ORDER BY date DESC LIMIT ?",
                (id_eleve, *matieres_ids, n)
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM notes WHERE id_eleve=? AND validee=1 ORDER BY date DESC LIMIT ?",
                (id_eleve, n)
            ).fetchall()
        return [
            Note(r['id'], r['id_eleve'], r['id_matiere'], r['valeur'], r['date'], r['commentaire'] or '')
            for r in rows
        ]

    @staticmethod
    def save(
        db,
        id_eleve: int,
        id_matiere: int,
        valeur: float,
        date: str,
        commentaire: str = '',
        validee: int = 1,
        id_auteur: int | None = None,
    ) -> int:
        """Insère une nouvelle note en base.

        Args:
            db: Connexion SQLite active.
            id_eleve: Identifiant de l'élève.
            id_matiere: Identifiant de la matière.
            valeur: Note entre 0 et 20.
            date: Date au format 'YYYY-MM-DD'.
            commentaire: Remarque optionnelle.
            validee: 1 = validée, 0 = en attente (note d'adjoint non auto-validée).
            id_auteur: ID de l'utilisateur ayant saisi la note.

        Returns:
            Identifiant de la note insérée.
        """
        with db:
            cursor = db.execute(
                "INSERT INTO notes (id_eleve, id_matiere, valeur, date, commentaire, validee, id_auteur) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (id_eleve, id_matiere, valeur, date, commentaire, validee, id_auteur)
            )
        return cursor.lastrowid

    @staticmethod
    def update(db, id, valeur, date, commentaire):
        """Met à jour une note existante."""
        db.execute(
            "UPDATE notes SET valeur=?, date=?, commentaire=? WHERE id=?",
            (valeur, date, commentaire, id)
        )
        db.commit()

    @staticmethod
    def delete(db, id: int) -> bool:
        """Supprime une note par son identifiant.

        Args:
            db: Connexion SQLite active.
            id: Identifiant de la note à supprimer.

        Returns:
            True si une ligne a été supprimée, False sinon.
        """
        with db:
            cursor = db.execute("DELETE FROM notes WHERE id = ?", (id,))
        return cursor.rowcount > 0

    def to_dict(self) -> dict:
        """Sérialise la note en dictionnaire pour les réponses JSON.

        Returns:
            Dictionnaire avec tous les champs de la note.
        """
        return {
            'id': self.id,
            'id_eleve': self.id_eleve,
            'id_matiere': self.id_matiere,
            'valeur': self.valeur,
            'date': self.date,
            'commentaire': self.commentaire,
        }
