from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command

from app_utils.testing import NoSocketsTestCase

from moonmining.constants import EveCategoryId

PACKAGE_PATH = "moonmining.management.commands"


@patch(
    PACKAGE_PATH + ".moonmining_calculate_all.tasks.run_calculated_properties_update"
)
@patch(PACKAGE_PATH + ".moonmining_calculate_all.get_input")
class TestCalculateAll(NoSocketsTestCase):
    def test_should_start_update_when_confirmed(self, mock_get_input, mock_task):
        # given
        mock_get_input.return_value = "y"
        # when
        call_command("moonmining_calculate_all", stdout=StringIO())
        # then
        self.assertTrue(mock_task.delay.called)

    def test_should_abort_when_declined(self, mock_get_input, mock_task):
        # given
        mock_get_input.return_value = "n"
        # when
        call_command("moonmining_calculate_all", stdout=StringIO())
        # then
        self.assertFalse(mock_task.delay.called)


@patch(PACKAGE_PATH + ".moonmining_load_eve.update_or_create_eve_object")
@patch(PACKAGE_PATH + ".moonmining_load_eve.get_input")
class TestLoadEve(NoSocketsTestCase):
    def test_should_start_loading_ore_types_when_confirmed(
        self, mock_get_input, mock_task
    ):
        # given
        mock_get_input.return_value = "y"
        # when
        call_command("moonmining_load_eve", stdout=StringIO())
        # then
        self.assertTrue(mock_task.delay.called)
        kwargs = mock_task.delay.call_args.kwargs
        self.assertEqual(kwargs["model_name"], "EveCategory")
        self.assertEqual(kwargs["id"], EveCategoryId.ASTEROID.value)

    def test_should_abort_by_default(self, mock_get_input, mock_task):
        # given
        mock_get_input.return_value = ""
        # when
        call_command("moonmining_load_eve", stdout=StringIO())
        # then
        self.assertFalse(mock_task.delay.called)


class TestMoonstuffExportMoons(NoSocketsTestCase):
    @patch(PACKAGE_PATH + ".moonstuff_export_moons.app_labels")
    def test_should_abort_when_moonstuff_not_installed(self, mock_app_labels):
        # given
        mock_app_labels.return_value = {"moonmining"}
        # when/then
        with self.assertRaises(CommandError):
            call_command("moonstuff_export_moons", stdout=StringIO())
