from django.test import SimpleTestCase

from moonmining.forms import MoonScanForm
from moonmining.tests.testdata.survey_data import fetch_survey_data


class TestMoonScanForm(SimpleTestCase):
    def test_should_accept_valid_surveys(self):
        for num, text in fetch_survey_data().items():
            with self.subTest(fixture=num):
                # when
                form = MoonScanForm({"scan": text})
                # then
                self.assertTrue(form.is_valid())
                self.assertEqual(form.cleaned_data["scan"], text)

    def test_should_show_reason_when_survey_is_invalid(self):
        # when
        form = MoonScanForm({"scan": "Auga V - Moon 1"})
        # then
        self.assertEqual(form.errors, {"scan": ["Auga V - Moon 1: no ores found"]})

    def test_should_keep_indent_of_first_row(self):
        # given
        text = "\tCinnabar\t0.19\t45506\t30002542\t40161707\t40161708"
        # when
        form = MoonScanForm({"scan": text})
        # then
        self.assertEqual(
            form.errors, {"scan": ["Ore rows found before the first moon name"]}
        )

    def test_should_reject_empty_input(self):
        # when
        form = MoonScanForm({"scan": ""})
        # then
        self.assertEqual(form.errors, {"scan": ["This field is required."]})

    def test_should_reject_blank_input(self):
        # when
        form = MoonScanForm({"scan": " \n\t\n"})
        # then
        self.assertEqual(
            form.errors,
            {
                "scan": [
                    "No moon survey found. Please paste the complete survey results."
                ]
            },
        )
