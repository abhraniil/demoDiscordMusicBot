"""Per-server song queue. Pure logic, no Discord or network code, so it can be unit tested."""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Deque, Generic, List, Optional, TypeVar

T = TypeVar("T")


class LoopMode(str, Enum):
    OFF = "off"
    TRACK = "track"
    QUEUE = "queue"


@dataclass
class _State(Generic[T]):
    current: Optional[T] = None


class MusicQueue(Generic[T]):
    """Upcoming songs plus the one that is playing.

    `advance()` moves to the next song and respects the loop mode:
    - OFF: the current song is dropped.
    - TRACK: the current song plays again.
    - QUEUE: the current song goes to the back of the queue.
    """

    def __init__(self, max_size: int = 500) -> None:
        self._upcoming: Deque[T] = deque()
        self._state: _State[T] = _State()
        self.loop = LoopMode.OFF
        self.max_size = max_size

    # ---- reading ---------------------------------------------------------

    @property
    def current(self) -> Optional[T]:
        return self._state.current

    @property
    def upcoming(self) -> List[T]:
        return list(self._upcoming)

    def __len__(self) -> int:
        return len(self._upcoming)

    def is_empty(self) -> bool:
        return not self._upcoming

    # ---- changing --------------------------------------------------------

    def add(self, item: T) -> int:
        """Adds a song to the end. Returns its 1-based position. Raises QueueFull."""
        if len(self._upcoming) >= self.max_size:
            raise QueueFull(self.max_size)
        self._upcoming.append(item)
        return len(self._upcoming)

    def add_many(self, items: List[T]) -> int:
        """Adds as many songs as fit. Returns how many were added."""
        room = self.max_size - len(self._upcoming)
        accepted = items[: max(room, 0)]
        self._upcoming.extend(accepted)
        return len(accepted)

    def advance(self) -> Optional[T]:
        """Finishes the current song and returns the next one (or None)."""
        finished = self._state.current
        if finished is not None:
            if self.loop is LoopMode.TRACK:
                return finished
            if self.loop is LoopMode.QUEUE:
                self._upcoming.append(finished)
        self._state.current = self._upcoming.popleft() if self._upcoming else None
        return self._state.current

    def skip(self) -> None:
        """Makes the next `advance()` move on even when looping the current song."""
        if self.loop is LoopMode.TRACK:
            self._state.current = None

    def drop_current(self) -> None:
        """Forgets the current song so no loop mode brings it back (used when it can't be played)."""
        self._state.current = None

    def remove(self, position: int) -> T:
        """Removes the song at a 1-based position. Raises IndexError."""
        if not 1 <= position <= len(self._upcoming):
            raise IndexError(position)
        self._upcoming.rotate(-(position - 1))
        item = self._upcoming.popleft()
        self._upcoming.rotate(position - 1)
        return item

    def move(self, source: int, target: int) -> T:
        """Moves a song from one 1-based position to another. Raises IndexError."""
        item = self.remove(source)
        target = min(max(target, 1), len(self._upcoming) + 1)
        self._upcoming.insert(target - 1, item)
        return item

    def shuffle(self) -> None:
        items = list(self._upcoming)
        random.shuffle(items)
        self._upcoming = deque(items)

    def clear_upcoming(self) -> int:
        """Empties the queue but keeps the current song. Returns how many songs were removed."""
        count = len(self._upcoming)
        self._upcoming.clear()
        return count

    def clear(self) -> None:
        """Empties the queue and forgets the current song."""
        self._upcoming.clear()
        self._state.current = None


class QueueFull(Exception):
    def __init__(self, max_size: int) -> None:
        super().__init__(f"The queue is full ({max_size} songs).")
        self.max_size = max_size
