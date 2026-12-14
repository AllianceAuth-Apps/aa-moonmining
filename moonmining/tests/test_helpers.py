import datetime as dt

from django.test import TestCase, tag

from app_utils.testdata_factories import UserMainFactory

from moonmining import helpers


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
