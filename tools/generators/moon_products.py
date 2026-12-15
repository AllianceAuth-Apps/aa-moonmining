"""Random but realistic moon products, shared by the generator scripts."""

import random

ORE_TYPES = {
    4: {45490: "Zeolites", 45491: "Sylvite", 45492: "Bitumens", 45493: "Coesite"},
    8: {45494: "Cobaltite", 45495: "Euxenite", 45496: "Titanite", 45497: "Scheelite"},
    16: {45498: "Otavite", 45499: "Sperrylite", 45500: "Vanadinite", 45501: "Chromite"},
    32: {45502: "Carnotite", 45503: "Zircon", 45504: "Pollucite", 45506: "Cinnabar"},
    64: {45510: "Xenotime", 45511: "Monazite", 45512: "Loparite", 45513: "Ytterbite"},
}
"""Ore types by rarity class."""

RARITY_SHARES = {8: 0.50, 16: 0.35, 32: 0.04, 64: 0.01}
"""Share of moons containing at least one ore of a class. R4 fills the rest."""

ORES_PER_MOON = (3, 4)
MIN_AMOUNT_PERCENT = 10


def random_products() -> dict[int, float]:
    """Return random ore type IDs with their amounts, which add up to 1."""
    ore_type_ids = _random_ore_type_ids(random.choice(ORES_PER_MOON))
    amounts = _random_amounts(len(ore_type_ids))
    return dict(zip(ore_type_ids, amounts, strict=True))


def _random_ore_type_ids(count: int) -> list[int]:
    # The shares are per moon, so the chance per ore must be lower
    weights = {
        rarity: 1 - (1 - share) ** (1 / count)
        for rarity, share in RARITY_SHARES.items()
    }
    weights[4] = 1 - sum(weights.values())

    ore_type_ids = []
    for rarity in random.choices(list(weights), list(weights.values()), k=count):
        # Avoid duplicates within the class, as redrawing would favor rare classes
        unused = [id_ for id_ in ORE_TYPES[rarity] if id_ not in ore_type_ids]
        ore_type_ids.append(random.choice(unused))
    return ore_type_ids


def _random_amounts(count: int) -> list[float]:
    spare = 100 - count * MIN_AMOUNT_PERCENT
    cuts = [0, *sorted(random.randint(0, spare) for _ in range(count - 1)), spare]
    return [(MIN_AMOUNT_PERCENT + cuts[i + 1] - cuts[i]) / 100 for i in range(count)]


def replace_products(moon) -> None:
    """Replace all products of a moon with random ones."""
    from moonmining.models import EveOreType, MoonProduct

    moon.products.all().delete()
    for ore_type_id, amount in random_products().items():
        ore_type, _ = EveOreType.objects.get_or_create_esi(id=ore_type_id)
        MoonProduct.objects.create(moon=moon, ore_type=ore_type, amount=amount)
    moon.update_calculated_properties()
