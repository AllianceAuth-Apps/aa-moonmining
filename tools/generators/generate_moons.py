"""Generate moons with refineries, extractions and mining ledgers for testing.

Existing moons keep their products. Use --reset to replace the products of all
existing moons in generate_moons.json, which includes moons from uploaded surveys.
"""

import argparse
import datetime as dt
import json
import random
from pathlib import Path

from faker import Faker
from moon_products import replace_products

from app_utils.scripts import start_django

start_django()

MAX_MOONS = 5
MAX_REFINERIES_PER_CORPORATION = 2
MAX_MINERS = 3
MAX_MINING_MONTHS = 3
MAX_MINING_ALTS_PER_MINER = 3
MAX_MINING_DAYS = 10
CORPORATIONS = [
    # corporation ID, CEO ID
    (1000127, 3019491),  # Guristas
    (1000134, 3004029),  # Blood Raiders
]

fake = Faker()


def main(reset: bool):
    from django.contrib.auth.models import User
    from django.db import transaction
    from django.utils.timezone import now
    from eveuniverse.models import EveEntity, EveMarketPrice, EveMoon, EveType

    from allianceauth.eveonline.models import EveCorporationInfo

    from moonmining.app_settings import MOONMINING_VOLUME_PER_MONTH
    from moonmining.models import (
        Extraction,
        ExtractionProduct,
        MiningLedgerRecord,
        Moon,
        Owner,
        Refinery,
    )

    def get_or_create_owner(corporation_id):
        try:
            corporation = EveCorporationInfo.objects.get(corporation_id=corporation_id)
        except EveCorporationInfo.DoesNotExist:
            corporation = EveCorporationInfo.objects.create_corporation(corporation_id)
        owner, _ = Owner.objects.get_or_create(corporation=corporation)
        return owner

    def generate_extraction(refinery, chunk_arrival_at, started_by, status):
        extraction = Extraction.objects.create(
            refinery=refinery,
            chunk_arrival_at=chunk_arrival_at,
            auto_fracture_at=chunk_arrival_at + dt.timedelta(hours=4),
            started_by=started_by,
            started_at=chunk_arrival_at - dt.timedelta(days=14),
            status=status,
        )
        for product in refinery.moon.products.all():
            ExtractionProduct.objects.create(
                extraction=extraction,
                ore_type=product.ore_type,
                volume=MOONMINING_VOLUME_PER_MONTH * product.amount,
            )
        return extraction

    def generate_refinery(moon, owner, ceo):
        """Create a refinery and return its extractions."""
        print(f"Creating refinery of {owner} for moon: {moon}")
        refinery = Refinery.objects.create(
            id=moon.eve_moon.id,
            name=fake.city(),
            moon=moon,
            owner=owner,
            eve_type=refinery_type,
        )
        return [
            generate_extraction(
                refinery=refinery,
                chunk_arrival_at=now() + dt.timedelta(days=days),
                started_by=ceo,
                status=status,
            )
            for days, status in [
                (random.randint(7, 30), Extraction.Status.STARTED),
                (-random.randint(7, 30), Extraction.Status.CANCELED),
                (-random.randint(7, 30), Extraction.Status.COMPLETED),
            ]
        ]

    def generate_mining_ledger(owners):
        for refinery in Refinery.objects.filter(owner__in=owners):
            for user in User.objects.order_by("?"):
                for character_ownership in user.character_ownerships.select_related(
                    "character"
                ).all()[:MAX_MINING_ALTS_PER_MINER]:
                    character, _ = EveEntity.objects.get_or_create_esi(
                        id=character_ownership.character.character_id
                    )
                    corporation, _ = EveEntity.objects.get_or_create_esi(
                        id=character_ownership.character.corporation_id
                    )
                    all_days = sorted(
                        [now() - dt.timedelta(days=day) for day in range(31 * 4)]
                    )
                    for day in random.sample(all_days, k=MAX_MINING_DAYS):
                        for ore_type_id in refinery.moon.products.values_list(
                            "ore_type_id", flat=True
                        ):
                            MiningLedgerRecord.objects.create(
                                refinery=refinery,
                                day=day,
                                character=character,
                                ore_type_id=ore_type_id,
                                corporation=corporation,
                                quantity=random.randint(10000, 100000),
                                user=user,
                            )

    data_path = Path(__file__).parent / "generate_moons.json"
    with data_path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    moon_ids = [int(obj["moon_id"]) for obj in data["moons"]]

    print(f"Generating {MAX_MOONS} moons...")
    random_user = User.objects.order_by("?").first()
    my_moons = []
    if reset:
        existing_moons = Moon.objects.filter(eve_moon_id__in=moon_ids)
        print(f"Replacing products of {len(existing_moons)} existing moons...")
        with transaction.atomic():
            for moon in existing_moons:
                replace_products(moon)
    for moon_id in random.sample(moon_ids, k=MAX_MOONS):
        print(f"Creating moon {moon_id}")
        eve_moon, _ = EveMoon.objects.get_or_create_esi(id=moon_id)
        moon, created = Moon.objects.get_or_create(
            eve_moon=eve_moon,
            defaults={
                "products_updated_at": now(),
                "products_updated_by": random_user,
            },
        )
        my_moons.append(moon)
        if created:
            replace_products(moon)
    print(f"Generating {MAX_REFINERIES_PER_CORPORATION} refineries per corporation...")
    refinery_type, _ = EveType.objects.get_or_create_esi(id=35835)
    owners = [get_or_create_owner(corporation_id) for corporation_id, _ in CORPORATIONS]
    # Delete for all owners first, so that their moons are free again
    Refinery.objects.filter(owner__in=owners).delete()
    free_moons = list(
        Moon.objects.filter(
            pk__in=[moon.pk for moon in my_moons], refinery__isnull=True
        ).order_by("?")
    )
    my_extractions = []
    for owner, (_, ceo_id) in zip(owners, CORPORATIONS, strict=True):
        ceo, _ = EveEntity.objects.get_or_create_esi(id=ceo_id)
        for _ in range(MAX_REFINERIES_PER_CORPORATION):
            if not free_moons:
                print(f"No free moon left for a refinery of {owner}")
                break
            my_extractions += generate_refinery(free_moons.pop(), owner, ceo)

    print("Generating mining ledger...")
    generate_mining_ledger(owners)

    print("Updating calculated properties...")
    EveMarketPrice.objects.update_from_esi()
    for moon in my_moons:
        moon.update_calculated_properties()
    for extraction in my_extractions:
        extraction.update_calculated_properties()
    print("DONE")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate moons for testing.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="replace the products of all existing moons in generate_moons.json",
    )
    main(reset=parser.parse_args().reset)
