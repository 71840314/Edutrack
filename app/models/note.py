from __future__ import annotations


class Note:
    """Représente une note attribuée à un élève dans une matière."""

    def __init__(self, id, id_eleve, id_matiere, valeur, date, commentaire=''):
        self.id = id
        self.id_eleve = id_eleve
        self.id_matiere = id_matiere
        self.valeur = valeur
        self.date = date
        self.commentaire = commentaire

    @staticmethod
    def fetch_by_eleve(db, id_eleve, id_matiere=None, limit=None, validee_only=True):
        cond_validee = " AND validee=1" if validee_only else ""
        if id_matiere is not None:
            sql = f"SELECT * FROM notes WHERE id_eleve=%s AND id_matiere=%s{cond_validee} ORDER BY date ASC"
            params = (id_eleve, id_matiere)
        else:
            sql = f"SELECT * FROM notes WHERE id_eleve=%s{cond_validee} ORDER BY date ASC"
            params = (id_eleve,)

        if limit is not None:
            sql += f" LIMIT {int(limit)}"

        rows = db.execute(sql, params).fetchall()
        return [Note(r['id'], r['id_eleve'], r['id_matiere'], r['valeur'], r['date'], r['commentaire'] or '') for r in rows]

    @staticmethod
    def fetch_recentes_all(db, n=4, matieres_ids=None):
        """Retourne les n dernières notes par élève en une seule requête (window function)."""
        if matieres_ids:
            ph = ','.join(['%s'] * len(matieres_ids))
            rows = db.execute(f"""
                SELECT id, id_eleve, id_matiere, valeur, date, commentaire
                FROM (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id_eleve ORDER BY date DESC) as rn
                    FROM notes WHERE validee=1 AND id_matiere IN ({ph})
                ) ranked WHERE rn <= %s
                ORDER BY id_eleve, date ASC
            """, (*matieres_ids, n)).fetchall()
        else:
            rows = db.execute("""
                SELECT id, id_eleve, id_matiere, valeur, date, commentaire
                FROM (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id_eleve ORDER BY date DESC) as rn
                    FROM notes WHERE validee=1
                ) ranked WHERE rn <= %s
                ORDER BY id_eleve, date ASC
            """, (n,)).fetchall()
        result = {}
        for r in rows:
            eid = r['id_eleve']
            if eid not in result:
                result[eid] = []
            result[eid].append(Note(r['id'], r['id_eleve'], r['id_matiere'], r['valeur'], r['date'], r['commentaire'] or ''))
        return result

    @staticmethod
    def fetch_recentes(db, id_eleve, n=4, matieres_ids=None):
        if matieres_ids:
            ph = ','.join(['%s'] * len(matieres_ids))
            rows = db.execute(
                f"SELECT * FROM notes WHERE id_eleve=%s AND validee=1 AND id_matiere IN ({ph}) ORDER BY date DESC LIMIT %s",
                (id_eleve, *matieres_ids, n)
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM notes WHERE id_eleve=%s AND validee=1 ORDER BY date DESC LIMIT %s",
                (id_eleve, n)
            ).fetchall()
        return [Note(r['id'], r['id_eleve'], r['id_matiere'], r['valeur'], r['date'], r['commentaire'] or '') for r in rows]

    @staticmethod
    def save(db, id_eleve, id_matiere, valeur, date, commentaire='', validee=1, id_auteur=None):
        row = db.execute(
            "INSERT INTO notes (id_eleve, id_matiere, valeur, date, commentaire, validee, id_auteur) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (id_eleve, id_matiere, valeur, date, commentaire, validee, id_auteur)
        ).fetchone()
        db.commit()
        return row['id']

    @staticmethod
    def update(db, id, valeur, date, commentaire):
        db.execute(
            "UPDATE notes SET valeur=%s, date=%s, commentaire=%s WHERE id=%s",
            (valeur, date, commentaire, id)
        )
        db.commit()

    @staticmethod
    def delete(db, id):
        cur = db.execute("DELETE FROM notes WHERE id = %s", (id,))
        db.commit()
        return cur.rowcount > 0

    def to_dict(self):
        return {
            'id': self.id, 'id_eleve': self.id_eleve, 'id_matiere': self.id_matiere,
            'valeur': self.valeur, 'date': self.date, 'commentaire': self.commentaire,
        }
