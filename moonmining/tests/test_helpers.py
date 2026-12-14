import datetime as dt
from http import HTTPStatus

import pook

from django.test import TestCase, tag
from eveuniverse.tests.testdata.factories_2 import EveEntityCharacterFactory

from app_utils.testdata_factories import UserMainFactory

from moonmining import helpers
from moonmining.tests.testdata.factories import make_esi_url


class TestRoundDatetime(TestCase):
    def test_should_round_up(self):
        # given
        my_dt = dt.datetime(2021, 4, 6, 20, 15, 0, 567000, tzinfo=dt.timezone.utc)
        # when/then
        self.assertEqual(
            dt.datetime(2021, 4, 6, 20, 15, 1, tzinfo=dt.timezone.utc),
            helpers.round_seconds(my_dt),
        )

    def test_should_round_down(self):
        # given
        my_dt = dt.datetime(2021, 4, 6, 20, 15, 0, 267000, tzinfo=dt.timezone.utc)
        # when/then
        self.assertEqual(
            dt.datetime(2021, 4, 6, 20, 15, 0, tzinfo=dt.timezone.utc),
            helpers.round_seconds(my_dt),
        )

    def test_should_do_nothing(self):
        # given
        my_dt = dt.datetime(2021, 4, 6, 20, 15, 0, tzinfo=dt.timezone.utc)
        # when/then
        self.assertEqual(
            dt.datetime(2021, 4, 6, 20, 15, 0, tzinfo=dt.timezone.utc),
            helpers.round_seconds(my_dt),
        )


# FIXME: enable for parallel tests
@tag("exclude-parallel")
class TestUserPermLookup(TestCase):
    def test_should_return_lookup(self):
        # given
        user = UserMainFactory(permissions__=["moonmining.extractions_access"])

        # when
        result = helpers.user_perms_lookup(
            user, ["moonmining.extractions_access", "moonmining.view_all_moons"]
        )

        # then
        excepted = {
            "moonmining": {
                "extractions_access": True,
                "view_all_moons": False,
            }
        }
        self.assertDictEqual(result, excepted)


class TestEveEntityGetOrCreateEsiSafe(TestCase):
    def test_should_return_existing_entity(self):
        # given
        character = EveEntityCharacterFactory()
        # when
        result = helpers.eve_entity_get_or_create_esi_safe(character.id)
        # then
        self.assertEqual(result, character)

    def test_should_return_none_when_id_is_none(self):
        # when
        result = helpers.eve_entity_get_or_create_esi_safe(None)
        # then
        self.assertIsNone(result)

    @pook.on
    def test_should_return_none_when_esi_fails(self):
        # given
        pook.post(
            make_esi_url("universe/names"),
            reply=HTTPStatus.INTERNAL_SERVER_ERROR,
            response_json={"error": "some error"},
        )
        # when
        result = helpers.eve_entity_get_or_create_esi_safe(90_000_001)
        # then
        self.assertIsNone(result)
