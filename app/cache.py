from flask_caching import Cache

cache = Cache()


def _gv():
    """version globale — s'incrémente à chaque écriture en DB."""
    v = cache.get('_gv')
    return v if v is not None else 0


def bust():
    """invalide tous les caches de données sans toucher aux backups."""
    cache.set('_gv', _gv() + 1, timeout=86400 * 30)


def bust_sidebar(uid):
    """efface immédiatement le cache sidebar d'un user (badge notes attente)."""
    if uid:
        cache.delete(f'_sb_{uid}')
