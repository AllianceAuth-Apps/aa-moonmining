"""Generate many moons with random products for load testing."""

import concurrent.futures
import csv
import random
from pathlib import Path

from moon_products import replace_products

from app_utils.scripts import start_django

start_django()

MAX_MOONS = 100


def main():
    from django.contrib.auth.models import User
    from django.utils.timezone import now
    from eveuniverse.core.esitools import is_esi_online
    from eveuniverse.models import EveMoon

    from moonmining.models import Moon

    def create_moon(moon_id):
        eve_moon, _ = EveMoon.objects.get_or_create_esi(id=moon_id)
        moon, created = Moon.objects.get_or_create(
            eve_moon=eve_moon,
            defaults={
                "products_updated_at": now(),
                "products_updated_by": random_user,
            },
        )
        if created:
            replace_products(moon)

    print(f"Generating {MAX_MOONS} moons...")
    data_path = Path(__file__).parent / "moon_ids.csv"
    with data_path.open("r", encoding="utf-8") as fp:
        csv_reader = csv.reader(fp)
        moon_ids = [int(obj[0]) for obj in csv_reader]
    random_user = User.objects.order_by("?").first()

    if not is_esi_online():
        print("ESI is offline - aborting")
        return

    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        executor.map(create_moon, random.sample(moon_ids, k=MAX_MOONS))

    print()
    print(f"{MAX_MOONS} moons generated.")


if __name__ == "__main__":
    main()
