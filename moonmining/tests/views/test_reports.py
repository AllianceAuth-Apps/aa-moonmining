import datetime as dt
from http import HTTPStatus
from unittest.mock import patch

from django.test import TestCase
from eveuniverse.tests.testdata.factories_2 import EveEntityCharacterFactory

from app_utils.testdata_factories import EveCharacterFactory, UserMainFactory
from app_utils.testing import (
    add_character_to_user,
    json_response_to_dict,
    json_response_to_python,
)

from moonmining.constants import EveGroupId
from moonmining.models import Owner
from moonmining.tests.testdata.factories import (
    EveOreTypeFactory,
    MiningLedgerRecordFactory,
    MoonFactory,
    OwnerFactory,
    RefineryFactory,
)

MODULE_PATH = "moonmining.views.reports"


class TestReportOwnedValueData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = UserMainFactory(
            permissions__=["moonmining.basic_access", "moonmining.reports_access"]
        )

    def test_should_return_values_and_percentages_by_corporation(self):
        # given
        owner_1 = OwnerFactory()
        owner_2 = OwnerFactory()
        for owner, moon_name, value in [
            (owner_1, "Alpha", 500),
            (owner_1, "Bravo", 250),
            (owner_2, "Charlie", 250),
        ]:
            moon = MoonFactory(
                eve_moon__name=moon_name, create_products=False, value=value
            )
            RefineryFactory(moon=moon, owner=owner)
        self.client.force_login(self.user)
        # when
        response = self.client.get("/moonmining/report_owned_value_data")
        # then
        rows = [
            (
                row["corporation"],
                row["is_total"],
                row["value"],
                row["total"],
                row["grand_total_percent"],
            )
            for row in json_response_to_python(response)
        ]
        name_1 = f"{owner_1.name} (2)"
        name_2 = f"{owner_2.name} (1)"
        self.assertEqual(
            rows,
            [
                (name_1, False, 500, None, 50),
                (name_1, False, 250, None, 25),
                (name_1, True, None, 750, 75),
                (name_2, False, 250, None, 25),
                (name_2, True, None, 250, 25),
            ],
        )

    def test_should_return_no_percentages_when_grand_total_is_zero(self):
        # given
        RefineryFactory(moon=MoonFactory(create_products=False, value=None))
        self.client.force_login(self.user)
        # when
        response = self.client.get("/moonmining/report_owned_value_data")
        # then
        rows = json_response_to_python(response)
        self.assertEqual([row["grand_total_percent"] for row in rows], [None, None])


