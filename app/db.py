"""Module de gestion de la base de données SQLite pour EduTrack."""

import os
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

# Chemin absolu vers la BDD à la racine du projet
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'edutrack.db')


def get_db():
    """Retourne la connexion SQLite unique pour la requête courante (via Flask g).

    Une seule connexion est créée par requête HTTP et fermée automatiquement
    à la fin de celle-ci via teardown_appcontext dans create_app().
    """
    from flask import g
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def init_db():
    """Crée les 6 tables de la BDD si elles n'existent pas encore.

    Tables créées : users, matieres, eleves, eleve_matiere, notes, sauvegardes.
    Des index sont ajoutés sur les colonnes fréquemment filtrées.
    """
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role          TEXT NOT NULL DEFAULT 'prof',
            id_matiere    INTEGER REFERENCES matieres(id),
            nom_affiche   TEXT,
            prenom        TEXT,
            actif         INTEGER NOT NULL DEFAULT 1,
            created_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS reset_tokens (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            id_user    INTEGER NOT NULL REFERENCES users(id),
            token      TEXT NOT NULL UNIQUE,
            statut     TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS prof_adjoint (
            id_prof      INTEGER NOT NULL REFERENCES users(id),
            id_adjoint   INTEGER NOT NULL REFERENCES users(id),
            auto_valider INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (id_prof, id_adjoint)
        );

        CREATE TABLE IF NOT EXISTS matieres (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            nom     TEXT NOT NULL UNIQUE,
            couleur TEXT DEFAULT '#3B82F6',
            icone   TEXT DEFAULT '📚'
        );

        CREATE TABLE IF NOT EXISTS eleves (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            nom           TEXT NOT NULL,
            prenom        TEXT NOT NULL,
            niveau        TEXT NOT NULL,
            email_parent  TEXT,
            actif         INTEGER NOT NULL DEFAULT 1,
            created_at    TEXT DEFAULT (datetime('now')),
            archived_at   TEXT
        );

        CREATE TABLE IF NOT EXISTS eleve_matiere (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            id_eleve   INTEGER NOT NULL REFERENCES eleves(id),
            id_matiere INTEGER NOT NULL REFERENCES matieres(id),
            UNIQUE(id_eleve, id_matiere)
        );

        CREATE TABLE IF NOT EXISTS notes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            id_eleve    INTEGER NOT NULL REFERENCES eleves(id),
            id_matiere  INTEGER NOT NULL REFERENCES matieres(id),
            valeur      REAL NOT NULL CHECK(valeur >= 0 AND valeur <= 20),
            date        TEXT NOT NULL,
            validee     INTEGER NOT NULL DEFAULT 1,
            id_auteur   INTEGER REFERENCES users(id),
            commentaire TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS sauvegardes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_fichier TEXT NOT NULL,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS parametres (
            cle   TEXT PRIMARY KEY,
            valeur TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_matiere (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            id_user    INTEGER NOT NULL REFERENCES users(id),
            id_matiere INTEGER NOT NULL REFERENCES matieres(id),
            UNIQUE(id_user, id_matiere)
        );

        CREATE INDEX IF NOT EXISTS idx_notes_eleve    ON notes(id_eleve);
        CREATE INDEX IF NOT EXISTS idx_notes_matiere  ON notes(id_matiere);
        CREATE INDEX IF NOT EXISTS idx_notes_date     ON notes(date);
        CREATE INDEX IF NOT EXISTS idx_em_eleve       ON eleve_matiere(id_eleve);
        CREATE INDEX IF NOT EXISTS idx_um_user        ON user_matiere(id_user);
    """)

    conn.commit()

    # valeurs par défaut des paramètres
    conn.execute("INSERT OR IGNORE INTO parametres (cle, valeur) VALUES ('seuil_difficulte', '10.0')")
    conn.execute("INSERT OR IGNORE INTO parametres (cle, valeur) VALUES ('nb_seances_inactif', '14')")
    conn.commit()


MATIERES = [
    ("Mathematiques", "#EF4444"),
    ("Physique",      "#3B82F6"),
    ("Anglais",       "#10B981"),
]

# nom affiché réel (avec accents)
MATIERES_NOMS = {
    "Mathematiques": "Mathématiques",
    "Physique":      "Physique",
    "Anglais":       "Anglais",
}

ELEVES = [
    ("Ama",     "Mensah",   "Lycée",   ["Mathematiques", "Physique"]),
    ("Kofi",    "Asante",   "Lycée",   ["Mathematiques", "Physique", "Anglais"]),
    ("Fatou",   "Diallo",   "Collège", ["Anglais"]),
    ("Yves",    "Tossou",   "Lycée",   ["Mathematiques", "Anglais"]),
    ("Marie",   "Dupont",   "Collège", ["Physique", "Anglais"]),
    ("Jean",    "Attiogbe", "Lycée",   ["Mathematiques", "Physique", "Anglais"]),
    ("Aicha",   "Sow",      "Collège", ["Mathematiques"]),
    ("Paul",    "Noukpo",   "Collège", ["Physique"]),
    ("Sara",    "Kpakpo",   "Lycée",   ["Mathematiques", "Anglais"]),
    ("Edouard", "Lawson",   "Lycée",   ["Mathematiques", "Physique", "Anglais"]),
    ("Naomi",   "Gbedzi",   "Collège", ["Anglais"]),
    ("Theo",    "Bossou",   "Lycée",   ["Mathematiques", "Physique"]),
    ("Lena",    "Adodo",    "Collège", ["Physique", "Anglais"]),
    ("Samuel",  "Komi",     "Lycée",   ["Mathematiques", "Physique", "Anglais"]),
    ("Iris",    "Ayogu",    "Collège", ["Mathematiques"]),
    ("Cedric",  "Dossou",   "Lycée",   ["Anglais", "Physique"]),
    ("Nina",    "Amegah",   "Lycée",   ["Mathematiques", "Physique", "Anglais"]),
    ("Omar",    "Faye",     "Collège", ["Mathematiques", "Anglais"]),
    ("Laure",   "Klutse",   "Lycée",   ["Physique"]),
    ("Victor",  "Soglo",    "Lycée",   ["Mathematiques", "Physique", "Anglais"]),
]

# prénoms réels avec accents (pour affichage)
PRENOMS_REELS = {
    "Aicha": "Aïcha",
    "Theo":  "Théo",
    "Cedric": "Cédric",
}

NOTES = [
    # Ama Mensah
    ("Ama","Mensah","Mathematiques","2024-09-12",9.2,"Quelques lacunes à combler"),
    ("Ama","Mensah","Mathematiques","2024-09-22",11.2,"Bases correctes mais manque de rigueur"),
    ("Ama","Mensah","Mathematiques","2024-09-28",10.8,"Quelques lacunes à combler"),
    ("Ama","Mensah","Mathematiques","2024-10-04",14.9,"Méthode solide"),
    ("Ama","Mensah","Mathematiques","2024-10-11",14.4,"Raisonnement rigoureux"),
    ("Ama","Mensah","Physique","2024-09-09",17.0,"Progrès visible"),
    ("Ama","Mensah","Physique","2024-09-17",16.1,"Très bonne séance"),
    ("Ama","Mensah","Physique","2024-09-24",14.5,"Méthode solide"),
    ("Ama","Mensah","Physique","2024-10-02",13.5,"Bonne maîtrise du cours"),
    ("Ama","Mensah","Physique","2024-10-08",13.2,"Progrès visible"),
    ("Ama","Mensah","Physique","2024-10-14",10.9,"À revoir pour la prochaine séance"),
    ("Ama","Mensah","Physique","2024-10-22",8.8,"Résultats préoccupants"),
    ("Ama","Mensah","Physique","2024-10-30",11.4,"Quelques lacunes à combler"),
    # Kofi Asante
    ("Kofi","Asante","Anglais","2024-09-11",16.3,"Méthode solide"),
    ("Kofi","Asante","Anglais","2024-09-19",13.5,"Méthode solide"),
    ("Kofi","Asante","Anglais","2024-09-26",14.7,"Raisonnement rigoureux"),
    ("Kofi","Asante","Anglais","2024-10-06",10.7,"À revoir pour la prochaine séance"),
    ("Kofi","Asante","Anglais","2024-10-16",13.0,"Progrès visible"),
    ("Kofi","Asante","Anglais","2024-10-26",16.1,"Progrès visible"),
    ("Kofi","Asante","Mathematiques","2024-09-09",15.2,"Très bonne séance"),
    ("Kofi","Asante","Mathematiques","2024-09-18",14.8,"Raisonnement rigoureux"),
    ("Kofi","Asante","Mathematiques","2024-09-25",14.9,"Méthode solide"),
    ("Kofi","Asante","Mathematiques","2024-10-05",14.6,"Méthode solide"),
    ("Kofi","Asante","Mathematiques","2024-10-15",14.8,"Progrès visible"),
    ("Kofi","Asante","Physique","2024-09-10",14.3,"Méthode solide"),
    ("Kofi","Asante","Physique","2024-09-20",11.8,"Hésitations sur la méthode"),
    ("Kofi","Asante","Physique","2024-09-27",10.9,"À revoir pour la prochaine séance"),
    ("Kofi","Asante","Physique","2024-10-08",11.5,"Quelques lacunes à combler"),
    ("Kofi","Asante","Physique","2024-10-18",11.9,"Quelques lacunes à combler"),
    # Fatou Diallo
    ("Fatou","Diallo","Anglais","2024-09-10",7.3,"Nombreuses erreurs de vocabulaire"),
    ("Fatou","Diallo","Anglais","2024-09-18",8.9,"Amélioration légère"),
    ("Fatou","Diallo","Anglais","2024-09-25",9.5,"Quelques lacunes à combler"),
    ("Fatou","Diallo","Anglais","2024-10-05",11.7,"Progrès visible"),
    ("Fatou","Diallo","Anglais","2024-10-15",12.2,"Méthode solide"),
    ("Fatou","Diallo","Anglais","2024-10-25",11.4,"Progrès visible"),
    # Yves Tossou
    ("Yves","Tossou","Anglais","2024-09-11",17.8,"Excellent"),
    ("Yves","Tossou","Anglais","2024-09-20",15.9,"Très bonne séance"),
    ("Yves","Tossou","Anglais","2024-09-28",14.2,"Méthode solide"),
    ("Yves","Tossou","Anglais","2024-10-07",11.7,"Hésitations sur la méthode"),
    ("Yves","Tossou","Anglais","2024-10-17",8.8,"Résultats préoccupants"),
    ("Yves","Tossou","Mathematiques","2024-09-09",14.8,"Raisonnement rigoureux"),
    ("Yves","Tossou","Mathematiques","2024-09-18",13.2,"Méthode solide"),
    ("Yves","Tossou","Mathematiques","2024-09-25",11.9,"Hésitations sur la méthode"),
    ("Yves","Tossou","Mathematiques","2024-10-05",11.1,"Quelques lacunes à combler"),
    ("Yves","Tossou","Mathematiques","2024-10-15",10.7,"À revoir pour la prochaine séance"),
    # Marie Dupont
    ("Marie","Dupont","Anglais","2024-09-09",9.1,"Quelques lacunes à combler"),
    ("Marie","Dupont","Anglais","2024-09-18",9.9,"Bases correctes"),
    ("Marie","Dupont","Anglais","2024-09-25",9.8,"Hésitations sur la méthode"),
    ("Marie","Dupont","Anglais","2024-10-05",10.6,"Progrès visible"),
    ("Marie","Dupont","Physique","2024-09-09",17.2,"Très bonne séance"),
    ("Marie","Dupont","Physique","2024-09-18",16.4,"Méthode solide"),
    ("Marie","Dupont","Physique","2024-09-25",15.8,"Raisonnement rigoureux"),
    ("Marie","Dupont","Physique","2024-10-05",14.5,"Méthode solide"),
    ("Marie","Dupont","Physique","2024-10-15",13.2,"Bonne maîtrise du cours"),
    # Jean Attiogbe (alerte Maths)
    ("Jean","Attiogbe","Mathematiques","2024-09-11",13.0,"Très bonne séance"),
    ("Jean","Attiogbe","Mathematiques","2024-09-17",11.9,"Hésitations sur la méthode"),
    ("Jean","Attiogbe","Mathematiques","2024-09-24",10.8,"Hésitations sur la méthode"),
    ("Jean","Attiogbe","Mathematiques","2024-10-04",9.6,"Bases correctes mais manque de rigueur"),
    ("Jean","Attiogbe","Mathematiques","2024-10-11",7.8,"Confusion sur les concepts de base"),
    ("Jean","Attiogbe","Mathematiques","2024-10-18",6.6,"Manque de travail à la maison"),
    ("Jean","Attiogbe","Mathematiques","2024-10-27",4.1,"Erreurs de calcul fréquentes"),
    ("Jean","Attiogbe","Mathematiques","2024-11-02",6.9,"Confusion sur les concepts de base"),
    ("Jean","Attiogbe","Physique","2024-09-10",15.8,"Méthode solide"),
    ("Jean","Attiogbe","Physique","2024-09-19",16.9,"Très bonne séance"),
    ("Jean","Attiogbe","Physique","2024-09-26",17.2,"Raisonnement rigoureux"),
    ("Jean","Attiogbe","Physique","2024-10-07",16.1,"Méthode solide"),
    ("Jean","Attiogbe","Physique","2024-10-17",16.8,"Progrès visible"),
    ("Jean","Attiogbe","Anglais","2024-09-12",13.5,"Méthode solide"),
    ("Jean","Attiogbe","Anglais","2024-09-22",12.4,"Quelques lacunes à combler"),
    ("Jean","Attiogbe","Anglais","2024-10-02",12.9,"Progrès visible"),
    ("Jean","Attiogbe","Anglais","2024-10-14",13.1,"Méthode solide"),
    # Aicha Sow
    ("Aicha","Sow","Mathematiques","2024-09-10",14.8,"Raisonnement rigoureux"),
    ("Aicha","Sow","Mathematiques","2024-09-19",14.2,"Méthode solide"),
    ("Aicha","Sow","Mathematiques","2024-09-26",13.5,"Méthode solide"),
    ("Aicha","Sow","Mathematiques","2024-10-06",13.7,"Méthode solide"),
    ("Aicha","Sow","Mathematiques","2024-10-16",13.2,"Bonne maîtrise du cours"),
    # Paul Noukpo (alerte Physique)
    ("Paul","Noukpo","Physique","2024-09-09",4.8,"Grandes difficultés de compréhension"),
    ("Paul","Noukpo","Physique","2024-09-18",5.9,"Résultats préoccupants"),
    ("Paul","Noukpo","Physique","2024-09-25",6.3,"Résultats préoccupants"),
    ("Paul","Noukpo","Physique","2024-10-05",7.4,"Légère amélioration"),
    ("Paul","Noukpo","Physique","2024-10-15",7.1,"À revoir"),
    ("Paul","Noukpo","Physique","2024-10-25",8.2,"Quelques progrès"),
    # Sara Kpakpo
    ("Sara","Kpakpo","Mathematiques","2024-09-10",18.2,"Excellent travail"),
    ("Sara","Kpakpo","Mathematiques","2024-09-19",17.4,"Très bonne séance"),
    ("Sara","Kpakpo","Mathematiques","2024-09-26",15.3,"Méthode solide"),
    ("Sara","Kpakpo","Mathematiques","2024-10-06",13.2,"Bonne maîtrise"),
    ("Sara","Kpakpo","Mathematiques","2024-10-16",10.8,"Hésitations sur la méthode"),
    ("Sara","Kpakpo","Anglais","2024-09-11",16.2,"Méthode solide"),
    ("Sara","Kpakpo","Anglais","2024-09-21",15.8,"Raisonnement rigoureux"),
    ("Sara","Kpakpo","Anglais","2024-10-01",14.1,"Méthode solide"),
    ("Sara","Kpakpo","Anglais","2024-10-11",12.9,"Hésitations sur la méthode"),
    # Edouard Lawson
    ("Edouard","Lawson","Mathematiques","2024-09-09",17.2,"Excellent"),
    ("Edouard","Lawson","Mathematiques","2024-09-18",16.9,"Très bonne séance"),
    ("Edouard","Lawson","Mathematiques","2024-09-25",17.1,"Raisonnement rigoureux"),
    ("Edouard","Lawson","Mathematiques","2024-10-05",15.8,"Méthode solide"),
    ("Edouard","Lawson","Mathematiques","2024-10-15",16.5,"Méthode solide"),
    ("Edouard","Lawson","Physique","2024-09-10",15.4,"Méthode solide"),
    ("Edouard","Lawson","Physique","2024-09-20",14.8,"Méthode solide"),
    ("Edouard","Lawson","Physique","2024-09-27",14.2,"Bonne maîtrise du cours"),
    ("Edouard","Lawson","Physique","2024-10-08",12.9,"Hésitations sur la méthode"),
    ("Edouard","Lawson","Physique","2024-10-18",13.6,"Méthode solide"),
    ("Edouard","Lawson","Anglais","2024-09-12",17.1,"Excellent"),
    ("Edouard","Lawson","Anglais","2024-09-22",15.9,"Très bonne séance"),
    ("Edouard","Lawson","Anglais","2024-10-02",14.8,"Méthode solide"),
    ("Edouard","Lawson","Anglais","2024-10-14",12.5,"Quelques lacunes à combler"),
    # Naomi Gbedzi (alerte Anglais)
    ("Naomi","Gbedzi","Anglais","2024-09-10",3.2,"Très grandes difficultés"),
    ("Naomi","Gbedzi","Anglais","2024-09-19",4.1,"Résultats préoccupants"),
    ("Naomi","Gbedzi","Anglais","2024-09-26",5.8,"Légère amélioration"),
    ("Naomi","Gbedzi","Anglais","2024-10-06",6.3,"Quelques progrès"),
    ("Naomi","Gbedzi","Anglais","2024-10-16",7.1,"À revoir"),
    ("Naomi","Gbedzi","Anglais","2024-10-26",5.8,"Rechute"),
    # Theo Bossou
    ("Theo","Bossou","Mathematiques","2024-09-11",15.2,"Méthode solide"),
    ("Theo","Bossou","Mathematiques","2024-09-21",14.1,"Bonne maîtrise"),
    ("Theo","Bossou","Mathematiques","2024-10-01",12.8,"Hésitations sur la méthode"),
    ("Theo","Bossou","Mathematiques","2024-10-11",10.5,"Quelques lacunes à combler"),
    ("Theo","Bossou","Mathematiques","2024-10-21",11.5,"Stagnation"),
    ("Theo","Bossou","Physique","2024-09-10",15.8,"Raisonnement rigoureux"),
    ("Theo","Bossou","Physique","2024-09-20",14.9,"Méthode solide"),
    ("Theo","Bossou","Physique","2024-10-01",14.1,"Bonne maîtrise"),
    ("Theo","Bossou","Physique","2024-10-12",11.8,"Hésitations sur la méthode"),
    ("Theo","Bossou","Physique","2024-10-22",12.8,"Quelques progrès"),
    # Lena Adodo
    ("Lena","Adodo","Physique","2024-09-09",12.4,"Méthode correcte"),
    ("Lena","Adodo","Physique","2024-09-18",13.2,"Bonne maîtrise"),
    ("Lena","Adodo","Physique","2024-09-25",14.1,"Méthode solide"),
    ("Lena","Adodo","Physique","2024-10-05",14.8,"Progrès visible"),
    ("Lena","Adodo","Physique","2024-10-15",13.7,"Méthode solide"),
    ("Lena","Adodo","Anglais","2024-09-10",8.9,"Quelques lacunes à combler"),
    ("Lena","Adodo","Anglais","2024-09-20",10.2,"Progrès visible"),
    ("Lena","Adodo","Anglais","2024-09-27",11.8,"Méthode solide"),
    ("Lena","Adodo","Anglais","2024-10-07",14.1,"Progrès visible"),
    ("Lena","Adodo","Anglais","2024-10-17",13.2,"Méthode solide"),
    # Samuel Komi
    ("Samuel","Komi","Mathematiques","2024-09-10",13.8,"Méthode solide"),
    ("Samuel","Komi","Mathematiques","2024-09-20",14.5,"Raisonnement rigoureux"),
    ("Samuel","Komi","Mathematiques","2024-09-27",14.1,"Méthode solide"),
    ("Samuel","Komi","Mathematiques","2024-10-08",14.8,"Progrès visible"),
    ("Samuel","Komi","Physique","2024-09-09",11.2,"Hésitations sur la méthode"),
    ("Samuel","Komi","Physique","2024-09-18",10.5,"Quelques lacunes"),
    ("Samuel","Komi","Physique","2024-09-25",11.8,"Progrès visible"),
    ("Samuel","Komi","Physique","2024-10-05",10.8,"Stagnation"),
    ("Samuel","Komi","Anglais","2024-09-11",19.2,"Excellent"),
    ("Samuel","Komi","Anglais","2024-09-21",18.7,"Très bonne séance"),
    ("Samuel","Komi","Anglais","2024-10-01",17.9,"Excellent"),
    ("Samuel","Komi","Anglais","2024-10-11",18.4,"Très bonne séance"),
    # Iris Ayogu (alerte Maths)
    ("Iris","Ayogu","Mathematiques","2024-09-10",12.4,"Méthode correcte"),
    ("Iris","Ayogu","Mathematiques","2024-09-19",10.8,"Quelques lacunes"),
    ("Iris","Ayogu","Mathematiques","2024-09-26",9.1,"Hésitations sur la méthode"),
    ("Iris","Ayogu","Mathematiques","2024-10-06",7.5,"Résultats préoccupants"),
    ("Iris","Ayogu","Mathematiques","2024-10-16",6.8,"Résultats préoccupants"),
    ("Iris","Ayogu","Mathematiques","2024-10-26",7.5,"Stagnation"),
    # Cedric Dossou
    ("Cedric","Dossou","Physique","2024-09-10",10.9,"Quelques lacunes"),
    ("Cedric","Dossou","Physique","2024-09-20",12.4,"Progrès visible"),
    ("Cedric","Dossou","Physique","2024-09-27",13.8,"Méthode solide"),
    ("Cedric","Dossou","Physique","2024-10-08",15.1,"Très bonne séance"),
    ("Cedric","Dossou","Physique","2024-10-18",14.3,"Méthode solide"),
    ("Cedric","Dossou","Anglais","2024-09-11",11.5,"Quelques lacunes"),
    ("Cedric","Dossou","Anglais","2024-09-21",12.8,"Progrès visible"),
    ("Cedric","Dossou","Anglais","2024-10-01",13.9,"Méthode solide"),
    ("Cedric","Dossou","Anglais","2024-10-11",14.8,"Progrès visible"),
    ("Cedric","Dossou","Anglais","2024-10-21",13.8,"Méthode solide"),
    # Nina Amegah
    ("Nina","Amegah","Mathematiques","2024-09-09",18.1,"Excellent"),
    ("Nina","Amegah","Mathematiques","2024-09-18",17.2,"Très bonne séance"),
    ("Nina","Amegah","Mathematiques","2024-09-25",15.8,"Méthode solide"),
    ("Nina","Amegah","Mathematiques","2024-10-05",13.2,"Hésitations sur la méthode"),
    ("Nina","Amegah","Mathematiques","2024-10-15",14.1,"Quelques lacunes"),
    ("Nina","Amegah","Physique","2024-09-10",15.9,"Méthode solide"),
    ("Nina","Amegah","Physique","2024-09-20",15.2,"Raisonnement rigoureux"),
    ("Nina","Amegah","Physique","2024-09-27",14.8,"Méthode solide"),
    ("Nina","Amegah","Physique","2024-10-08",12.5,"Hésitations sur la méthode"),
    ("Nina","Amegah","Physique","2024-10-18",13.4,"Quelques lacunes"),
    ("Nina","Amegah","Anglais","2024-09-11",11.2,"Quelques lacunes"),
    ("Nina","Amegah","Anglais","2024-09-21",12.4,"Progrès visible"),
    ("Nina","Amegah","Anglais","2024-10-01",13.8,"Méthode solide"),
    ("Nina","Amegah","Anglais","2024-10-11",14.9,"Progrès visible"),
    ("Nina","Amegah","Anglais","2024-10-21",13.6,"Méthode solide"),
    # Omar Faye
    ("Omar","Faye","Mathematiques","2024-09-10",10.1,"Quelques lacunes"),
    ("Omar","Faye","Mathematiques","2024-09-19",11.5,"Progrès visible"),
    ("Omar","Faye","Mathematiques","2024-09-26",12.3,"Méthode solide"),
    ("Omar","Faye","Mathematiques","2024-10-06",13.1,"Progrès visible"),
    ("Omar","Faye","Anglais","2024-09-11",11.8,"Quelques lacunes"),
    ("Omar","Faye","Anglais","2024-09-21",13.2,"Progrès visible"),
    ("Omar","Faye","Anglais","2024-10-01",14.8,"Méthode solide"),
    ("Omar","Faye","Anglais","2024-10-11",15.6,"Très bonne séance"),
    ("Omar","Faye","Anglais","2024-10-21",14.4,"Méthode solide"),
    # Laure Klutse
    ("Laure","Klutse","Physique","2024-09-09",10.5,"Bases correctes"),
    ("Laure","Klutse","Physique","2024-09-18",11.8,"Progrès visible"),
    ("Laure","Klutse","Physique","2024-09-25",12.9,"Méthode solide"),
    ("Laure","Klutse","Physique","2024-10-05",14.2,"Progrès visible"),
    ("Laure","Klutse","Physique","2024-10-15",13.7,"Méthode solide"),
    # Victor Soglo
    ("Victor","Soglo","Anglais","2024-09-12",9.3,"Hésitations sur la méthode"),
    ("Victor","Soglo","Anglais","2024-09-21",11.3,"Quelques lacunes à combler"),
    ("Victor","Soglo","Anglais","2024-10-01",11.3,"Hésitations sur la méthode"),
    ("Victor","Soglo","Anglais","2024-10-08",15.9,"Très bonne séance"),
    ("Victor","Soglo","Anglais","2024-10-15",9.6,"Quelques lacunes à combler"),
    ("Victor","Soglo","Anglais","2024-10-21",10.9,"Hésitations sur la méthode"),
    ("Victor","Soglo","Anglais","2024-10-29",11.1,"À revoir pour la prochaine séance"),
    ("Victor","Soglo","Mathematiques","2024-09-09",15.6,"Raisonnement rigoureux"),
    ("Victor","Soglo","Mathematiques","2024-09-17",12.2,"Quelques lacunes à combler"),
    ("Victor","Soglo","Mathematiques","2024-09-24",9.6,"Quelques lacunes à combler"),
    ("Victor","Soglo","Mathematiques","2024-10-04",14.0,"Progrès visible"),
    ("Victor","Soglo","Mathematiques","2024-10-14",9.4,"Hésitations sur la méthode"),
    ("Victor","Soglo","Physique","2024-09-08",16.3,"Méthode solide"),
    ("Victor","Soglo","Physique","2024-09-15",19.5,"Très bonne séance"),
    ("Victor","Soglo","Physique","2024-09-21",15.8,"Méthode solide"),
    ("Victor","Soglo","Physique","2024-09-28",17.5,"Méthode solide"),
    ("Victor","Soglo","Physique","2024-10-08",16.6,"Bonne maîtrise du cours"),
    ("Victor","Soglo","Physique","2024-10-15",17.4,"Bonne maîtrise du cours"),
    ("Victor","Soglo","Physique","2024-10-24",14.4,"Progrès visible"),
    ("Victor","Soglo","Physique","2024-11-03",19.8,"Progrès visible"),
]


def seed_db():
    """Insère les vraies données de M. Koffi si la BDD est vide.

    20 élèves réels, 3 matières, 253 notes.
    """
    conn = get_db()
    cursor = conn.cursor()

    # s'assure que l'utilisateur admin existe toujours
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ('admin', generate_password_hash('edutrack2024'))
        )
        conn.commit()

    cursor.execute("SELECT COUNT(*) FROM eleves")
    if cursor.fetchone()[0] > 0:
        return

    # utilisateur prof (données de démo)
    cursor.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        ('prof', generate_password_hash('Prof2024!'))
    )

    # matières (noms avec accents)
    for cle, couleur in MATIERES:
        nom_reel = MATIERES_NOMS[cle]
        cursor.execute(
            "INSERT INTO matieres (nom, couleur) VALUES (?, ?)",
            (nom_reel, couleur)
        )

    cursor.execute("SELECT id, nom FROM matieres")
    mat = {row['nom']: row['id'] for row in cursor.fetchall()}
    # raccourcis pour ELEVES/NOTES (clés sans accents)
    mat_key = {
        "Mathematiques": mat["Mathématiques"],
        "Physique":       mat["Physique"],
        "Anglais":        mat["Anglais"],
    }

    # élèves — prénoms avec accents via PRENOMS_REELS
    eleves_map = {}
    for prenom_key, nom, niveau, matieres in ELEVES:
        prenom = PRENOMS_REELS.get(prenom_key, prenom_key)
        cursor.execute(
            "INSERT INTO eleves (nom, prenom, niveau, actif) VALUES (?, ?, ?, 1)",
            (nom, prenom, niveau)
        )
        eleves_map[f"{prenom_key} {nom}"] = cursor.lastrowid
        for mat_k in matieres:
            cursor.execute(
                "INSERT OR IGNORE INTO eleve_matiere (id_eleve, id_matiere) VALUES (?, ?)",
                (eleves_map[f"{prenom_key} {nom}"], mat_key[mat_k])
            )

    # notes
    for prenom_key, nom, mat_k, date, valeur, commentaire in NOTES:
        id_eleve  = eleves_map[f"{prenom_key} {nom}"]
        id_mat    = mat_key[mat_k]
        cursor.execute(
            "INSERT INTO notes (id_eleve, id_matiere, valeur, date, commentaire) VALUES (?, ?, ?, ?, ?)",
            (id_eleve, id_mat, valeur, date, commentaire)
        )

    conn.commit()


NOTES_FRANCAIS_SEED = [
    ("Ama",     "Mensah",   "2024-09-13", 13.5, "Bonne expression écrite"),
    ("Kofi",    "Asante",   "2024-09-14", 15.8, "Excellent"),
    ("Fatou",   "Diallo",   "2024-09-15", 11.2, "Des progrès"),
    ("Yves",    "Tossou",   "2024-09-16", 14.1, "Bon niveau"),
    ("Jean",    "Attiogbe", "2024-09-17", 12.5, "Quelques lacunes"),
    ("Aicha",   "Sow",      "2024-09-18",  9.8, "Difficultés d'expression"),
    ("Sara",    "Kpakpo",   "2024-09-18", 16.4, "Méthode solide"),
    ("Samuel",  "Komi",     "2024-09-19", 17.3, "Excellent"),
    ("Nina",    "Amegah",   "2024-09-20", 16.2, "Très bonne maîtrise"),
    ("Omar",    "Faye",     "2024-09-21", 13.7, "Méthode solide"),
    ("Victor",  "Soglo",    "2024-09-22", 11.8, "Stagnation"),
    ("Theo",    "Bossou",   "2024-09-23", 13.1, "Bonne maîtrise"),
    ("Edouard", "Lawson",   "2024-09-24", 15.2, "Raisonnement rigoureux"),
    ("Marie",   "Dupont",   "2024-09-25", 10.9, "Hésitations sur la méthode"),
    ("Lena",    "Adodo",    "2024-09-26", 12.4, "Progrès visible"),
    ("Ama",     "Mensah",   "2024-10-05", 14.2, "Progrès visible"),
    ("Kofi",    "Asante",   "2024-10-06", 16.1, "Méthode solide"),
    ("Jean",    "Attiogbe", "2024-10-07", 11.8, "À revoir"),
    ("Aicha",   "Sow",      "2024-10-08",  8.4, "Résultats préoccupants"),
    ("Samuel",  "Komi",     "2024-10-08", 18.1, "Excellent"),
    ("Nina",    "Amegah",   "2024-10-09", 15.7, "Très bonne séance"),
    ("Victor",  "Soglo",    "2024-10-10", 12.3, "Quelques lacunes"),
    ("Omar",    "Faye",     "2024-10-11", 14.5, "Progrès visible"),
    ("Edouard", "Lawson",   "2024-10-12", 14.8, "Méthode solide"),
    ("Sara",    "Kpakpo",   "2024-10-13", 15.9, "Très bonne séance"),
]


def migrate_db():
    """Migrations incrémentales sur la BDD existante."""
    conn = get_db()

    # ── users ────────────────────────────────────────────────────────────────
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if 'role' not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'prof'")
    if 'id_matiere' not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN id_matiere INTEGER REFERENCES matieres(id)")
    if 'nom_affiche' not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN nom_affiche TEXT")
    if 'prenom' not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN prenom TEXT")
    if 'actif' not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN actif INTEGER NOT NULL DEFAULT 1")

    # ── notes ────────────────────────────────────────────────────────────────
    ncols = {row[1] for row in conn.execute("PRAGMA table_info(notes)").fetchall()}
    if 'validee' not in ncols:
        conn.execute("ALTER TABLE notes ADD COLUMN validee INTEGER NOT NULL DEFAULT 1")
    if 'id_auteur' not in ncols:
        conn.execute("ALTER TABLE notes ADD COLUMN id_auteur INTEGER REFERENCES users(id)")

    # ── nouvelles tables ─────────────────────────────────────────────────────
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_matiere (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            id_user    INTEGER NOT NULL REFERENCES users(id),
            id_matiere INTEGER NOT NULL REFERENCES matieres(id),
            UNIQUE(id_user, id_matiere)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_um_user ON user_matiere(id_user)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reset_tokens (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            id_user    INTEGER NOT NULL REFERENCES users(id),
            token      TEXT NOT NULL UNIQUE,
            statut     TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS prof_adjoint (
            id_prof      INTEGER NOT NULL REFERENCES users(id),
            id_adjoint   INTEGER NOT NULL REFERENCES users(id),
            auto_valider INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (id_prof, id_adjoint)
        )
    """)

    # migration: copie id_matiere existants vers user_matiere
    for row in conn.execute("SELECT id, id_matiere FROM users WHERE id_matiere IS NOT NULL").fetchall():
        conn.execute(
            "INSERT OR IGNORE INTO user_matiere (id_user, id_matiere) VALUES (?, ?)",
            (row['id'], row['id_matiere'])
        )

    conn.commit()


def seed_profs():
    """S'assure que les 4 profs + admin existent avec bons rôles et matières."""
    conn = get_db()

    # admin — INSERT OR IGNORE puis UPDATE pour garantir role=admin
    conn.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, role, nom_affiche) VALUES (?, ?, 'admin', 'Administrateur')",
        ('admin', generate_password_hash('edutrack2024'))
    )
    conn.execute(
        "UPDATE users SET role='admin', nom_affiche='Administrateur' WHERE username='admin'"
    )

    # 4e matière
    conn.execute("INSERT OR IGNORE INTO matieres (nom, couleur) VALUES ('Français', '#8B5CF6')")
    conn.commit()

    mat = {row['nom']: row['id'] for row in conn.execute("SELECT id, nom FROM matieres").fetchall()}

    # (username, password, role, nom_affiche, [matieres])
    profs_data = [
        ('prof',          'Prof2024!',     'prof',    'M. Koffi',      ['Mathématiques']),
        ('prof_physique', 'Physique2024!', 'prof',    'M. Adama',      ['Physique']),
        ('prof_anglais',  'Anglais2024!',  'prof',    'Mme. Davies',   ['Anglais']),
        ('prof_francais', 'Francais2024!', 'prof',    'M. Mensah',     ['Français']),
    ]

    for username, password, role, nom_affiche, matieres_list in profs_data:
        existing = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if existing:
            uid = existing['id']
            conn.execute(
                "UPDATE users SET role=?, nom_affiche=? WHERE username=?",
                (role, nom_affiche, username)
            )
        else:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, nom_affiche) VALUES (?, ?, ?, ?)",
                (username, generate_password_hash(password), role, nom_affiche)
            )
            uid = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()['id']
        for mat_nom in matieres_list:
            id_mat = mat.get(mat_nom)
            if id_mat:
                conn.execute(
                    "INSERT OR IGNORE INTO user_matiere (id_user, id_matiere) VALUES (?, ?)",
                    (uid, id_mat)
                )

    # inscrit tous les élèves actifs en Français
    id_fr = mat.get('Français')
    if id_fr:
        for e in conn.execute("SELECT id FROM eleves WHERE actif=1").fetchall():
            conn.execute(
                "INSERT OR IGNORE INTO eleve_matiere (id_eleve, id_matiere) VALUES (?, ?)",
                (e['id'], id_fr)
            )

        # notes de démo si matière vide
        if conn.execute("SELECT COUNT(*) FROM notes WHERE id_matiere=?", (id_fr,)).fetchone()[0] == 0:
            eleves_map = {
                f"{row['prenom']} {row['nom']}": row['id']
                for row in conn.execute("SELECT id, prenom, nom FROM eleves").fetchall()
            }
            for prenom_key, nom, dt, val, comm in NOTES_FRANCAIS_SEED:
                prenom = PRENOMS_REELS.get(prenom_key, prenom_key)
                eid = eleves_map.get(f"{prenom} {nom}")
                if eid:
                    conn.execute(
                        "INSERT INTO notes (id_eleve, id_matiere, valeur, date, commentaire) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (eid, id_fr, val, dt, comm)
                    )

    conn.commit()
