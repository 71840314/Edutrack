"""run.py — Point d'entrée de l'application EduTrack.

Application locale pour M. Koffi — pas de login requis.
"""

import os
from app import create_app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print("=" * 50)
    print("  EduTrack — Suivi de progression des élèves")
    print(f"  Ouvrez : http://localhost:{port}")
    print("=" * 50)
    app.run(debug=True, host='127.0.0.1', port=port)
