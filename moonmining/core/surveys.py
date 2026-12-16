"""Parser for moon surveys pasted from the EVE client."""

import re
from itertools import pairwise
from typing import TypeAlias

from django.utils.translation import gettext as _

from moonmining.constants import CELESTIAL_IDS

_ROW_LENGTH = 7
_ORE_TYPE_ID_COLUMN = 3
_MOON_ID_COLUMN = 6
_SOLAR_SYSTEM_IDS = range(30_000_000, 40_000_000)

ParsedSurvey: TypeAlias = list[list[str]]
"""A parsed survey.

The row with the moon name, then one row per ore.
"""


class SurveyError(ValueError):
    """A survey text is invalid.

    The error message is for the user.
    """


def parse(text: str) -> list[ParsedSurvey]:
    """Split pasted survey text into one list of rows per moon.

    Raises:
        SurveyError: for the first problem found in the text
    """
    surveys = _parse(text)
    _check(surveys)
    return surveys


def _parse(text: str) -> list[ParsedSurvey]:
    # Discord turns tabs into spaces, so also split on 2+ spaces, but not in
    # tab-separated lines, where spaces can be part of a field.
    # Skip blank lines, else they would become empty product rows.
    lines = [
        re.split("\t" if "\t" in line else " {2,}", line.strip("\r"))
        for line in text.split("\n")
        if line.strip()
    ]

    # Skip the header row.
    if lines and lines[0][0] == "Moon":
        lines = lines[1:]

    if not lines:
        raise SurveyError(
            _("No moon survey found. Please paste the complete survey results.")
        )

    sub_lists = _find_lines_that_start_a_scan(lines)
    if not sub_lists or sub_lists[0] != 0:
        raise SurveyError(_("Ore rows found before the first moon name"))

    # Separate out individual surveys
    return [lines[start:end] for start, end in pairwise([*sub_lists, None])]


def _find_lines_that_start_a_scan(lines: list[list[str]]) -> list[int]:
    return [idx for idx, line in enumerate(lines) if line[0] != ""]


def _check(surveys: list[ParsedSurvey]) -> None:
    seen = set()
    for (moon_name, *_rest), *product_rows in surveys:
        if moon_name == "Moon":
            raise SurveyError(
                _(
                    "More than one header row found. "
                    "Please paste the results of one survey at a time."
                )
            )

        if moon_name in seen:
            raise SurveyError(
                _("%(moon)s: included more than once") % {"moon": moon_name}
            )
        seen.add(moon_name)

        if not product_rows:
            raise SurveyError(_("%(moon)s: no ores found") % {"moon": moon_name})

        seen_ore_ids = set()
        for row in product_rows:
            if not _is_valid_product_row(row):
                raise SurveyError(
                    _("%(moon)s: invalid row for %(ore)s")
                    % {"moon": moon_name, "ore": row[1]}
                )
            ore_type_id = int(row[_ORE_TYPE_ID_COLUMN])
            if ore_type_id in seen_ore_ids:
                raise SurveyError(
                    _("%(moon)s: %(ore)s included more than once")
                    % {"moon": moon_name, "ore": row[1]}
                )
            seen_ore_ids.add(ore_type_id)

        if len({int(row[_MOON_ID_COLUMN]) for row in product_rows}) > 1:
            raise SurveyError(
                _("%(moon)s: rows have different moon IDs") % {"moon": moon_name}
            )


def _is_valid_product_row(row: list[str]) -> bool:
    if len(row) < _ROW_LENGTH:
        return False
    try:
        quantity = float(row[2])
        ore_type_id, solar_system_id, planet_id, moon_id = map(int, row[3:_ROW_LENGTH])
    except ValueError:
        return False
    return (
        0 <= quantity <= 1
        and ore_type_id > 0
        and solar_system_id in _SOLAR_SYSTEM_IDS
        and planet_id in CELESTIAL_IDS
        and moon_id in CELESTIAL_IDS
    )
