import threading
import time

class ExpiringList:
    def __init__(self):
        self._items = {}  # {value: timer}
        self._lock = threading.Lock()

    def append(self, value, ttl, callback=None):
        """
        Append a value with a time-to-live (ttl in seconds).
        Calls callback(value) when expired.
        """
        def expire():
            with self._lock:
                if value in self._items:
                    del self._items[value]
            if callback:
                callback(value)

        with self._lock:
            if value in self._items:
                self._items[value].cancel()  # reset if re-appended
            timer = threading.Timer(ttl, expire)
            self._items[value] = timer
            timer.start()

    def remove(self, value):
        """Remove value manually before expiration."""
        with self._lock:
            if value in self._items:
                self._items[value].cancel()
                del self._items[value]

    def list(self):
        """Return current items as a list."""
        with self._lock:
            return list(self._items.keys())

    def contains(self, value):
        """Check if value exists in list (not expired)."""
        with self._lock:
            return value in self._items

    def length(self):
        """Return number of current elements."""
        with self._lock:
            return len(self._items)

    def clear(self):
        """Clear all items and cancel timers."""
        with self._lock:
            for timer in self._items.values():
                timer.cancel()
            self._items.clear()
