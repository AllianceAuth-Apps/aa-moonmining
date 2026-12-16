from http import HTTPStatus
from unittest.mock import patch

from django.contrib import messages
from django.contrib.messages import get_messages
from django.test import TestCase

from moonmining.tests.testdata.factories import UserMainMemberFactory
from moonmining.tests.testdata.survey_data import fetch_survey_data


@patch("moonmining.views.surveys.tasks.process_survey_input")
class TestUploadSurvey(TestCase):
    def test_should_start_processing_when_survey_is_valid(self, mock_task):
        # given
        user = UserMainMemberFactory()
        self.client.force_login(user)
        text = fetch_survey_data()[2]

        # when
        response = self.client.post("/moonmining/upload_surveys", {"survey_text": text})

        # then
        self.assertRedirects(
            response, "/moonmining/upload_surveys", fetch_redirect_response=False
        )
        mock_task.delay.assert_called_once_with(text, user.pk)
        levels = [m.level for m in get_messages(response.wsgi_request)]
        self.assertListEqual(levels, [messages.SUCCESS])

    def test_should_confirm_number_of_submitted_moons(self, mock_task):
        suffix = " You will receive a notification once processing is complete."
        cases = [
            (3, "Survey submitted for 1 moon."),
            (2, "Survey submitted for 2 moons."),
        ]
        for fixture, expected in cases:
            with self.subTest(expected):
                # given
                client = self.client_class()
                client.force_login(UserMainMemberFactory())
                text = fetch_survey_data()[fixture]

                # when
                response = client.post(
                    "/moonmining/upload_surveys", {"survey_text": text}
                )

                # then
                result = [str(m) for m in get_messages(response.wsgi_request)]
                self.assertEqual(result, [expected + suffix])

    def test_should_show_error_and_keep_text_when_survey_is_invalid(self, mock_task):
        # given
        user = UserMainMemberFactory()
        self.client.force_login(user)

        # when
        response = self.client.post(
            "/moonmining/upload_surveys", {"survey_text": "dummy"}
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "moonmining/upload_surveys.html")
        self.assertContains(response, "dummy: no ores found")
        self.assertContains(response, "dummy</textarea>")
        self.assertFalse(mock_task.delay.called)
        self.assertFalse(list(get_messages(response.wsgi_request)))

    def test_should_show_error_when_survey_is_empty(self, mock_task):
        # given
        user = UserMainMemberFactory()
        self.client.force_login(user)

        # when
        response = self.client.post("/moonmining/upload_surveys", {"survey_text": ""})

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "moonmining/upload_surveys.html")
        self.assertContains(response, "This field is required.")
        self.assertFalse(mock_task.delay.called)
