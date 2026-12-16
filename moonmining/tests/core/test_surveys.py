from django.test import SimpleTestCase

from moonmining.core import surveys
from moonmining.tests.testdata.survey_data import fetch_survey_data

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


def _product(
    quantity: str = "0.19",
    ore_type_id: str = "45506",
    solar_system_id: str = "30002542",
    planet_id: str = "40161707",
    moon_id: str = "40161708",
) -> list[str]:
    return [
        "",
        "Cinnabar",
        quantity,
        ore_type_id,
        solar_system_id,
        planet_id,
        moon_id,
    ]


class TestParseText(SimpleTestCase):
    def test_should_parse_one_moon_with_header(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, PRODUCT_1B)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A, PRODUCT_1B]])

    def test_should_parse_two_moons_from_fixture(self):
        # given
        text = fetch_survey_data()[2]
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(len(parsed_surveys), 2)
        self.assertEqual(parsed_surveys[0][0], MOON_1)
        self.assertEqual(len(parsed_surveys[0]), 5)
        self.assertEqual(parsed_surveys[1][0], MOON_2)
        self.assertEqual(len(parsed_surveys[1]), 5)

    def test_should_parse_one_moon_without_header(self):
        # given
        text = _survey_text(MOON_1, PRODUCT_1A, PRODUCT_1B)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A, PRODUCT_1B]])

    def test_should_ignore_empty_first_line(self):
        # given
        text = _survey_text([""], MOON_1, PRODUCT_1A, PRODUCT_1B)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A, PRODUCT_1B]])

    def test_should_strip_windows_line_endings(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, line_end="\r\n")
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])

    def test_should_ignore_trailing_newline(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A) + "\n"
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])

    def test_should_ignore_blank_line_between_moons(self):
        # given
        text = _survey_text(MOON_1, PRODUCT_1A, [""], MOON_2, PRODUCT_2A)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A], [MOON_2, PRODUCT_2A]])

    def test_should_ignore_blank_line_before_header(self):
        # given
        text = _survey_text([""], HEADER, MOON_1, PRODUCT_1A)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])

    def test_should_return_moon_without_products_as_own_survey(self):
        # given
        text = _survey_text(HEADER, MOON_1, MOON_2, PRODUCT_2A)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1], [MOON_2, PRODUCT_2A]])

    def test_should_split_moons_with_same_name_row(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, MOON_1, PRODUCT_1B)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A], [MOON_1, PRODUCT_1B]])

    def test_should_raise_error_for_product_rows_before_first_moon(self):
        # given
        text = _survey_text(HEADER, PRODUCT_1A, MOON_2, PRODUCT_2A)
        # when/then
        with self.assertRaisesMessage(surveys.SurveyError, "before the first moon"):
            surveys._parse(text)

    def test_should_parse_space_separated_input(self):
        # given
        text = fetch_survey_data()[3]
        # when
        parsed_surveys = surveys._parse(text)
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

    def test_should_parse_input_separated_by_two_spaces(self):
        # given
        text = "  ".join(MOON_1) + "\n" + "  ".join(PRODUCT_1A)
        # when
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, PRODUCT_1A]])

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
        parsed_surveys = surveys._parse(text)
        # then
        self.assertEqual(parsed_surveys, [[MOON_1, product]])

    def test_should_raise_error_for_empty_input(self):
        # when/then
        with self.assertRaisesMessage(surveys.SurveyError, "No moon survey found"):
            surveys._parse("")

    def test_should_raise_error_for_header_only(self):
        # when/then
        with self.assertRaisesMessage(surveys.SurveyError, "No moon survey found"):
            surveys._parse(_survey_text(HEADER))


