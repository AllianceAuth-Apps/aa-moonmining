from unittest.mock import patch

from django.test import SimpleTestCase

from moonmining.core import surveys
from moonmining.tests.testdata.survey_data import fetch_survey_data

MODULE_PATH = "moonmining.core.surveys"


HEADER = [
    "Moon",
    "Moon Product",
    "Quantity",
    "Ore TypeID",
    "SolarSystemID",
    "PlanetID",
    "MoonID",
]
MOON_1 = ["Auga V - Moon 1"]
PRODUCT_1A = ["", "Cinnabar", "0.19", "45506", "30002542", "40161707", "40161708"]
PRODUCT_1B = ["", "Cubic Bistot", "0.81", "46676", "30002542", "40161707", "40161708"]
MOON_2 = ["Auga V - Moon 2"]
PRODUCT_2A = ["", "Bitumens", "0.27", "45492", "30002542", "40161707", "40161709"]


def _survey_text(*rows: list[str], line_end: str = "\n") -> str:
    return line_end.join("\t".join(row) for row in rows)


class TestParse(SimpleTestCase):
    def test_should_parse_one_moon_with_header(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, PRODUCT_1B)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A, PRODUCT_1B]])
        self.assertEqual(error_name, "")

    def test_should_parse_two_moons_from_fixture(self):
        # given
        text = fetch_survey_data()[2]
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(len(parsed_surveys), 2)
        self.assertEqual(parsed_surveys[0][0], MOON_1)
        self.assertEqual(len(parsed_surveys[0]), 5)
        self.assertEqual(parsed_surveys[1][0], MOON_2)
        self.assertEqual(len(parsed_surveys[1]), 5)
        self.assertEqual(error_name, "")

    def test_should_parse_one_moon_without_header(self):
        # given
        text = _survey_text(MOON_1, PRODUCT_1A, PRODUCT_1B)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A, PRODUCT_1B]])
        self.assertEqual(error_name, "")

    def test_should_ignore_empty_first_line(self):
        # given
        text = _survey_text([""], MOON_1, PRODUCT_1A, PRODUCT_1B)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A, PRODUCT_1B]])
        self.assertEqual(error_name, "")

    def test_should_strip_windows_line_endings(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, line_end="\r\n")
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])
        self.assertEqual(error_name, "")

    def test_should_ignore_trailing_newline(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A) + "\n"
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])
        self.assertEqual(error_name, "")

    def test_should_ignore_blank_line_between_moons(self):
        # given
        text = _survey_text(MOON_1, PRODUCT_1A, [""], MOON_2, PRODUCT_2A)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A], [MOON_2, PRODUCT_2A]])
        self.assertEqual(error_name, "")

    def test_should_ignore_blank_line_before_header(self):
        # given
        text = _survey_text([""], HEADER, MOON_1, PRODUCT_1A)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])
        self.assertEqual(error_name, "")

    def test_should_return_moon_without_products_as_own_survey(self):
        # given
        text = _survey_text(HEADER, MOON_1, MOON_2, PRODUCT_2A)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1], [MOON_2, PRODUCT_2A]])
        self.assertEqual(error_name, "")

    def test_should_split_moons_with_same_name_row(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, MOON_1, PRODUCT_1B)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A], [MOON_1, PRODUCT_1B]])
        self.assertEqual(error_name, "")

    def test_should_drop_product_rows_before_first_moon(self):
        # given
        text = _survey_text(HEADER, PRODUCT_1A, MOON_2, PRODUCT_2A)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_2, PRODUCT_2A]])
        self.assertEqual(error_name, "")

    def test_should_parse_space_separated_input(self):
        # given
        text = fetch_survey_data()[3]
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(len(parsed_surveys), 1)
        moon_row, *product_rows = parsed_surveys[0]
        self.assertEqual(moon_row, ["Helgatild IX - Moon 12"])
        self.assertEqual(
            product_rows[0],
            [
                "",
                "Euxenite",
                "0.111999601126",
                "45495",
                "30002063",
                "40131683",
                "40131695",
            ],
        )
        self.assertEqual(len(product_rows), 3)
        self.assertEqual(error_name, "")

    def test_should_parse_input_separated_by_two_spaces(self):
        # given
        text = "  ".join(MOON_1) + "\n" + "  ".join(PRODUCT_1A)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])
        self.assertEqual(error_name, "")

    def test_should_keep_spaces_inside_tab_separated_fields(self):
        # given
        product = [
            "",
            "Cinnabar",
            "0.19  ",
            "45506",
            "30002542",
            "40161707",
            "40161708",
        ]
        text = _survey_text(MOON_1, product)
        # when
        parsed_surveys, error_name = surveys.parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, product]])
        self.assertEqual(error_name, "")

    def test_should_return_no_surveys_for_empty_input(self):
        # when
        parsed_surveys, error_name = surveys.parse("")
        # then
        self.assertEqual(parsed_surveys, [])
        self.assertEqual(error_name, "")

    def test_should_return_no_surveys_for_header_only(self):
        # when
        parsed_surveys, error_name = surveys.parse(_survey_text(HEADER))
        # then
        self.assertEqual(parsed_surveys, [])
        self.assertEqual(error_name, "")

    @patch(MODULE_PATH + ".logger", spec=True)
    def test_should_report_error_when_input_is_not_a_string(self, mock_logger):
        # when
        parsed_surveys, error_name = surveys.parse(None)
        # then
        self.assertEqual(parsed_surveys, [])
        self.assertEqual(error_name, "AttributeError")
        self.assertTrue(mock_logger.warning.called)
