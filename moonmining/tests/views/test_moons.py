from http import HTTPStatus
from unittest.mock import patch

from django.contrib import messages
from django.contrib.messages import get_messages
from django.test import RequestFactory, TestCase
from eveuniverse.tests.testdata.factories_2 import EveSolarSystemFactory

from app_utils.testdata_factories import UserMainFactory
from app_utils.testing import json_response_to_python

from moonmining.models import Extraction, Owner
from moonmining.tests import helpers
from moonmining.tests.testdata.factories import (
    EveOreTypeFactory,
    ExtractionFactory,
    LabelFactory,
    MoonFactory,
    MoonProductFactory,
    OwnerFactory,
    RefineryFactory,
    UserMainMemberFactory,
)
from moonmining.tests.testdata.survey_data import fetch_survey_data
from moonmining.views import moons


def _response_to_ids(response) -> set[int]:
    data = helpers.json_response_to_python_2(response)
    return {int(obj[0]) for obj in data}


class TestMoonsData(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()

    def test_should_return_all_moons(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        moon_1 = MoonFactory()
        moon_2 = MoonFactory()
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.ALL)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data_1 = helpers.json_response_to_python_2(response)
        data_2 = {int(obj[0]): obj for obj in data_1}
        self.assertSetEqual(set(data_2.keys()), {moon_1.id, moon_2.id})
        obj = data_2[moon_1.id]
        self.assertEqual(obj[1], moon_1.name)

    def test_should_return_our_moons_only(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        moon = MoonFactory()
        MoonFactory()
        owner = OwnerFactory(user=user)
        RefineryFactory(owner=owner, moon=moon)
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.OURS)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(_response_to_ids(response), {moon.id})

    def test_should_handle_empty_refineries(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        moon = MoonFactory()
        MoonFactory()
        owner = OwnerFactory(user=user)
        RefineryFactory(owner=owner, moon=moon)
        RefineryFactory(owner=owner, moon=None)
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.OURS)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(_response_to_ids(response), {moon.id})

    def test_should_return_uploaded_moons_only(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.upload_moon_scan"],
        )
        moon = MoonFactory(products_updated_by=user)
        MoonFactory()
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.UPLOADS)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(_response_to_ids(response), {moon.id})

    def test_should_return_no_moons_when_user_lacks_permission_for_category(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access"],
        )
        MoonFactory()
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.ALL)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(_response_to_ids(response), set())

    def test_should_return_our_moons_when_user_can_view_all_moons(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        moon = MoonFactory()
        MoonFactory()
        RefineryFactory(moon=moon)
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.OURS)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(_response_to_ids(response), {moon.id})

    def test_should_return_uploaded_moons_only_when_user_can_view_all_moons(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.upload_moon_scan",
                "moonmining.view_all_moons",
            ],
        )
        moon = MoonFactory(products_updated_by=user)
        RefineryFactory(moon=MoonFactory())
        request = self.factory.get("/")
        request.user = user
        my_view = moons.MoonListJson.as_view()

        # when
        response = my_view(request, category=moons.MoonsCategory.UPLOADS)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(_response_to_ids(response), {moon.id})

    def test_should_return_404_for_unknown_category(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/moons_data/unknown")
        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)


