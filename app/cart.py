import os
import uuid

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
r = redis.from_url(REDIS_URL, decode_responses=True)

CART_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days
CART_COOKIE_NAME = "forgecart_cart_id"


def new_cart_id() -> str:
    return uuid.uuid4().hex


def _key(cart_id: str) -> str:
    return f"cart:{cart_id}"


def add_item(cart_id: str, product_id: int, qty: int = 1) -> None:
    key = _key(cart_id)
    r.hincrby(key, product_id, qty)
    r.expire(key, CART_TTL_SECONDS)


def set_item(cart_id: str, product_id: int, qty: int) -> None:
    key = _key(cart_id)
    if qty <= 0:
        r.hdel(key, product_id)
    else:
        r.hset(key, product_id, qty)
    r.expire(key, CART_TTL_SECONDS)


def remove_item(cart_id: str, product_id: int) -> None:
    r.hdel(_key(cart_id), product_id)


def get_items(cart_id: str) -> dict:
    """Returns {product_id: qty} with int keys/values."""
    raw = r.hgetall(_key(cart_id))
    return {int(k): int(v) for k, v in raw.items()}


def clear(cart_id: str) -> None:
    r.delete(_key(cart_id))
