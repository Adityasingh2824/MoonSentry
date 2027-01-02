import os
import time

from sqlalchemy.exc import OperationalError

from services.settings import hosted
from services.store import workspaces
from services.worker.queue import process


def main():
    next_tick = 0
    while True:
        try:
            worked = False
            tenants = workspaces()
            if hosted() and os.environ.get("HOSTED_ADMIN_ENABLED", "true") == "true" and time.monotonic() >= next_tick:
                from services.api.hosted_admin import tick
                for tenant in tenants:
                    tick(tenant)
                next_tick = time.monotonic()+5
            for tenant in tenants:
                worked |= process(tenant)
            if not worked:
                time.sleep(0.25)
        except OperationalError:
            # A disconnected transaction leaves its lease available for recovery.
            time.sleep(1)


if __name__ == "__main__":
    main()
