"""
Custom MinHeap implementation (no stdlib heapq used).
Supports insert, peek, extract_min, heapify up/down.
Items may be arbitrary comparable tuples such as (priority_rank, timestamp, id, payload)
or a key function may be supplied to compare entries cleanly.
"""
from typing import Any, Callable, Generic, List, Optional, TypeVar

T = TypeVar("T")


class MinHeap(Generic[T]):
    """Binary Min-Heap backed by a Python list."""

    def __init__(self, key: Optional[Callable[[T], Any]] = None) -> None:
        self._items: List[tuple[Any, int, T]] = []
        self._key = key
        self._counter = 0

    def __len__(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return len(self._items) == 0

    def insert(self, item: T) -> None:
        """Insert an element and restore the heap invariant via heapify_up."""
        priority = self._key(item) if self._key is not None else item
        entry = (priority, self._counter, item)
        self._counter += 1
        self._items.append(entry)
        self._heapify_up(len(self._items) - 1)

    def peek(self) -> T:
        """Return the minimum element without removing it."""
        if not self._items:
            raise IndexError("peek from an empty MinHeap")
        return self._items[0][2]

    def extract_min(self) -> T:
        """Remove and return the minimum element, restoring invariant via heapify_down."""
        if not self._items:
            raise IndexError("extract_min from an empty MinHeap")

        last_index = len(self._items) - 1
        if last_index == 0:
            return self._items.pop()[2]

        min_entry = self._items[0]
        self._items[0] = self._items.pop()
        self._heapify_down(0)
        return min_entry[2]

    def _compare(self, idx_a: int, idx_b: int) -> bool:
        """Return True if entry at idx_a has strictly smaller key than entry at idx_b."""
        key_a, seq_a, _ = self._items[idx_a]
        key_b, seq_b, _ = self._items[idx_b]
        if key_a != key_b:
            return key_a < key_b
        return seq_a < seq_b

    def _heapify_up(self, index: int) -> None:
        """Bubble element at index upward until parent <= element."""
        while index > 0:
            parent = (index - 1) // 2
            if self._compare(index, parent):
                self._items[index], self._items[parent] = (
                    self._items[parent],
                    self._items[index],
                )
                index = parent
            else:
                break

    def _heapify_down(self, index: int) -> None:
        """Push element at index downward until element <= both children."""
        size = len(self._items)
        while True:
            smallest = index
            left = 2 * index + 1
            right = 2 * index + 2

            if left < size and self._compare(left, smallest):
                smallest = left
            if right < size and self._compare(right, smallest):
                smallest = right

            if smallest != index:
                self._items[index], self._items[smallest] = (
                    self._items[smallest],
                    self._items[index],
                )
                index = smallest
            else:
                break

    def to_sorted_list(self) -> List[T]:
        """Drain a shallow copy into a sorted list without mutating this heap."""
        clone: MinHeap[T] = MinHeap(key=self._key)
        clone._items = list(self._items)
        clone._counter = self._counter
        result: List[T] = []
        while not clone.is_empty():
            result.append(clone.extract_min())
        return result
