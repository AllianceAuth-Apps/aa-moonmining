from http import HTTPStatus
from unittest.mock import Mock, patch

from django.contrib.sessions.middleware import SessionMiddleware
from django.http import HttpResponse
from django.test import RequestFactory
from django.urls import reverse
from esi.models import Token

from allianceauth.eveonline.models import EveCorporationInfo
from app_utils.testdata_factories import (
    EveCharacterFactory,
    EveCorporationInfoFactory,
    UserMainFactory,
)
from app_utils.testing import NoSocketsTestCase, add_character_to_user

from moonmining.constants import DATE_FORMAT
from moonmining.models import Owner
from moonmining.tests.testdata.factories import (
    ExtractionFactory,
    MoonFactory,
    OwnerFactory,
    RefineryFactory,
)
from moonmining.views import general

MODULE_PATH = "moonmining.views.general"


class TestUserWithAddOwnerPermission(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.factory = RequestFactory()
        cls.user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.add_refinery_owner"],
        )
        cls.character = cls.user.profile.main_character

    @patch(MODULE_PATH + ".notify_admins")
    @patch(MODULE_PATH + ".tasks.update_owner")
    @patch(MODULE_PATH + ".messages")
    def test_can_add_new_owner(
        self, mock_messages, mock_update_owner, mock_notify_admins
    ):
        # given
        token = self.user.token_set.first()
        request = self.factory.get(reverse("moonmining:add_owner"))
        request.user = self.user
        request.token = token
        middleware = SessionMiddleware(Mock())
        middleware.process_request(request)
        orig_view = general.add_owner.__wrapped__.__wrapped__.__wrapped__

        # when
        response: HttpResponse = orig_view(request, token)

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertEqual(response.url, reverse("moonmining:index"))
        self.assertTrue(mock_messages.success.called)
        self.assertFalse(mock_messages.error.called)
        self.assertTrue(mock_update_owner.delay.called)
        self.assertTrue(mock_notify_admins.called)
        obj = Owner.objects.get(
            corporation__corporation_id=self.character.corporation_id
        )
        self.assertEqual(obj.character_ownership, self.character.character_ownership)

    @patch(MODULE_PATH + ".notify_admins")
    @patch(MODULE_PATH + ".tasks.update_owner")
    @patch(MODULE_PATH + ".messages")
    def test_should_create_missing_corporation_when_adding_owner(
        self, mock_messages, mock_update_owner, mock_notify_admins
    ):
        # given
        corporation_id = self.character.corporation_id
        EveCorporationInfo.objects.filter(corporation_id=corporation_id).delete()
        token = self.user.token_set.first()
        request = self.factory.get(reverse("moonmining:add_owner"))
        request.user = self.user
        request.token = token
        middleware = SessionMiddleware(Mock())
        middleware.process_request(request)
        orig_view = general.add_owner.__wrapped__.__wrapped__.__wrapped__

        # when
        with patch(
            MODULE_PATH + ".EveCorporationInfo.objects.create_corporation",
            side_effect=lambda corp_id: EveCorporationInfoFactory(
                corporation_id=corp_id
            ),
        ) as mock_create_corporation:
            response = orig_view(request, token)

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        mock_create_corporation.assert_called_once_with(corporation_id)
        self.assertTrue(
            Owner.objects.filter(corporation__corporation_id=corporation_id).exists()
        )

    @patch(MODULE_PATH + ".MOONMINING_ADMIN_NOTIFICATIONS_ENABLED", False)
    @patch(MODULE_PATH + ".notify_admins")
    @patch(MODULE_PATH + ".tasks.update_owner")
    @patch(MODULE_PATH + ".messages")
    def test_should_not_notify_admins_when_disabled(
        self, mock_messages, mock_update_owner, mock_notify_admins
    ):
        # given
        token = self.user.token_set.first()
        request = self.factory.get(reverse("moonmining:add_owner"))
        request.user = self.user
        request.token = token
        middleware = SessionMiddleware(Mock())
        middleware.process_request(request)
        orig_view = general.add_owner.__wrapped__.__wrapped__.__wrapped__

        # when
        response = orig_view(request, token)

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertTrue(mock_update_owner.delay.called)
        self.assertFalse(mock_notify_admins.called)

    @patch(MODULE_PATH + ".tasks.update_owner")
    @patch(MODULE_PATH + ".messages")
    def test_can_update_existing_owner(self, mock_messages, mock_update_owner):
        # given
        owner = OwnerFactory(user=self.user)
        owner.character_ownership = None
        owner.save()
        token = self.user.token_set.first()
        request = self.factory.get(reverse("moonmining:add_owner"))
        request.user = self.user
        request.token = token
        middleware = SessionMiddleware(Mock())
        middleware.process_request(request)
        orig_view = general.add_owner.__wrapped__.__wrapped__.__wrapped__

        # when
        response = orig_view(request, token)

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertEqual(response.url, reverse("moonmining:index"))
        self.assertTrue(mock_messages.success.called)
        self.assertFalse(mock_messages.error.called)
        self.assertTrue(mock_update_owner.delay.called)
        owner.refresh_from_db()
        self.assertEqual(owner.character_ownership, self.character.character_ownership)

    @patch(MODULE_PATH + ".tasks.update_owner")
    @patch(MODULE_PATH + ".messages")
    def test_should_abort_when_character_ownership_not_found(
        self, mock_messages, mock_update_owner
    ):
        # given
        token = Mock(spec=Token)
        token.character_id = 1099
        request = self.factory.get(reverse("moonmining:add_owner"))
        request.user = self.user
        request.token = token
        middleware = SessionMiddleware(Mock())
        middleware.process_request(request)
        orig_view = general.add_owner.__wrapped__.__wrapped__.__wrapped__

        # when
        response = orig_view(request, token)

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertTrue(mock_messages.error.called)

    @patch(MODULE_PATH + ".tasks.update_owner")
    @patch(MODULE_PATH + ".messages")
    def test_should_abort_when_character_in_npc_corp(
        self, mock_messages, mock_update_owner
    ):
        # given
        user = UserMainFactory()
        npc_corporation = EveCorporationInfoFactory(
            corporation_id=1000115, corporation_name="University of Caille"
        )
        character = EveCharacterFactory(corporation=npc_corporation)
        add_character_to_user(user, character)
        token = user.token_set.get(character_id=character.character_id)
        request = self.factory.get(reverse("moonmining:add_owner"))
        request.user = user
        request.token = token
        middleware = SessionMiddleware(Mock())
        middleware.process_request(request)
        orig_view = general.add_owner.__wrapped__.__wrapped__.__wrapped__

        # when
        response = orig_view(request, token)

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertTrue(mock_messages.error.called)


