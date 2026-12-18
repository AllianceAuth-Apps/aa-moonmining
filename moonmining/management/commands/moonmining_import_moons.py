"""Import moons from a CSV file."""

import csv
from collections import defaultdict
from pathlib import Path

from typing_extensions import override

from django.core.management.base import BaseCommand, CommandError
from esi.exceptions import (
    ESIBucketLimitException,
    ESIErrorLimitException,
    HTTPError,
)
from eveuniverse.core.esitools import is_esi_online
from eveuniverse.models import EveMoon

from allianceauth.services.hooks import get_extension_logger

from moonmining.constants import CELESTIAL_IDS
from moonmining.core.extractions import CalculatedMoonProduct
from moonmining.models import EveOreType, Moon, MoonProduct

logger = get_extension_logger(__name__)


class Command(BaseCommand):
    """Import moons from a CSV file."""

    help = "Import moons from a file in CSV format."

    @override
    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            help=(
                "Path of the CSV file to be imported. "
                'e.g.: "moons.csv" or "/path/to/moons.csv"'
            ),
        )
        parser.add_argument(
            "--overwrite-existing",
            action="store_true",
            help="When set will overwrite existing moon surveys",
        )
        parser.add_argument(
            "--disable-esi-check",
            action="store_true",
            help="When set script will not check if ESI is online",
        )

    @override
    def handle(self, *args, **options):
        if not options["disable_esi_check"] and not is_esi_online():
            raise CommandError("ESI is offline. Aborting")

        path = Path(options["path"])
        if not path.exists():
            raise CommandError(f"Could not find a file with the path: {path.resolve()}")

        moons = self.read_moons(path)
        total = len(moons.keys())
        self.stdout.write(f"Read {total:,} moons from file.")
        if not options["overwrite_existing"]:
            found = self.remove_existing_moons(moons)
            if found > 0:
                self.stdout.write(
                    f"Skipping update of {found:,} moons with existing surveys."
                )

        total_2 = len(moons.keys())
        self.stdout.write(f"Starting update of {total_2:,} moons.")

        try:
            if self.add_missing_ores(moons):
                EveOreType.objects.update_current_prices()

            self.update_moons(moons)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("Aborted"))
            return

        self.stdout.write(self.style.SUCCESS("DONE"))

    def read_moons(self, input_file: Path) -> dict[int, list[CalculatedMoonProduct]]:
        """Read moon products from a CSV file.

        Aborts on the first invalid row, before anything is written,
        so a bad file never leaves moons with incomplete surveys.
        """
        self.stdout.write(f"Importing moons from: {input_file} ...")
        moons: dict[int, list[CalculatedMoonProduct]] = defaultdict(list)
        with input_file.open("r", encoding="utf-8") as fp:
            csv_reader = csv.DictReader(fp)
            for row in csv_reader:
                try:
                    moon_id, product = _parse_row(row)
                    ore_type_id = product.ore_type_id
                    if any(p.ore_type_id == ore_type_id for p in moons[moon_id]):
                        raise ValueError(
                            f"ore {ore_type_id} is included more than once "
                            f"for moon {moon_id}"
                        )
                except ValueError as ex:
                    raise CommandError(
                        f"Invalid row in line {csv_reader.line_num}: {ex}"
                    ) from None

                moons[moon_id].append(product)

        if not moons:
            raise CommandError("Could not find any moons in the input file.")

        return moons

    def remove_existing_moons(
        self, moons: dict[int, list[CalculatedMoonProduct]]
    ) -> int:
        """Remove moons that already have products and return their count."""
        existing = set(
            Moon.objects.filter(products__isnull=False).values_list(
                "eve_moon__id", flat=True
            )
        )
        overlapping = existing.intersection(moons.keys())
        removed = 0
        for moon_id in overlapping:
            del moons[moon_id]
            removed += 1

        return removed

    def add_missing_ores(self, moons: dict[int, list[CalculatedMoonProduct]]) -> bool:
        """Add missing ore types."""
        incoming = {p.ore_type_id for products in moons.values() for p in products}
        existing = set(EveOreType.objects.values_list("id", flat=True))
        missing = incoming - existing

        any_created = False
        for ore_type_id in missing:
            _, created = _get_or_create_esi(EveOreType, ore_type_id)
            any_created |= created

        return any_created

    def update_moons(self, moons: dict[int, list[CalculatedMoonProduct]]):
        """Update or create the moons and their products."""
        amount = len(moons)
        for completed, (eve_moon_id, products) in enumerate(moons.items(), start=1):
            eve_moon, _ = _get_or_create_esi(EveMoon, eve_moon_id)
            moon, _ = Moon.objects.get_or_create(eve_moon=eve_moon)

            product_objects = [
                MoonProduct(moon_id=moon.id, ore_type_id=p.ore_type_id, amount=p.amount)
                for p in products
            ]
            moon.update_products(product_objects)

            progress = round(completed / amount * 100, 1)
            self.stdout.write(f"Updated: {moon!s:30} [Progress: {progress}%]")
            logger.info(
                "Added survey for moon ID %d with import command", moon.eve_moon.id
            )


def _get_or_create_esi(model: type[EveMoon] | type[EveOreType], id: int):
    try:
        return model.objects.get_or_create_esi(id=id)
    except (HTTPError, ESIErrorLimitException, ESIBucketLimitException) as ex:
        reason = getattr(ex, "status_code", type(ex).__name__)
        raise CommandError(
            f"Failed to fetch {model.__name__} with ID {id} from ESI: {reason}"
        ) from ex


def _parse_row(row: dict) -> tuple[int, CalculatedMoonProduct]:
    parsers = {"moon_id": int, "ore_type_id": int, "amount": float}
    values = {}
    for field, parse in parsers.items():
        raw = row.get(field)
        if raw is None or raw == "":
            raise ValueError(f'missing field "{field}"')
        try:
            values[field] = parse(raw)
        except ValueError:
            raise ValueError(f'invalid value for "{field}": {raw!r}') from None

    moon_id = values["moon_id"]
    if moon_id not in CELESTIAL_IDS:
        raise ValueError(
            f'"moon_id" must be between {CELESTIAL_IDS[0]} '
            f"and {CELESTIAL_IDS[-1]}, got {moon_id}"
        )

    ore_type_id = values["ore_type_id"]
    if ore_type_id <= 0:
        raise ValueError(f'"ore_type_id" must be greater than 0, got {ore_type_id}')

    amount = values["amount"]
    # bulk_create skips the model validators; this check also rejects NaN
    if not 0.0 <= amount <= 1.0:
        raise ValueError(f'"amount" must be between 0 and 1, got {amount}')

    product = CalculatedMoonProduct(ore_type_id=ore_type_id, amount=amount)
    return moon_id, product
