"""A per-salon version token. Changing it makes every cached total for that salon stale at once."""
import uuid

from django.core.cache import cache


def _key(tenant_id):
    return f'salon-cache-version:{tenant_id}'


def version(tenant_id):
    key = _key(tenant_id)
    token = cache.get(key)
    if token is None:
        token = uuid.uuid4().hex
        cache.add(key, token, None)
        token = cache.get(key) or token
    return token


def bump(tenant_id):
    if tenant_id is not None:
        cache.set(_key(tenant_id), uuid.uuid4().hex, None)
