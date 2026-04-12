from __future__ import annotations


class Eleve:
    """Représente un élève suivi."""

    def __init__(self, id, nom, prenom, niveau, email_parent='', actif=1):
        self._id = id
        self._nom = nom
        self._prenom = prenom
        self._niveau = niveau
        self._email_parent = email_parent or ''
        self._actif = actif

    @property
    def id(self): return self._id

    @property
    def nom(self): return self._nom

    @property
    def prenom(self): return self._prenom

    @property
    def niveau(self): return self._niveau

    @property
    def email_parent(self): return self._email_parent

    @property
    def actif(self): return self._actif

    @nom.setter
    def nom(self, v):
        if not v: raise ValueError("Le nom ne peut pas être vide.")
        self._nom = v

    @prenom.setter
    def prenom(self, v):
        if not v: raise ValueError("Le prénom ne peut pas être vide.")
        self._prenom = v

    @niveau.setter
    def niveau(self, v):
        if not v: raise ValueError("Le niveau ne peut pas être vide.")
        self._niveau = v

    @email_parent.setter
    def email_parent(self, v):
        self._email_parent = v or ''

    @staticmethod
    def fetch_all(db, inclure_archives=False):
        if inclure_archives:
            rows = db.execute("SELECT * FROM eleves ORDER BY nom, prenom").fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM eleves WHERE actif = 1 ORDER BY nom, prenom"
            ).fetchall()
        return [Eleve(r['id'], r['nom'], r['prenom'], r['niveau'], r['email_parent'], r['actif']) for r in rows]

    @staticmethod
    def fetch_by_id(db, id):
        row = db.execute("SELECT * FROM eleves WHERE id = %s", (id,)).fetchone()
        if row is None: return None
        return Eleve(row['id'], row['nom'], row['prenom'], row['niveau'], row['email_parent'], row['actif'])

    @staticmethod
    def delete(db, id):
        db.execute("DELETE FROM eleve_matiere WHERE id_eleve=%s", (id,))
        db.execute("DELETE FROM notes WHERE id_eleve=%s", (id,))
        db.execute("DELETE FROM eleves WHERE id=%s", (id,))
        db.commit()

    @staticmethod
    def save(db, nom, prenom, niveau, email_parent=''):
        row = db.execute(
            "INSERT INTO eleves (nom, prenom, niveau, email_parent) VALUES (%s, %s, %s, %s) RETURNING id",
            (nom, prenom, niveau, email_parent)
        ).fetchone()
        db.commit()
        return row['id']

    @staticmethod
    def update(db, id, nom, prenom, niveau, email_parent):
        db.execute(
            "UPDATE eleves SET nom=%s, prenom=%s, niveau=%s, email_parent=%s WHERE id=%s",
            (nom, prenom, niveau, email_parent, id)
        )
        db.commit()

    def archiver(self, db):
        cur = db.execute(
            "UPDATE eleves SET actif=0, archived_at=NOW() WHERE id=%s",
            (self._id,)
        )
        db.commit()
        if cur.rowcount > 0:
            self._actif = 0
            return True
        return False

    def reactiver(self, db):
        cur = db.execute(
            "UPDATE eleves SET actif=1, archived_at=NULL WHERE id=%s",
            (self._id,)
        )
        db.commit()
        if cur.rowcount > 0:
            self._actif = 1
            return True
        return False

    def get_matieres(self, db):
        from app.models.matiere import Matiere
        return Matiere.fetch_by_eleve(db, self._id)

    def get_notes(self, db, id_matiere=None):
        from app.models.note import Note
        return Note.fetch_by_eleve(db, self._id, id_matiere)

    def get_moyenne(self, db, id_matiere=None):
        notes = self.get_notes(db, id_matiere)
        if not notes: return None
        return round(sum(n.valeur for n in notes) / len(notes), 2)

    def to_dict(self):
        return {
            'id': self._id, 'nom': self._nom, 'prenom': self._prenom,
            'niveau': self._niveau, 'email_parent': self._email_parent,
            'actif': bool(self._actif),
        }


class EleveEnDifficulte(Eleve):
    """Hérite de Eleve — ajoute score de difficulté et raisons."""

    def __init__(self, eleve, score, raisons):
        super().__init__(eleve.id, eleve.nom, eleve.prenom, eleve.niveau, eleve.email_parent, eleve.actif)
        self.score_difficulte = score
        self.raisons = raisons

    def get_badge(self):
        if self.score_difficulte > 0.7: return 'danger'
        elif self.score_difficulte > 0.4: return 'warning'
        return 'info'

    def get_label(self):
        if self.score_difficulte > 0.7: return 'Alerte'
        elif self.score_difficulte > 0.4: return 'À surveiller'
        return 'À vérifier'

    def afficher_resume(self):
        if not self.raisons: return 'Aucune raison détectée.'
        return '\n'.join(f'- {raison}' for raison in self.raisons)