class TestReportsData(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.moon = MoonFactory()
        cls.refinery = RefineryFactory(moon=cls.moon)
        cls.user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.reports_access",
            ],
        )

    def test_should_return_owned_moon_values(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get("/moonmining/report_owned_value_data")
        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)

    def test_should_return_user_mining_data(self):
        # given
        today = dt.datetime(2021, 1, 15, 12, 0, tzinfo=dt.timezone.utc)
        months_1 = dt.datetime(2020, 12, 15, 12, 0, tzinfo=dt.timezone.utc)
        months_2 = dt.datetime(2020, 11, 15, 12, 0, tzinfo=dt.timezone.utc)
        months_3 = dt.datetime(2020, 10, 15, 12, 0, tzinfo=dt.timezone.utc)
        ore_1 = EveOreTypeFactory(create_price__average_price=10)
        ore_2 = EveOreTypeFactory(create_price__average_price=20)
        MiningLedgerRecordFactory(
            refinery=self.refinery,
            day=today.date() - dt.timedelta(days=1),
            ore_type=ore_1,
            quantity=100,
            user=self.user,
        )
        MiningLedgerRecordFactory(
            refinery=self.refinery,
            day=today.date() - dt.timedelta(days=2),
            ore_type=ore_2,
            quantity=200,
            user=self.user,
        )
        MiningLedgerRecordFactory(
            refinery=self.refinery,
            day=months_1.date() - dt.timedelta(days=1),
            ore_type=ore_2,
            quantity=200,
            user=self.user,
        )
        MiningLedgerRecordFactory(
            refinery=self.refinery,
            day=months_2.date() - dt.timedelta(days=1),
            ore_type=ore_2,
            quantity=500,
            user=self.user,
        )
        MiningLedgerRecordFactory(
            refinery=self.refinery,
            day=months_3.date() - dt.timedelta(days=1),
            ore_type=ore_2,
            quantity=600,
            user=self.user,
        )
        self.client.force_login(self.user)

        # when
        with patch(MODULE_PATH + ".now") as mock_now:
            mock_now.return_value = today
            response = self.client.get("/moonmining/report_user_mining_data")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        row = data[self.user.id]
        self.assertEqual(row["volume_month_0"], 100 * 10 + 200 * 10)
        self.assertEqual(row["price_month_0"], 10 * 100 + 20 * 200)
        self.assertEqual(row["volume_month_1"], 200 * 10)
        self.assertEqual(row["price_month_1"], 20 * 200)
        self.assertEqual(row["volume_month_2"], 500 * 10)
        self.assertEqual(row["price_month_2"], 20 * 500)
        self.assertEqual(row["volume_month_3"], 600 * 10)
        self.assertEqual(row["price_month_3"], 20 * 600)

    def test_should_add_up_equal_ledger_entries_in_user_mining_data(self):
        # given
        today = dt.datetime(2021, 1, 15, 12, 0, tzinfo=dt.timezone.utc)
        ore = EveOreTypeFactory(create_price__average_price=20)
        main = self.user.profile.main_character
        alt = EveCharacterFactory()
        add_character_to_user(self.user, alt)
        character_1 = EveEntityCharacterFactory(
            id=main.character_id, name=main.character_name
        )
        character_2 = EveEntityCharacterFactory(
            id=alt.character_id, name=alt.character_name
        )
        for year, month in [(2021, 1), (2020, 12), (2020, 11), (2020, 10)]:
            for character, day in [
                (character_1, 1),
                (character_1, 2),
                (character_2, 1),
            ]:
                MiningLedgerRecordFactory(
                    refinery=self.refinery,
                    day=dt.date(year, month, day),
                    character=character,
                    ore_type=ore,
                    quantity=100,
                    user=self.user,
                )
        self.client.force_login(self.user)

        # when
        with patch(MODULE_PATH + ".now") as mock_now:
            mock_now.return_value = today
            response = self.client.get("/moonmining/report_user_mining_data")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        row = json_response_to_dict(response)[self.user.id]
        for num in range(4):
            with self.subTest(month=num):
                self.assertEqual(row[f"volume_month_{num}"], 3 * 100 * 10)
                self.assertEqual(row[f"price_month_{num}"], 3 * 100 * 20)

    def test_should_return_user_uploads_data(self):
        # given
        MoonFactory(products_updated_by=self.user)
        MoonFactory(products_updated_by=self.user)
        self.client.force_login(self.user)

        # when
        response = self.client.get("/moonmining/report_user_uploaded_data")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        user_data = [
            row
            for row in json_response_to_python(response)
            if row["name"] == self.user.profile.main_character.character_name
        ]
        self.assertEqual(user_data[0]["num_moons"], 2)


class TestReportsData_OrePrices(TestCase):
    def test_should_return_ore_prices(self):
        # given
        average_price = 2400.0
        group_name = "Rare Moon Asteroids"
        ore_name = "Cinnabar"
        oreType = EveOreTypeFactory(
            name=ore_name,
            create_price__average_price=average_price,
            eve_group__id=EveGroupId.RARE_MOON_ASTEROIDS,
            eve_group__name=group_name,
        )
        user = UserMainFactory(
            main_character__scopes=Owner.esi_scopes(),
            permissions__=[
                "moonmining.basic_access",
                "moonmining.reports_access",
            ],
        )
        self.client.force_login(user)

        # when
        response = self.client.get("/moonmining/report_ore_prices_data")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        ore = data[oreType.id]
        self.assertEqual(ore["name"], ore_name)
        self.assertEqual(ore["price"], average_price)
        self.assertEqual(ore["group"], group_name)
        self.assertEqual(ore["rarity_str"], "R32")
