from __future__ import annotations

import json
import queue
import threading
from collections import defaultdict
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, list[queue.Queue[str]]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, channel: str) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue()
        with self._lock:
            self._subscribers[channel].append(q)
        return q

    def unsubscribe(self, channel: str, q: queue.Queue[str]) -> None:
        with self._lock:
            if channel in self._subscribers and q in self._subscribers[channel]:
                self._subscribers[channel].remove(q)

    def publish(self, channel: str, event: dict[str, Any]) -> None:
        payload = f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        with self._lock:
            subscribers = list(self._subscribers.get(channel, []))
        for subscriber in subscribers:
            subscriber.put(payload)
