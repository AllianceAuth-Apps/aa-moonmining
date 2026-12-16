import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import CommandError, call_command
from eveuniverse.tests.testdata.factories_2 import EveMoonFactory

from app_utils.testing import NoSocketsTestCase

from moonmining.models import Moon
from moonmining.tests.testdata.factories import (
    MoonAsteroidsTypeFactory,
    MoonFactory,
    MoonProductFactory,
    random_percentages,
)

MODULE_PATH = "moonmining.management.commands.moonmining_import_moons"


class TestImportMoons(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.import_file = (
            Path(__file__).parent.parent / "testdata" / "moons_for_import.csv"
        )
        EveMoonFactory(id=40161708)
        EveMoonFactory(id=40161709)
        MoonAsteroidsTypeFactory(id=45506)
        MoonAsteroidsTypeFactory(id=46676)
        MoonAsteroidsTypeFactory(id=46678)
        MoonAsteroidsTypeFactory(id=46689)
        MoonAsteroidsTypeFactory(id=45492)
        MoonAsteroidsTypeFactory(id=45494)

    def setUp(self) -> None:
        self.out = StringIO()

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_create_moons(self):
        # when
        call_command("moonmining_import_moons", str(self.import_file), stdout=self.out)

        # then
        m1: Moon = Moon.objects.get(pk=40161708)
        self.assertIsNone(m1.products_updated_by)
        self.assertTrue(m1.products_updated_at)
        self.assertEqual(m1.products.count(), 4)
        self.assertEqual(m1.products.get(ore_type_id=45506).amount, 0.19)
        self.assertEqual(m1.products.get(ore_type_id=46676).amount, 0.23)
        self.assertEqual(m1.products.get(ore_type_id=46678).amount, 0.25)
        self.assertEqual(m1.products.get(ore_type_id=46689).amount, 0.33)

        m2: Moon = Moon.objects.get(pk=40161709)
        self.assertIsNone(m2.products_updated_by)
        self.assertTrue(m2.products_updated_at)
        self.assertEqual(m2.products.count(), 4)
        self.assertEqual(m2.products.get(ore_type_id=45492).amount, 0.27)
        self.assertEqual(m2.products.get(ore_type_id=45494).amount, 0.23)
        self.assertEqual(m2.products.get(ore_type_id=46676).amount, 0.21)
        self.assertEqual(m2.products.get(ore_type_id=46678).amount, 0.29)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_not_overwrite_existing_surveys(self):
        # given
        moon = MoonFactory(eve_moon__id=40161708, create_products=False)
        p = random_percentages(4)
        MoonProductFactory(moon=moon, ore_type__id=45506, amount=p[0])
        MoonProductFactory(moon=moon, ore_type__id=46676, amount=p[1])
        MoonProductFactory(moon=moon, ore_type__id=46678, amount=p[2])
        MoonProductFactory(moon=moon, ore_type__id=46689, amount=p[3])
        # when
        call_command("moonmining_import_moons", str(self.import_file), stdout=self.out)

        # then
        m1: Moon = Moon.objects.get(pk=40161708)
        self.assertIsNone(m1.products_updated_by)
        self.assertTrue(m1.products_updated_at)
        self.assertEqual(m1.products.count(), 4)
        self.assertEqual(m1.products.get(ore_type_id=45506).amount, p[0])
        self.assertEqual(m1.products.get(ore_type_id=46676).amount, p[1])
        self.assertEqual(m1.products.get(ore_type_id=46678).amount, p[2])
        self.assertEqual(m1.products.get(ore_type_id=46689).amount, p[3])

        m2: Moon = Moon.objects.get(pk=40161709)
        self.assertIsNone(m2.products_updated_by)
        self.assertTrue(m2.products_updated_at)
        self.assertEqual(m2.products.count(), 4)
        self.assertEqual(m2.products.get(ore_type_id=45492).amount, 0.27)
        self.assertEqual(m2.products.get(ore_type_id=45494).amount, 0.23)
        self.assertEqual(m2.products.get(ore_type_id=46676).amount, 0.21)
        self.assertEqual(m2.products.get(ore_type_id=46678).amount, 0.29)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_update_moons_that_exist_but_have_no_survey(self):
        # given
        MoonFactory(eve_moon__id=40161708, create_products=False)
        # when
        call_command("moonmining_import_moons", str(self.import_file), stdout=self.out)

        # then
        m1: Moon = Moon.objects.get(pk=40161708)
        self.assertIsNone(m1.products_updated_by)
        self.assertTrue(m1.products_updated_at)
        self.assertEqual(m1.products.count(), 4)
        self.assertEqual(m1.products.get(ore_type_id=45506).amount, 0.19)
        self.assertEqual(m1.products.get(ore_type_id=46676).amount, 0.23)
        self.assertEqual(m1.products.get(ore_type_id=46678).amount, 0.25)
        self.assertEqual(m1.products.get(ore_type_id=46689).amount, 0.33)

        m2: Moon = Moon.objects.get(pk=40161709)
        self.assertIsNone(m2.products_updated_by)
        self.assertTrue(m2.products_updated_at)
        self.assertEqual(m2.products.count(), 4)
        self.assertEqual(m2.products.get(ore_type_id=45492).amount, 0.27)
        self.assertEqual(m2.products.get(ore_type_id=45494).amount, 0.23)
        self.assertEqual(m2.products.get(ore_type_id=46676).amount, 0.21)
        self.assertEqual(m2.products.get(ore_type_id=46678).amount, 0.29)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_overwrite_existing_surveys_when_requested(self):
        # given
        moon = MoonFactory(eve_moon__id=40161708, create_products=False)
        p = random_percentages(4)
        MoonProductFactory(moon=moon, ore_type__id=45506, amount=p[0])
        MoonProductFactory(moon=moon, ore_type__id=46676, amount=p[1])
        MoonProductFactory(moon=moon, ore_type__id=46678, amount=p[2])
        MoonProductFactory(moon=moon, ore_type__id=46689, amount=p[3])
        # when
        call_command(
            "moonmining_import_moons",
            "--overwrite-existing",
            str(self.import_file),
            stdout=self.out,
        )

        # then
        m1: Moon = Moon.objects.get(pk=40161708)
        self.assertIsNone(m1.products_updated_by)
        self.assertTrue(m1.products_updated_at)
        self.assertEqual(m1.products.count(), 4)
        self.assertEqual(m1.products.get(ore_type_id=45506).amount, 0.19)
        self.assertEqual(m1.products.get(ore_type_id=46676).amount, 0.23)
        self.assertEqual(m1.products.get(ore_type_id=46678).amount, 0.25)
        self.assertEqual(m1.products.get(ore_type_id=46689).amount, 0.33)

        m2: Moon = Moon.objects.get(pk=40161709)
        self.assertIsNone(m2.products_updated_by)
        self.assertTrue(m2.products_updated_at)
        self.assertEqual(m2.products.count(), 4)
        self.assertEqual(m2.products.get(ore_type_id=45492).amount, 0.27)
        self.assertEqual(m2.products.get(ore_type_id=45494).amount, 0.23)
        self.assertEqual(m2.products.get(ore_type_id=46676).amount, 0.21)
        self.assertEqual(m2.products.get(ore_type_id=46678).amount, 0.29)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_when_input_file_not_found(self):
        # given
        import_file = Path(__file__).parent / "testdata" / "unknown_file.xyz"

        # when/then
        with self.assertRaises(CommandError):
            call_command("moonmining_import_moons", str(import_file), stdout=self.out)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: False)
    def test_should_abort_when_esi_is_offline(self):
        # when/then
        with self.assertRaises(CommandError):
            call_command(
                "moonmining_import_moons", str(self.import_file), stdout=self.out
            )

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: False)
    def test_should_import_when_esi_is_offline_and_check_is_disabled(self):
        # when
        call_command(
            "moonmining_import_moons",
            str(self.import_file),
            "--disable-esi-check",
            stdout=self.out,
        )

        # then
        self.assertSetEqual(
            set(Moon.objects.values_list("pk", flat=True)), {40161708, 40161709}
        )

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_when_file_has_no_valid_rows(self):
        # given
        with tempfile.TemporaryDirectory() as temp_dir:
            import_file = Path(temp_dir) / "moons.csv"
            import_file.write_text(
                "moon_id,ore_type_id\n40161708,45506\n", encoding="utf-8"
            )

            # when/then
            with self.assertRaises(CommandError):
                call_command(
                    "moonmining_import_moons", str(import_file), stdout=self.out
                )

    def _import_rows(self, rows: str):
        with tempfile.TemporaryDirectory() as temp_dir:
            import_file = Path(temp_dir) / "moons.csv"
            import_file.write_text(
                "moon_id,ore_type_id,amount\n" + rows, encoding="utf-8"
            )
            call_command("moonmining_import_moons", str(import_file), stdout=self.out)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_with_line_number_when_field_is_missing(self):
        # when/then
        with self.assertRaisesMessage(
            CommandError, 'Invalid row in line 3: missing field "amount"'
        ):
            self._import_rows("40161708,45506,0.19\n40161709,45492\n")

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_with_line_number_when_value_is_invalid(self):
        # when/then
        with self.assertRaisesMessage(
            CommandError, "Invalid row in line 3: invalid value for \"amount\": 'abc'"
        ):
            self._import_rows("40161708,45506,0.19\n40161709,45492,abc\n")

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_with_line_number_when_amount_is_out_of_range(self):
        # when/then
        with self.assertRaisesMessage(
            CommandError,
            'Invalid row in line 3: "amount" must be between 0 and 1, got nan',
        ):
            self._import_rows("40161708,45506,0.19\n40161709,45492,nan\n")

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_with_line_number_when_moon_id_is_out_of_range(self):
        for moon_id in (39999999, 50000000):
            with (
                self.subTest(moon_id=moon_id),
                # when/then
                self.assertRaisesMessage(
                    CommandError,
                    'Invalid row in line 3: "moon_id" must be between '
                    f"40000000 and 49999999, got {moon_id}",
                ),
            ):
                self._import_rows(f"40161708,45506,0.19\n{moon_id},45492,0.27\n")

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_with_line_number_when_ore_type_id_is_not_positive(self):
        for ore_type_id in (0, -1):
            with (
                self.subTest(ore_type_id=ore_type_id),
                # when/then
                self.assertRaisesMessage(
                    CommandError,
                    'Invalid row in line 3: "ore_type_id" must be greater than 0, '
                    f"got {ore_type_id}",
                ),
            ):
                self._import_rows(f"40161708,45506,0.19\n40161709,{ore_type_id},0.27\n")

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_abort_with_line_number_when_ore_is_included_more_than_once(self):
        # when/then
        with self.assertRaisesMessage(
            CommandError,
            "Invalid row in line 4: "
            "ore 45506 is included more than once for moon 40161708",
        ):
            self._import_rows(
                "40161708,45506,0.19\n40161709,45506,0.27\n40161708,45506,0.23\n"
            )

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    def test_should_not_import_any_moon_when_aborted(self):
        # when
        with self.assertRaises(CommandError):
            self._import_rows("40161708,45506,0.19\n40161709,45492,abc\n")

        # then
        self.assertFalse(Moon.objects.exists())

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    @patch(MODULE_PATH + ".Command.update_moons", side_effect=KeyboardInterrupt)
    def test_should_not_report_done_when_aborted(self, mock_update_moons):
        # when
        call_command("moonmining_import_moons", str(self.import_file), stdout=self.out)

        # then
        output = self.out.getvalue()
        self.assertIn("Aborted", output)
        self.assertNotIn("DONE", output)

    @patch(MODULE_PATH + ".is_esi_online", new=lambda: True)
    @patch(MODULE_PATH + ".EveOreType.objects.update_current_prices")
    @patch(MODULE_PATH + ".EveOreType.objects.get_or_create_esi")
    def test_should_update_prices_when_new_ore_types_were_created(
        self, mock_get_or_create_esi, mock_update_current_prices
    ):
        # given
        mock_get_or_create_esi.return_value = (None, True)
        with tempfile.TemporaryDirectory() as temp_dir:
            import_file = Path(temp_dir) / "moons.csv"
            import_file.write_text(
                "moon_id,ore_type_id,amount\n40161708,45506,1.0\n", encoding="utf-8"
            )

            # when
            call_command("moonmining_import_moons", str(import_file), stdout=self.out)

        # then
        self.assertTrue(mock_update_current_prices.called)
