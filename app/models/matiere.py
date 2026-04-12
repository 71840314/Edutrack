from __future__ import annotations


class Matiere:
    """Représente une matière enseignée."""

    def __init__(self, id, nom, couleur, icone):
        self.id = id
        self.nom = nom
        self.couleur = couleur
        self.icone = icone

    @staticmethod
    def fetch_all(db):
        rows = db.execute("SELECT * FROM matieres ORDER BY nom").fetchall()
        return [Matiere(r['id'], r['nom'], r['couleur'], r['icone']) for r in rows]

    @staticmethod
    def fetch_by_id(db, id):
        row = db.execute("SELECT * FROM matieres WHERE id = %s", (id,)).fetchone()
        if row is None: return None
        return Matiere(row['id'], row['nom'], row['couleur'], row['icone'])

    @staticmethod
    def fetch_by_eleve(db, id_eleve):
        rows = db.execute("""
            SELECT m.*
            FROM matieres m
            JOIN eleve_matiere em ON em.id_matiere = m.id
            WHERE em.id_eleve = %s
            ORDER BY m.nom
        """, (id_eleve,)).fetchall()
        return [Matiere(r['id'], r['nom'], r['couleur'], r['icone']) for r in rows]

    def to_dict(self):
        return {'id': self.id, 'nom': self.nom, 'couleur': self.couleur, 'icone': self.icone}