class TestMoonsDataFilter(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()

    def setUp(self) -> None:
        self.user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        self.moon_1 = MoonFactory(
            eve_moon__name="Alpha I - Moon 1",
            eve_moon__eve_planet__eve_solar_system=EveSolarSystemFactory(name="Alpha"),
            create_products=False,
        )
        self.moon_2 = MoonFactory(
            eve_moon__name="Alphabet I - Moon 1",
            eve_moon__eve_planet__eve_solar_system=EveSolarSystemFactory(
                name="Alphabet"
            ),
            create_products=False,
        )

    def _get_moon_ids(self, params: dict) -> set[int]:
        request = self.factory.get("/", params)
        request.user = self.user
        my_view = moons.MoonListJson.as_view()
        response = my_view(request, category=moons.MoonsCategory.ALL)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        return _response_to_ids(response)

    def test_should_filter_column_by_prefix(self):
        # when
        got = self._get_moon_ids({"columns[7][search][value]": "Alpha"})
        # then
        self.assertSetEqual(got, {self.moon_1.id, self.moon_2.id})

    def test_should_filter_column_by_regex(self):
        # when
        got = self._get_moon_ids(
            {
                "columns[7][search][value]": "^Alpha$",
                "columns[7][search][regex]": "true",
            }
        )
        # then
        self.assertSetEqual(got, {self.moon_1.id})

    def test_should_filter_by_ore_type(self):
        # given
        ore_type = EveOreTypeFactory(name="Cinnabar")
        MoonProductFactory(moon=self.moon_2, ore_type=ore_type)
        # when
        got = self._get_moon_ids({"columns[16][search][value]": "^Cinnabar$"})
        # then
        self.assertSetEqual(got, {self.moon_2.id})

    def test_should_filter_by_global_search(self):
        # when
        got = self._get_moon_ids({"search[value]": "Alphabet"})
        # then
        self.assertSetEqual(got, {self.moon_2.id})


class TestMoonInfo(TestCase):
    def test_should_open_page(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        moon = MoonFactory()
        self.client.force_login(user)

        # when
        response = self.client.get(f"/moonmining/moon/{moon.pk}")

        # then
        self.assertTemplateUsed(response, "moonmining/modals/moon_details.html")


class TestMoonsDataFdd(TestCase):
    def test_should_return_fdd_for_all_moons(self):
        # given
        solar_system_1 = EveSolarSystemFactory()
        solar_system_2 = EveSolarSystemFactory()
        moon_1 = MoonFactory(eve_moon__eve_planet__eve_solar_system=solar_system_1)
        label = LabelFactory()
        moon_1.label = label
        moon_1.save()
        moon_2 = MoonFactory(eve_moon__eve_planet__eve_solar_system=solar_system_1)
        moon_3 = MoonFactory(eve_moon__eve_planet__eve_solar_system=solar_system_2)
        owner = OwnerFactory()
        RefineryFactory(owner=owner, moon=moon_3)
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.view_all_moons",
            ],
        )
        self.client.force_login(user)

        # when
        path = (
            f"/moonmining/moons_fdd_data/{moons.MoonsCategory.ALL.value}"
            "?columns=alliance_name,corporation_name,region_name,"
            "constellation_name,solar_system_name,rarity_class_str,label_name,"
            "has_refinery_str,has_extraction_str,invalid_column"
        )
        response = self.client.get(path)

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertSetEqual(
            set(data["solar_system_name"]), {solar_system_1.name, solar_system_2.name}
        )

        self.assertListEqual(
            data["alliance_name"], [owner.corporation.alliance.alliance_name]
        )
        self.assertListEqual(
            data["corporation_name"], [owner.corporation.corporation_name]
        )
        self.assertSetEqual(
            set(data["region_name"]),
            {
                solar_system_1.eve_constellation.eve_region.name,
                solar_system_2.eve_constellation.eve_region.name,
            },
        )
        self.assertSetEqual(
            set(data["constellation_name"]),
            {
                solar_system_1.eve_constellation.name,
                solar_system_2.eve_constellation.name,
            },
        )
        self.assertListEqual(data["label_name"], [label.name])
        self.assertSetEqual(
            set(data["rarity_class_str"]),
            {
                moon_1.rarity_class.name,
                moon_2.rarity_class.name,
                moon_3.rarity_class.name,
            },
        )
        self.assertListEqual(data["has_refinery_str"], ["no", "yes"])
        self.assertListEqual(data["has_extraction_str"], [])
        self.assertIn("ERROR", data["invalid_column"][0])

    def test_should_return_has_extraction_options_when_user_has_permission(self):
        # given
        moon_1 = MoonFactory()
        MoonFactory()
        ExtractionFactory(
            refinery=RefineryFactory(moon=moon_1), status=Extraction.Status.STARTED
        )
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.view_all_moons",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)

        # when
        response = self.client.get(
            f"/moonmining/moons_fdd_data/{moons.MoonsCategory.ALL.value}"
            "?columns=has_extraction_str"
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertListEqual(data["has_extraction_str"], ["no", "yes"])

    def test_should_return_ore_type_options(self):
        # given
        moon = MoonFactory(create_products=False)
        MoonProductFactory(moon=moon, ore_type=EveOreTypeFactory(name="Cinnabar"))
        MoonProductFactory(moon=moon, ore_type=EveOreTypeFactory(name="Bitumens"))
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        self.client.force_login(user)

        # when
        response = self.client.get(
            f"/moonmining/moons_fdd_data/{moons.MoonsCategory.ALL.value}"
            "?columns=ore_type_dummy"
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertListEqual(data["ore_type_dummy"], ["Bitumens", "Cinnabar"])

    def test_should_return_404_for_unknown_category(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(
            "/moonmining/moons_fdd_data/unknown?columns=solar_system_name"
        )
        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)


@patch("moonmining.views.moons.tasks.process_survey_input")
class TestUploadSurvey(TestCase):
    def test_should_start_processing_when_survey_is_valid(self, mock_task):
        # given
        user = UserMainMemberFactory()
        self.client.force_login(user)
        text = fetch_survey_data()[2]

        # when
        response = self.client.post("/moonmining/upload_survey", {"scan": text})

        # then
        self.assertRedirects(
            response, "/moonmining/upload_survey", fetch_redirect_response=False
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
                response = client.post("/moonmining/upload_survey", {"scan": text})

                # then
                result = [str(m) for m in get_messages(response.wsgi_request)]
                self.assertEqual(result, [expected + suffix])

    def test_should_show_error_and_keep_text_when_survey_is_invalid(self, mock_task):
        # given
        user = UserMainMemberFactory()
        self.client.force_login(user)

        # when
        response = self.client.post("/moonmining/upload_survey", {"scan": "dummy"})

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "moonmining/upload_survey.html")
        self.assertContains(response, "dummy: no ores found")
        self.assertContains(response, "dummy</textarea>")
        self.assertFalse(mock_task.delay.called)
        self.assertFalse(list(get_messages(response.wsgi_request)))

    def test_should_show_error_when_survey_is_empty(self, mock_task):
        # given
        user = UserMainMemberFactory()
        self.client.force_login(user)

        # when
        response = self.client.post("/moonmining/upload_survey", {"scan": ""})

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "moonmining/upload_survey.html")
        self.assertContains(response, "This field is required.")
        self.assertFalse(mock_task.delay.called)
