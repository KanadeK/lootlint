"""Small, stable pseudo-random generator used for cross-version replay."""

from __future__ import annotations

MASK_64 = (1 << 64) - 1
UINT64_RANGE = 1 << 64


def _mix64(value: int) -> int:
    value &= MASK_64
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & MASK_64
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & MASK_64
    return (value ^ (value >> 31)) & MASK_64


def derive_seed(base_seed: int, stream: int) -> int:
    """Derive a stable independent stream seed from a base seed and index."""

    return _mix64((base_seed & MASK_64) ^ _mix64(stream + 0x9E3779B97F4A7C15))


class StableRandom:
    """SplitMix64 with unbiased bounded integers and a documented state."""

    __slots__ = ("_state",)

    def __init__(self, seed: int) -> None:
        self._state = seed & MASK_64

    def next_u64(self) -> int:
        """Return the next unsigned 64-bit value."""

        self._state = (self._state + 0x9E3779B97F4A7C15) & MASK_64
        return _mix64(self._state)

    def randbelow(self, bound: int) -> int:
        """Return an unbiased integer in ``[0, bound)``."""

        if bound <= 0:
            msg = "bound must be positive"
            raise ValueError(msg)
        limit = UINT64_RANGE - (UINT64_RANGE % bound)
        while True:
            value = self.next_u64()
            if value < limit:
                return value % bound

    def randint(self, lower: int, upper: int) -> int:
        """Return an integer in the inclusive range ``[lower, upper]``."""

        if upper < lower:
            msg = "upper must be greater than or equal to lower"
            raise ValueError(msg)
        return lower + self.randbelow(upper - lower + 1)
