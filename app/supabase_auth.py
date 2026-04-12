"""app/supabase_auth.py — Wrapper Supabase Auth Admin API via httpx."""

import os
import pathlib
import httpx
from dotenv import load_dotenv

_ENV_PATH = pathlib.Path(__file__).resolve().parent.parent / '.env'
load_dotenv(_ENV_PATH, override=True)

SUPABASE_URL = os.environ.get('SUPABASE_URL', '').rstrip('/')
SERVICE_KEY  = os.environ.get('SUPABASE_SERVICE_ROLE_KEY', '')

_ADMIN_HEADERS = {
    'apikey':        SERVICE_KEY,
    'Authorization': f'Bearer {SERVICE_KEY}',
    'Content-Type':  'application/json',
}


def _admin(method, path, **kwargs):
    url = f"{SUPABASE_URL}/auth/v1{path}"
    r = httpx.request(method, url, headers=_ADMIN_HEADERS, timeout=10, **kwargs)
    r.raise_for_status()
    return r.json()


def create_user(email, password, metadata=None):
    """Crée un user dans auth.users, retourne l'objet user."""
    payload = {'email': email, 'password': password, 'email_confirm': True}
    if metadata:
        payload['user_metadata'] = metadata
    return _admin('POST', '/admin/users', json=payload)


def update_user_password(auth_id, new_password):
    return _admin('PUT', f'/admin/users/{auth_id}', json={'password': new_password})


def delete_user(auth_id):
    return _admin('DELETE', f'/admin/users/{auth_id}')


def sign_in(email, password):
    """Login utilisateur, retourne access_token + user ou None."""
    url = f"{SUPABASE_URL}/auth/v1/token?grant_type=password"
    r = httpx.post(url, headers={
        'apikey':       SERVICE_KEY,
        'Content-Type': 'application/json',
    }, json={'email': email, 'password': password}, timeout=10)
    if r.status_code != 200:
        return None
    return r.json()