class TestCheck(SimpleTestCase):
    def test_should_accept_valid_surveys(self):
        # when/then
        surveys._check([[MOON_1, PRODUCT_1A, PRODUCT_1B], [MOON_2, PRODUCT_2A]])

    def test_should_accept_quantity_limits(self):
        for quantity in ("0", "1", "1.0"):
            with self.subTest(quantity=quantity):
                # when/then
                surveys._check([[MOON_1, _product(quantity=quantity)]])

    def test_should_accept_id_limits(self):
        cases = [
            {"solar_system_id": "30000000"},
            {"solar_system_id": "39999999"},
            {"planet_id": "40000000"},
            {"planet_id": "49999999"},
            {"moon_id": "40000000"},
            {"moon_id": "49999999"},
        ]
        for case in cases:
            with self.subTest(case):
                # when/then
                surveys._check([[MOON_1, _product(**case)]])

    def test_should_raise_error_for_moon_without_ores(self):
        # when/then
        with self.assertRaisesMessage(
            surveys.SurveyError, "Auga V - Moon 1: no ores found"
        ):
            surveys._check([[MOON_1], [MOON_2, PRODUCT_2A]])

    def test_should_raise_error_for_invalid_row(self):
        cases = [
            ("incomplete row", PRODUCT_1A[:-1]),
            ("quantity is not a number", _product(quantity="abc")),
            ("quantity is nan", _product(quantity="nan")),
            ("quantity below 0", _product(quantity="-0.1")),
            ("quantity above 1", _product(quantity="1.1")),
            ("ore type ID is not a number", _product(ore_type_id="abc")),
            ("ore type ID is 0", _product(ore_type_id="0")),
            ("solar system ID too low", _product(solar_system_id="29999999")),
            ("solar system ID too high", _product(solar_system_id="40000000")),
            ("planet ID too low", _product(planet_id="39999999")),
            ("planet ID too high", _product(planet_id="50000000")),
            ("moon ID too low", _product(moon_id="39999999")),
            ("moon ID too high", _product(moon_id="50000000")),
            ("moon ID is empty", _product(moon_id="")),
            ("moon ID is not a whole number", _product(moon_id="1.5")),
        ]
        for name, row in cases:
            with (
                self.subTest(name),
                # when/then
                self.assertRaisesMessage(
                    surveys.SurveyError, "Auga V - Moon 1: invalid row for Cinnabar"
                ),
            ):
                surveys._check([[MOON_1, PRODUCT_1B, row]])

    def test_should_raise_error_for_rows_with_different_moon_ids(self):
        # when/then
        with self.assertRaisesMessage(
            surveys.SurveyError, "Auga V - Moon 1: rows have different moon IDs"
        ):
            surveys._check([[MOON_1, PRODUCT_1A, PRODUCT_2A]])

    def test_should_raise_error_for_ore_included_more_than_once(self):
        # when/then
        with self.assertRaisesMessage(
            surveys.SurveyError,
            "Auga V - Moon 1: Cinnabar included more than once",
        ):
            surveys._check([[MOON_1, PRODUCT_1A, PRODUCT_1B, PRODUCT_1A]])

    def test_should_raise_error_for_moon_included_more_than_once(self):
        # when/then
        with self.assertRaisesMessage(
            surveys.SurveyError, "Auga V - Moon 1: included more than once"
        ):
            surveys._check(
                [[MOON_1, PRODUCT_1A], [MOON_2, PRODUCT_2A], [MOON_1, PRODUCT_1B]]
            )

    def test_should_report_first_error_only(self):
        # when
        with self.assertRaises(surveys.SurveyError) as cm:
            surveys._check([[MOON_1], [MOON_2]])
        # then
        self.assertEqual(str(cm.exception), "Auga V - Moon 1: no ores found")


class TestParse(SimpleTestCase):
    def test_should_return_surveys_from_fixtures(self):
        for num, moon_count in ((2, 2), (3, 1)):
            with self.subTest(fixture=num):
                # when
                result = surveys.parse(fetch_survey_data()[num])
                # then
                self.assertEqual(len(result), moon_count)

    def test_should_raise_error_when_text_can_not_be_parsed(self):
        # when/then
        with self.assertRaisesMessage(surveys.SurveyError, "No moon survey found"):
            surveys.parse("")

    def test_should_raise_error_when_text_has_several_header_rows(self):
        # given
        text = _survey_text(HEADER, MOON_1, PRODUCT_1A, HEADER, MOON_2, PRODUCT_2A)
        # when/then
        with self.assertRaisesMessage(
            surveys.SurveyError, "More than one header row found"
        ):
            surveys.parse(text)

    def test_should_raise_error_when_survey_is_invalid(self):
        # when/then
        with self.assertRaisesMessage(surveys.SurveyError, "dummy: no ores found"):
            surveys.parse("dummy")
