"""Fixed-capacity particle pool (structure of arrays).

Particles are never appended to growing lists: every pool allocates its arrays
once and recycles dead slots, so memory use is constant no matter how long the
simulation runs.
"""

from __future__ import annotations

import numpy as np


class ParticlePool:
    def __init__(self, capacity: int, fields: tuple[str, ...]) -> None:
        self.capacity = int(capacity)
        self.alive = np.zeros(self.capacity, bool)
        self.data: dict[str, np.ndarray] = {
            name: np.zeros(self.capacity, np.float32) for name in fields
        }

    def __getitem__(self, name: str) -> np.ndarray:
        return self.data[name]

    @property
    def count(self) -> int:
        return int(self.alive.sum())

    def spawn(self, n: int, **values) -> np.ndarray:
        """Activate up to *n* dead slots and initialise their fields.

        Values may be scalars or arrays of length >= n. Returns the indices
        that were activated (possibly fewer than n when the pool is full).
        """
        if n <= 0:
            return np.empty(0, np.int64)
        free = np.flatnonzero(~self.alive)[:n]
        k = free.size
        if k == 0:
            return free
        for name, v in values.items():
            arr = np.asarray(v, dtype=np.float32)
            self.data[name][free] = arr[:k] if arr.ndim else arr
        self.alive[free] = True
        return free

    def kill(self, mask: np.ndarray) -> None:
        self.alive &= ~mask

    def clear(self) -> None:
        self.alive.fill(False)
