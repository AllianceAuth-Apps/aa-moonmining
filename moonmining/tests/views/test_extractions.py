import datetime as dt
from http import HTTPStatus

from django.test import RequestFactory, TestCase
from django.utils.timezone import now
from eveuniverse.tests.testdata.factories_2 import EveEntityCharacterFactory

from app_utils.testdata_factories import UserMainFactory
from app_utils.testing import json_response_to_dict

import moonmining.views.extractions
from moonmining.models import Extraction, Owner
from moonmining.tests.testdata.factories import (
    EveOreTypeFactory,
    ExtractionFactory,
    MiningLedgerRecordFactory,
    OwnerFactory,
    RefineryFactory,
)


class TestExtractionsData(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()
        cls.owner = OwnerFactory()
        cls.refinery = RefineryFactory(owner=cls.owner)
        cls.started_by = EveEntityCharacterFactory()
        cls.extraction = ExtractionFactory(
            refinery=cls.refinery,
            chunk_arrival_at=dt.datetime(2019, 11, 20, 0, 1, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2019, 11, 20, 3, 1, 0, tzinfo=dt.timezone.utc),
            started_by_id=cls.started_by.id,
            started_at=now() - dt.timedelta(days=3),
            status=Extraction.Status.COMPLETED,
        )

    def test_should_show_extraction_and_ledger_button(self):
        # given
        MiningLedgerRecordFactory(refinery=self.refinery, day=dt.date(2019, 11, 20))
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        request = self.factory.get("/")
        request.user = user

        # when
        response = moonmining.views.extractions.extractions_data(
            request, moonmining.views.extractions.ExtractionsCategory.PAST
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        self.assertSetEqual(set(data.keys()), {self.extraction.pk})
        obj = data[self.extraction.pk]
        self.assertIn("2019-Nov-20 00:01", obj["chunk_arrival_at"]["display"])
        self.assertIn(self.owner.corporation.corporation_name, obj["corporation_name"])
        self.assertIn("modalExtractionLedger", obj["details"])
        self.assertIn('title="Mining ledger"', obj["details"])

    def test_should_not_show_extraction_when_user_has_no_permission(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
            ],
        )
        request = self.factory.get("/")
        request.user = user

        # when
        response = moonmining.views.extractions.extractions_data(
            request, moonmining.views.extractions.ExtractionsCategory.PAST
        )
        self.assertEqual(response.status_code, HTTPStatus.FOUND)

    def test_should_show_extraction_and_no_ledger_button_wo_specific_permission(self):
        # given
        MiningLedgerRecordFactory(refinery=self.refinery, day=dt.date(2019, 11, 20))
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=["moonmining.basic_access", "moonmining.extractions_access"],
        )
        request = self.factory.get("/")
        request.user = user

        # when
        response = moonmining.views.extractions.extractions_data(
            request, moonmining.views.extractions.ExtractionsCategory.PAST
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        obj = data[self.extraction.pk]
        self.assertNotIn("modalExtractionLedger", obj["details"])

    def test_should_not_show_ledger_button_when_no_data(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        request = self.factory.get("/")
        request.user = user

        # when
        response = moonmining.views.extractions.extractions_data(
            request, moonmining.views.extractions.ExtractionsCategory.PAST
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        obj = data[self.extraction.pk]
        self.assertNotIn("modalExtractionLedger", obj["details"])

    def test_ignore_refineries_without_moons(self):
        # given
        MiningLedgerRecordFactory(refinery=self.refinery, day=dt.date(2019, 11, 20))
        refinery_2 = RefineryFactory(moon=None, owner=self.refinery.owner)
        ExtractionFactory(
            refinery=refinery_2,
            chunk_arrival_at=dt.datetime(2019, 11, 20, 0, 1, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2019, 11, 20, 3, 1, 0, tzinfo=dt.timezone.utc),
            started_by_id=self.started_by.id,
            started_at=now() - dt.timedelta(days=3),
            status=Extraction.Status.COMPLETED,
        )
        MiningLedgerRecordFactory(refinery=refinery_2, day=dt.date(2019, 11, 20))
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )

        request = self.factory.get("/")
        request.user = user

        # when
        response = moonmining.views.extractions.extractions_data(
            request, moonmining.views.extractions.ExtractionsCategory.PAST
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        self.assertSetEqual(set(data.keys()), {self.extraction.pk})


class TestExtractionDetails(TestCase):
    def test_should_show_status(self):
        # given
        extraction = ExtractionFactory(status=Extraction.Status.STARTED)
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)

        # when
        response = self.client.get(f"/moonmining/extraction/{extraction.pk}")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertInHTML(
            Extraction.Status.STARTED.bootstrap_tag_html, response.content.decode()
        )

    def test_should_render_when_status_undefined(self):
        # given
        extraction = ExtractionFactory(status=Extraction.Status.UNDEFINED)
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)

        # when
        response = self.client.get(f"/moonmining/extraction/{extraction.pk}")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)


