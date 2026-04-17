"""reset_admin.py — réinitialise le mot de passe du compte admin.

Usage:
    python reset_admin.py
    python reset_admin.py <nouveau_mdp>
"""

import sys
import pathlib
import os
from dotenv import load_dotenv

load_dotenv(pathlib.Path(__file__).parent / '.env', override=True)

# charge le module supabase_auth depuis app/
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from app.supabase_auth import update_user_password
from app.db import get_db

# auth_id de l'admin (hardcodé pour sécurité)
ADMIN_AUTH_ID = 'ab2c9e77-6f1b-4503-b406-1d5615c7fc89'
ADMIN_USERNAME = 'admin'


def main():
    if len(sys.argv) > 1:
        new_pwd = sys.argv[1]
    else:
        import getpass
        new_pwd = getpass.getpass("Nouveau mot de passe admin : ")
        confirm  = getpass.getpass("Confirmer : ")
        if new_pwd != confirm:
            print("Erreur : les mots de passe ne correspondent pas.")
            sys.exit(1)

    if len(new_pwd) < 6:
        print("Erreur : mot de passe trop court (6 caractères min).")
        sys.exit(1)

    print(f"Mise à jour du mot de passe pour '{ADMIN_USERNAME}'...")
    try:
        update_user_password(ADMIN_AUTH_ID, new_pwd)
        print("OK — mot de passe réinitialisé.")
        print(f"   Identifiant : {ADMIN_USERNAME}")
        print(f"   Mot de passe : {new_pwd}")
    except Exception as e:
        print(f"Erreur : {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
