import time

from sqlalchemy.exc import OperationalError

from services.settings import TENANTS
from services.worker.queue import process


def main():
    while True:
        try:
            worked = False
            for tenant in TENANTS:
                worked |= process(tenant)
            if not worked:
                time.sleep(0.25)
        except OperationalError:
            # A disconnected transaction leaves its lease available for recovery.
            time.sleep(1)


if __name__ == "__main__":
    main()
