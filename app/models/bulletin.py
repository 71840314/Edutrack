# Technique IB : Génération document dynamique — SC-6

from __future__ import annotations

import os
from datetime import datetime


class Bulletin:
    """Génère un bulletin de notes pour un élève au format PDF."""

    def __init__(self, eleve, commentaire_prof: str, periode: str) -> None:
        """Initialise le bulletin.

        Args:
            eleve: Instance Eleve concernée.
            commentaire_prof: Commentaire libre du professeur pour ce bulletin.
            periode: Période couverte (ex. 'Trimestre 1 - 2025/2026').
        """
        self.eleve = eleve
        self.commentaire_prof = commentaire_prof
        self.periode = periode

    def preparer_donnees(self, db, matieres_ids=None) -> dict:
        """Collecte et structure toutes les données nécessaires au bulletin.

        Récupère les notes par matière, calcule les moyennes et détermine
        la progression (hausse / stable / baisse) pour chaque matière.

        Args:
            db: Connexion SQLite active.

        Returns:
            Dictionnaire structuré prêt pour le template Jinja2 :
            {
                'eleve': dict,
                'periode': str,
                'commentaire': str,
                'matieres': [
                    {
                        'nom': str, 'couleur': str,
                        'notes': [{'valeur': float, 'date': str, 'commentaire': str}],
                        'moyenne': float,
                        'progression': 'hausse'|'stable'|'baisse'
                    }
                ],
                'moyenne_generale': float,
                'date_generation': str
            }
        """
        matieres = self.eleve.get_matieres(db)
        if matieres_ids:
            matieres = [m for m in matieres if m.id in matieres_ids]
        donnees_matieres = []
        toutes_notes = []

        for matiere in matieres:
            notes = self.eleve.get_notes(db, matiere.id)
            if not notes:
                continue

            valeurs = [n.valeur for n in notes]
            toutes_notes.extend(valeurs)
            moyenne = round(sum(valeurs) / len(valeurs), 2)

            # Détermination de la progression sur les 3 dernières notes
            progression = 'stable'
            if len(valeurs) >= 2:
                derniere = valeurs[-1]
                avant_derniere = valeurs[-2]
                if derniere > avant_derniere + 0.5:
                    progression = 'hausse'
                elif derniere < avant_derniere - 0.5:
                    progression = 'baisse'

            donnees_matieres.append({
                'nom': matiere.nom,
                'couleur': matiere.couleur,
                'notes': [
                    {'valeur': n.valeur, 'date': n.date, 'commentaire': n.commentaire}
                    for n in notes
                ],
                'moyenne': moyenne,
                'progression': progression,
            })

        moyenne_generale = (
            round(sum(toutes_notes) / len(toutes_notes), 2) if toutes_notes else 0.0
        )

        if matieres_ids and len(donnees_matieres) == 1:
            titre_bulletin = f"Bulletin — {donnees_matieres[0]['nom']}"
        elif matieres_ids and donnees_matieres:
            noms = ', '.join(m['nom'] for m in donnees_matieres)
            titre_bulletin = f"Bulletin — {noms}"
        else:
            titre_bulletin = "Bulletin général"

        return {
            'eleve': self.eleve.to_dict(),
            'periode': self.periode,
            'commentaire': self.commentaire_prof,
            'matieres': donnees_matieres,
            'moyenne_generale': moyenne_generale,
            'date_generation': datetime.now().strftime('%d/%m/%Y à %H:%M'),
            'titre_bulletin': titre_bulletin,
        }

    def generer_pdf(self, db, output_path: str, matieres_ids=None) -> str:
        """Génère le bulletin PDF à partir du template HTML.

        Charge le template templates/bulletins/template_pdf.html via Jinja2,
        y injecte les données du bulletin, puis génère le PDF avec WeasyPrint.

        Args:
            db: Connexion SQLite active.
            output_path: Chemin absolu de destination du fichier PDF.

        Returns:
            Chemin du fichier PDF généré.
        """
        from jinja2 import Environment, FileSystemLoader
        from xhtml2pdf import pisa

        donnees = self.preparer_donnees(db, matieres_ids=matieres_ids)

        templates_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')
        env = Environment(loader=FileSystemLoader(templates_dir))
        template = env.get_template('bulletins/template_pdf.html')

        html_rendu = template.render(**donnees)

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'wb') as f:
            result = pisa.CreatePDF(html_rendu, dest=f, encoding='utf-8')
        if result.err:
            raise RuntimeError(f"xhtml2pdf error: {result.err}")

        return output_path
