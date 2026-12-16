import logging
from collections import defaultdict
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class EventBus:
    def __init__(self):
        self.listeners = defaultdict(list)

    def subscribe(self, event_name, callback):
        self.listeners[event_name].append(callback)

    def publish(self, event_name, data):
        event = {
            "name": event_name,
            "data": data,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        for callback in list(
            self.listeners[event_name]
        ):
            try:
                callback(event)
            except Exception:
                logger.exception(
                    "Event listener failed: %s",
                    event_name,
                )

        return event


event_bus = EventBus()