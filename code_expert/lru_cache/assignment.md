# lru_cache (oop)

Human assignment: Can you implement a tiny LRU cache? class LRU(capacity) with get(k) returning the value or -1, and put(k,v) evicting the least-recently-used when full.

Spec: class LRU: __init__(capacity); get(k) -> value or -1 and marks k most-recent; put(k,v) inserts/updates, evicting least-recently-used beyond capacity.

Nova teacher (14B, labeled teacher - never the engine) lesson: Dict preserves insertion order: on access, pop and re-insert to mark recent; evict next(iter(d)) when over capacity.
