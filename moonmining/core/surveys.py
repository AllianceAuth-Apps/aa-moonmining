"""Parser for moon surveys pasted from the EVE client."""

from itertools import pairwise

from allianceauth.services.hooks import get_extension_logger

logger = get_extension_logger(__name__)


def parse(scans: str) -> tuple:
    """Split pasted survey text into one list of rows per moon."""
    surveys = []
    try:
        # Split into rows of tab-separated fields; strip "\r" from Windows
        # line endings and skip blank lines (e.g. a trailing newline),
        # else they would become empty product rows.
        lines = [
            line.strip("\r").split("\t") for line in scans.split("\n") if line.strip()
        ]

        # Find all groups of scans.
        if lines and lines[0][0] == "Moon":
            lines = lines[1:]

        sub_lists = _find_lines_that_start_a_scan(lines)

        # Separate out individual surveys
        for start, end in pairwise([*sub_lists, None]):
            surveys.append(lines[start:end])

    except (TypeError, ValueError, KeyError, AttributeError, IndexError) as ex:
        logger.warning(
            "An issue occurred while trying to parse the surveys", exc_info=True
        )
        error_name = type(ex).__name__

    else:
        error_name = ""
    return surveys, error_name


def _find_lines_that_start_a_scan(lines):
    return [idx for idx, line in enumerate(lines) if line[0] != ""]
