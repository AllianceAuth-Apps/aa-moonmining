from django.test import SimpleTestCase

from moonmining.forms import UploadSurveysForm
from moonmining.tests.testdata.survey_data import fetch_survey_data


class TestUploadSurveysForm(SimpleTestCase):
    def test_should_accept_valid_surveys(self):
        for num, text in fetch_survey_data().items():
            with self.subTest(fixture=num):
                # when
                form = UploadSurveysForm({"survey_text": text})
                # then
                self.assertTrue(form.is_valid())
                self.assertEqual(form.cleaned_data["survey_text"], text)

    def test_should_show_reason_when_survey_is_invalid(self):
        # when
        form = UploadSurveysForm({"survey_text": "Auga V - Moon 1"})
        # then
        self.assertEqual(
            form.errors, {"survey_text": ["Auga V - Moon 1: no ores found"]}
        )

    def test_should_keep_indent_of_first_row(self):
        # given
        text = "\tCinnabar\t0.19\t45506\t30002542\t40161707\t40161708"
        # when
        form = UploadSurveysForm({"survey_text": text})
        # then
        self.assertEqual(
            form.errors, {"survey_text": ["Ore rows found before the first moon name"]}
        )

    def test_should_reject_empty_input(self):
        # when
        form = UploadSurveysForm({"survey_text": ""})
        # then
        self.assertEqual(form.errors, {"survey_text": ["This field is required."]})

    def test_should_reject_blank_input(self):
        # when
        form = UploadSurveysForm({"survey_text": " \n\t\n"})
        # then
        self.assertEqual(
            form.errors,
            {
                "survey_text": [
                    "No moon survey found. Please paste the complete survey results."
                ]
            },
        )
