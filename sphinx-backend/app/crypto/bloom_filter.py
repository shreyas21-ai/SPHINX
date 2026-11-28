"""
BloomFilter — Probabilistic Set Membership Screening Layer for Searchable Encryption.
Fulfills Requirement 9 (Bloom-filter fuzzy search pre-screening layer).

Provides a space-efficient, zero-false-negative filter to test whether a query
keyword or n-gram potentially exists in an encrypted record's index before executing
database lookups.

Uses the Kirsch-Mitzenmacher double-hashing technique:
    h_i(x) = (h1(x) + i * h2(x)) mod m
derived from a single SHA-256 digest.
"""

from __future__ import annotations
import hashlib
import base64
import math
from typing import Iterable, Optional


class BloomFilter:
    """
    In-memory and serializable Bloom Filter for candidate keyword pre-screening.
    """

    def __init__(self, size_bits: int = 1024, num_hashes: int = 5, bit_array: Optional[bytearray] = None):
        if size_bits <= 0 or (size_bits % 8 != 0):
            # Align to full bytes
            size_bits = ((size_bits + 7) // 8) * 8
        self.size_bits = size_bits
        self.num_hashes = num_hashes
        self.size_bytes = size_bits // 8

        if bit_array is not None:
            if len(bit_array) != self.size_bytes:
                raise ValueError(f"bit_array length {len(bit_array)} does not match size_bytes {self.size_bytes}")
            self.bits = bytearray(bit_array)
        else:
            self.bits = bytearray(self.size_bytes)

        self._items_count = 0

    def _get_hashes(self, item: str) -> list[int]:
        """
        Derives `num_hashes` distinct bit indices using Kirsch-Mitzenmacher
        double-hashing from a single SHA-256 digest of normalized item.
        """
        item_bytes = item.strip().lower().encode('utf-8')
        digest = hashlib.sha256(item_bytes).digest()

        # Split 32-byte digest into two 64-bit integers
        h1 = int.from_bytes(digest[:8], byteorder='big')
        h2 = int.from_bytes(digest[8:16], byteorder='big')
        if h2 == 0:
            h2 = 1

        indices = []
        for i in range(self.num_hashes):
            idx = (h1 + i * h2) % self.size_bits
            indices.append(idx)
        return indices

    def add(self, item: str) -> None:
        """Adds a keyword or token to the Bloom filter."""
        for bit_index in self._get_hashes(item):
            byte_idx = bit_index // 8
            bit_in_byte = bit_index % 8
            self.bits[byte_idx] |= (1 << bit_in_byte)
        self._items_count += 1

    def add_all(self, items: Iterable[str]) -> None:
        """Adds multiple keywords or tokens to the Bloom filter."""
        for item in items:
            self.add(item)

    def contains(self, item: str) -> bool:
        """
        Tests whether an item might be in the set.
        Returns False -> item is DEFINITELY NOT in the set (0% false negatives).
        Returns True  -> item is PROBABLY in the set (subject to false positive rate).
        """
        for bit_index in self._get_hashes(item):
            byte_idx = bit_index // 8
            bit_in_byte = bit_index % 8
            if not (self.bits[byte_idx] & (1 << bit_in_byte)):
                return False
        return True

    def __contains__(self, item: str) -> bool:
        return self.contains(item)

    def to_bytes(self) -> bytes:
        """Returns raw byte representation of the filter."""
        return bytes(self.bits)

    def to_base64(self) -> str:
        """Serializes filter to base64 string for JSON transmission or DB storage."""
        return base64.b64encode(self.bits).decode('ascii')

    @classmethod
    def from_base64(cls, b64_str: str, size_bits: int = 1024, num_hashes: int = 5) -> BloomFilter:
        """Deserializes a BloomFilter from base64 string."""
        raw_bytes = base64.b64decode(b64_str.encode('ascii'))
        return cls(size_bits=size_bits, num_hashes=num_hashes, bit_array=bytearray(raw_bytes))

    def estimate_false_positive_rate(self) -> float:
        """
        Calculates theoretical false positive probability:
            p = (1 - e^(-k * n / m))^k
        """
        m = self.size_bits
        k = self.num_hashes
        n = max(self._items_count, 1)
        return (1.0 - math.exp(-k * n / m)) ** k