class TestViewsAreWorking(NoSocketsTestCase):
    def test_should_redirect_to_moons_page(self):
        # given
        MoonFactory()
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/")
        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertEqual(response.url, "/moonmining/moons")

    def test_should_redirect_to_extractions_page(self):
        # given
        ExtractionFactory()
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/")
        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertEqual(response.url, "/moonmining/extractions")

    def test_should_open_extractions_page(self):
        # given
        ExtractionFactory()
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertTemplateUsed(response, "moonmining/extractions.html")

    def test_should_open_moon_details_page(self):
        # given
        moon = MoonFactory()
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.view_all_moons"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(f"/moonmining/moon/{moon.pk}?new_page=yes")
        # then
        self.assertTemplateUsed(response, "moonmining/_generic_modal_page.html")

    def test_should_open_extraction_details_page(self):
        # given
        extraction = ExtractionFactory()
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(
            f"/moonmining/extraction/{extraction.pk}?new_page=yes"
        )
        # then
        self.assertTemplateUsed(response, "moonmining/_generic_modal_page.html")

    def test_should_open_add_moon_scan_page(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.upload_moon_scan"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/upload_surveys")
        # then
        self.assertTemplateUsed(response, "moonmining/upload_surveys.html")

    def test_should_open_moons_page(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/moons")
        # then
        self.assertTemplateUsed(response, "moonmining/moons.html")

    def test_should_open_reports_page(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.reports_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/reports")
        # then
        self.assertTemplateUsed(response, "moonmining/reports.html")

    def test_should_handle_empty_refineries_extractions_page(self):
        # given
        RefineryFactory()
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertTemplateUsed(response, "moonmining/extractions.html")


class TestAddCorporationButton(NoSocketsTestCase):
    BUTTON_LINK = 'href="/moonmining/add_owner"'

    def test_should_show_button_on_extractions_page_when_user_has_permission(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.add_refinery_owner",
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertContains(response, self.BUTTON_LINK, count=1)

    def test_should_not_show_button_on_extractions_page_without_permission(self):
        # given
        user = UserMainFactory(
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertNotContains(response, self.BUTTON_LINK)

    def test_should_not_show_button_on_moons_page(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.add_refinery_owner",
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/moons")
        # then
        self.assertNotContains(response, self.BUTTON_LINK)


class TestNoCorporationsMessage(NoSocketsTestCase):
    BUTTON_LINK = 'href="/moonmining/add_owner"'
    MESSAGE = "No corporations added yet"

    def test_should_show_message_with_button_when_user_can_add_corporations(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.add_refinery_owner",
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertContains(response, self.MESSAGE, count=1)
        self.assertContains(response, self.BUTTON_LINK, count=1)

    def test_should_show_message_only_when_user_can_not_add_corporations(self):
        # given
        user = UserMainFactory(
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertContains(response, self.MESSAGE, count=1)
        self.assertNotContains(response, self.BUTTON_LINK)

    def test_should_not_show_message_when_there_is_a_corporation(self):
        # given
        OwnerFactory()
        user = UserMainFactory(
            permissions__=[
                "moonmining.add_refinery_owner",
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/extractions")
        # then
        self.assertNotContains(response, self.MESSAGE)
        self.assertContains(response, self.BUTTON_LINK, count=1)


class TestUploadSurveysButton(NoSocketsTestCase):
    BUTTON_LINK = 'href="/moonmining/upload_surveys"'
    PAGES = ["extractions", "moons", "reports"]

    def test_should_show_button_on_all_pages_when_user_has_permission(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.reports_access",
                "moonmining.upload_moon_scan",
            ],
        )
        self.client.force_login(user)
        for page in self.PAGES:
            with self.subTest(page=page):
                # when
                response = self.client.get(f"/moonmining/{page}")
                # then
                self.assertContains(response, self.BUTTON_LINK, count=1)

    def test_should_not_show_button_without_permission(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.reports_access",
            ],
        )
        self.client.force_login(user)
        for page in self.PAGES:
            with self.subTest(page=page):
                # when
                response = self.client.get(f"/moonmining/{page}")
                # then
                self.assertNotContains(response, self.BUTTON_LINK)


class TestPageHeader(NoSocketsTestCase):
    def test_should_show_title_on_all_pages(self):
        # given
        extraction = ExtractionFactory()
        moon = extraction.refinery.moon
        pages = [
            ("extractions", "Extractions"),
            ("moons", "Moons"),
            ("reports", "Reports"),
            ("upload_surveys", "Upload Surveys"),
            (f"moon/{moon.pk}?new_page=yes", "Moon Details"),
            (f"extraction/{extraction.pk}?new_page=yes", "Extraction Details"),
            (f"extraction_ledger/{extraction.pk}?new_page=yes", "Mining Ledger"),
        ]
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.reports_access",
                "moonmining.upload_moon_scan",
                "moonmining.view_moon_ledgers",
            ],
        )
        self.client.force_login(user)
        for page, title in pages:
            with self.subTest(page=page):
                # when
                response = self.client.get(f"/moonmining/{page}")
                # then
                html = " ".join(response.content.decode().split())
                self.assertIn(
                    f'<h1 class="page-header text-center"> {title} </h1>', html
                )

    def test_should_show_name_on_detail_pages(self):
        # given
        extraction = ExtractionFactory()
        moon = extraction.refinery.moon
        extraction_name = (
            f"{moon} | {extraction.chunk_arrival_at.strftime(DATE_FORMAT)}"
        )
        pages = [
            (f"moon/{moon.pk}", "Moon Details", moon.name),
            (f"extraction/{extraction.pk}", "Extraction Details", extraction_name),
            (f"extraction_ledger/{extraction.pk}", "Mining Ledger", extraction_name),
        ]
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        self.client.force_login(user)
        for page, title, name in pages:
            with self.subTest(page=page):
                # when
                response = self.client.get(f"/moonmining/{page}?new_page=yes")
                # then
                self.assertContains(
                    response, f'<h3 class="card-title">{name}</h3>', count=1
                )
                self.assertContains(response, f"{name} - {title} - Moon Mining")

    def test_should_show_same_title_on_modals(self):
        # given
        extraction = ExtractionFactory()
        pages = [
            (f"moon/{extraction.refinery.moon.pk}", "Moon Details"),
            (f"extraction/{extraction.pk}", "Extraction Details"),
            (f"extraction_ledger/{extraction.pk}", "Mining Ledger"),
        ]
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        self.client.force_login(user)
        for page, title in pages:
            with self.subTest(page=page):
                # when
                response = self.client.get(f"/moonmining/{page}")
                # then
                self.assertRegex(
                    response.content.decode(),
                    rf'<h5 class="modal-title" id="\w+">{title}</h5>',
                )

    def test_should_show_active_menu_entry_on_upload_page(self):
        # given
        user = UserMainFactory(
            permissions__=["moonmining.basic_access", "moonmining.upload_moon_scan"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get("/moonmining/upload_surveys")
        # then
        self.assertContains(
            response, '<a class="nav-link active" href="#">Upload Surveys</a>', count=1
        )