class TestExtractionLedgerData(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()
        cls.owner = OwnerFactory()
        cls.refinery = RefineryFactory(owner=cls.owner)
        cls.started_by = EveEntityCharacterFactory()
        cls.extraction = ExtractionFactory(
            refinery=cls.refinery,
            chunk_arrival_at=dt.datetime(2019, 11, 20, 0, 1, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2019, 11, 20, 3, 1, 0, tzinfo=dt.timezone.utc),
            started_by_id=cls.started_by.id,
            started_at=now() - dt.timedelta(days=3),
            status=Extraction.Status.COMPLETED,
        )
        MiningLedgerRecordFactory(refinery=cls.refinery, day=dt.date(2021, 4, 18))

    def test_should_show_ledger_when_user_has_permission(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        self.client.force_login(user)

        # when
        response = self.client.get(
            f"/moonmining/extraction_ledger/{self.extraction.pk}",
        )
        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "moonmining/modals/extraction_ledger.html")

    def test_should_show_button_to_open_ledger_in_new_tab(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        self.client.force_login(user)
        url = f"/moonmining/extraction_ledger/{self.extraction.pk}"
        # when
        response = self.client.get(url)
        # then
        self.assertContains(response, f'href="{url}?new_page=yes"', count=1)

    def test_should_show_active_menu_entry_on_ledger_page(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(
            f"/moonmining/extraction_ledger/{self.extraction.pk}?new_page=yes"
        )
        # then
        self.assertContains(
            response, '<a class="nav-link active" href="#">Mining Ledger</a>', count=1
        )

    def test_should_add_up_equal_ledger_entries_in_character_totals(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
                "moonmining.view_moon_ledgers",
            ],
        )
        ore = EveOreTypeFactory(create_price__average_price=20)
        character_1 = EveEntityCharacterFactory()
        character_2 = EveEntityCharacterFactory()
        for character, day in [
            (character_1, 20),
            (character_1, 21),
            (character_1, 22),
            (character_2, 20),
        ]:
            MiningLedgerRecordFactory(
                refinery=self.refinery,
                day=dt.date(2019, 11, day),
                character=character,
                ore_type=ore,
                quantity=100,
            )
        self.client.force_login(user)

        # when
        response = self.client.get(
            f"/moonmining/extraction_ledger/{self.extraction.pk}",
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        totals = {
            row["character_name"]: row for row in response.context["character_totals"]
        }
        self.assertEqual(len(response.context["character_totals"]), 2)
        for character, count, percent in [(character_1, 3, 75), (character_2, 1, 25)]:
            with self.subTest(character=character.name):
                row = totals[character.name]
                self.assertEqual(row["character_total_volume"], count * 100 * 10)
                self.assertEqual(row["character_total_price"], count * 100 * 20)
                self.assertEqual(row["character_percent_volume"], percent)
                self.assertEqual(row["character_percent_value"], percent)

    def test_should_not_show_ledger_when_user_has_no_permission(self):
        # given
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        self.client.force_login(user)

        # when
        response = self.client.get(
            f"/moonmining/extraction_ledger/{self.extraction.pk}",
        )
        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)


class TestExtractionsDataCategories(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()
        cls.user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.extractions_access",
            ],
        )
        cls.upcoming = ExtractionFactory(
            started_at=now() - dt.timedelta(days=10),
            chunk_arrival_at=now() + dt.timedelta(days=1),
            auto_fracture_at=now() + dt.timedelta(days=1, hours=3),
            status=Extraction.Status.STARTED,
        )
        cls.past = ExtractionFactory(
            started_at=now() - dt.timedelta(days=30),
            chunk_arrival_at=now() - dt.timedelta(days=5),
            auto_fracture_at=now() - dt.timedelta(days=5, hours=-3),
            status=Extraction.Status.COMPLETED,
        )
        cls.canceled = ExtractionFactory(
            started_at=now() - dt.timedelta(days=10),
            chunk_arrival_at=now() + dt.timedelta(days=2),
            auto_fracture_at=now() + dt.timedelta(days=2, hours=3),
            status=Extraction.Status.CANCELED,
        )

    def _get_extraction_pks(self, category) -> set[int]:
        request = self.factory.get("/")
        request.user = self.user
        response = moonmining.views.extractions.extractions_data(request, category)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        return set(json_response_to_dict(response).keys())

    def test_should_return_upcoming_extractions(self):
        # when
        got = self._get_extraction_pks(
            moonmining.views.extractions.ExtractionsCategory.UPCOMING
        )
        # then
        self.assertSetEqual(got, {self.upcoming.pk})

    def test_should_return_past_and_canceled_extractions(self):
        # when
        got = self._get_extraction_pks(
            moonmining.views.extractions.ExtractionsCategory.PAST
        )
        # then
        self.assertSetEqual(got, {self.past.pk, self.canceled.pk})

    def test_should_return_404_for_unknown_category(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get("/moonmining/extractions_data/unknown")
        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)
