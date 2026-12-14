from unittest.mock import call, patch

from app_utils.testing import NoSocketsTestCase

from moonmining import tasks
from moonmining.tests.testdata.factories import ExtractionFactory, MoonFactory

TASKS_PATH = "moonmining.tasks"
LOGGER_NAME = "extensions.moonmining.tasks"


class TestUpdatePrices(NoSocketsTestCase):
    @patch(TASKS_PATH + ".EveMarketPrice.objects.update_from_esi")
    def test_should_update_market_prices(self, mock_update_from_esi):
        # when
        tasks.update_market_prices()
        # then
        self.assertTrue(mock_update_from_esi.called)

    @patch(TASKS_PATH + ".EveOreType.objects.update_current_prices")
    def test_should_update_current_ore_prices(self, mock_update_current_prices):
        # when
        tasks.update_current_ore_prices()
        # then
        self.assertTrue(mock_update_current_prices.called)


class TestUpdateMoons(NoSocketsTestCase):
    @patch(TASKS_PATH + ".update_moon_calculated_properties.apply_async")
    def test_should_start_one_task_per_moon(self, mock_apply_async):
        # given
        moon_1 = MoonFactory()
        moon_2 = MoonFactory()

        # when
        tasks.update_moons()

        # then
        mock_apply_async.assert_has_calls(
            [
                call(
                    kwargs={"moon_pk": moon_1.pk},
                    priority=tasks.TASK_PRIORITY_LOWER,
                ),
                call(
                    kwargs={"moon_pk": moon_2.pk},
                    priority=tasks.TASK_PRIORITY_LOWER,
                ),
            ],
            any_order=True,
        )
        self.assertEqual(mock_apply_async.call_count, 2)

    @patch(TASKS_PATH + ".Moon.update_calculated_properties")
    def test_should_update_calculated_properties_of_moon(
        self, mock_update_calculated_properties
    ):
        # given
        moon = MoonFactory()

        # when
        tasks.update_moon_calculated_properties(moon.pk)

        # then
        self.assertTrue(mock_update_calculated_properties.called)


@patch(TASKS_PATH + ".Moon.update_products_from_latest_extraction")
class TestUpdateMoonProductsFromLatestExtraction(NoSocketsTestCase):
    def test_should_log_success(self, mock_update_products):
        # given
        mock_update_products.return_value = True
        moon = MoonFactory()

        # when
        with self.assertLogs(LOGGER_NAME, level="INFO") as logs:
            tasks.update_moon_products_from_latest_extraction(moon.pk)

        # then
        mock_update_products.assert_called_once_with(overwrite_survey=True)
        self.assertIn("Updated moon products", logs.output[0])

    def test_should_log_when_moon_has_no_extractions(self, mock_update_products):
        # given
        mock_update_products.return_value = None
        moon = MoonFactory()

        # when
        with self.assertLogs(LOGGER_NAME, level="INFO") as logs:
            tasks.update_moon_products_from_latest_extraction(moon.pk)

        # then
        self.assertIn("has no extractions", logs.output[0])

    def test_should_log_failure(self, mock_update_products):
        # given
        mock_update_products.return_value = False
        moon = MoonFactory()

        # when
        with self.assertLogs(LOGGER_NAME, level="INFO") as logs:
            tasks.update_moon_products_from_latest_extraction(moon.pk)

        # then
        self.assertIn("Failed to update moon products", logs.output[0])
        self.assertNotIn("has no extractions", logs.output[0])


class TestUpdateExtractions(NoSocketsTestCase):
    @patch(TASKS_PATH + ".update_extraction_calculated_properties.apply_async")
    def test_should_start_one_task_per_extraction(self, mock_apply_async):
        # given
        extraction_1 = ExtractionFactory()
        extraction_2 = ExtractionFactory()

        # when
        tasks.update_extractions()

        # then
        mock_apply_async.assert_has_calls(
            [
                call(
                    kwargs={"extraction_pk": extraction_1.pk},
                    priority=tasks.TASK_PRIORITY_LOWER,
                ),
                call(
                    kwargs={"extraction_pk": extraction_2.pk},
                    priority=tasks.TASK_PRIORITY_LOWER,
                ),
            ],
            any_order=True,
        )
        self.assertEqual(mock_apply_async.call_count, 2)

    @patch(TASKS_PATH + ".Extraction.update_calculated_properties")
    def test_should_update_calculated_properties_of_extraction(
        self, mock_update_calculated_properties
    ):
        # given
        extraction = ExtractionFactory()

        # when
        tasks.update_extraction_calculated_properties(extraction.pk)

        # then
        self.assertTrue(mock_update_calculated_properties.called)
