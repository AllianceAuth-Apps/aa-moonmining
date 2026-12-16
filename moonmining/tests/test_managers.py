import datetime as dt
from http import HTTPStatus
from types import SimpleNamespace
from unittest.mock import patch

import pook

from django.db.models import Sum
from django.test import TestCase
from django.utils.timezone import now
from esi.exceptions import HTTPClientError, HTTPServerError
from eveuniverse.tests.testdata.factories_2 import (
    EveEntityCharacterFactory,
    EveMarketPriceFactory,
    EveMoonFactory,
)

from app_utils.testing import NoSocketsTestCase

from moonmining.core.extractions import (
    CalculatedExtraction,
    CalculatedExtractionProduct,
)
from moonmining.models import (
    EveOreType,
    EveOreTypeExtras,
    Extraction,
    MiningLedgerRecord,
    Moon,
)
from moonmining.tests.testdata.factories import (
    EveOreTypeFactory,
    ExtractionFactory,
    MiningLedgerRecordFactory,
    OreTypeMaterialFactory,
    RefineryFactory,
    UserMainMemberFactory,
    make_esi_url,
)
from moonmining.tests.testdata.survey_data import fetch_survey_data

MANAGERS_PATH = "moonmining.managers"


class TestEveOreTypeManager(NoSocketsTestCase):
    @patch(MANAGERS_PATH + ".MOONMINING_USE_REPROCESS_PRICING", False)
    def test_should_update_current_prices_with_market_price(self):
        # given
        ore_type = EveOreTypeFactory(create_price=False)
        average_price = 42
        EveMarketPriceFactory(eve_type=ore_type, average_price=average_price)

        # when
        EveOreType.objects.update_current_prices()

        # then
        self.assertEqual(ore_type.extras.current_price, average_price)

    @patch(MANAGERS_PATH + ".MOONMINING_REPROCESSING_YIELD", 0.7)
    @patch(MANAGERS_PATH + ".MOONMINING_USE_REPROCESS_PRICING", True)
    def test_should_update_current_prices_with_reprocessed_value(self):
        # given
        cinnabar: EveOreType = EveOreTypeFactory(
            create_price=False, create_type_materials=False
        )
        tungsten = OreTypeMaterialFactory(eve_type=cinnabar, quantity=10)
        mercury = OreTypeMaterialFactory(eve_type=cinnabar, quantity=50)
        evaporite_deposits = OreTypeMaterialFactory(eve_type=cinnabar, quantity=15)
        EveMarketPriceFactory(eve_type=tungsten.material_eve_type, average_price=7000)
        EveMarketPriceFactory(eve_type=mercury.material_eve_type, average_price=9750)
        EveMarketPriceFactory(
            eve_type=evaporite_deposits.material_eve_type, average_price=950
        )

        # when
        EveOreType.objects.update_current_prices()

        # then
        self.assertEqual(cinnabar.extras.current_price, 4002.25)

    @patch(MANAGERS_PATH + ".MOONMINING_USE_REPROCESS_PRICING", False)
    def test_should_set_unknown_pricing_when_ore_has_no_market_price(self):
        # given
        ore_type = EveOreTypeFactory(create_price=False)

        # when
        EveOreType.objects.update_current_prices()

        # then
        ore_type.extras.refresh_from_db()
        self.assertIsNone(ore_type.extras.current_price)
        self.assertEqual(
            ore_type.extras.pricing_method, EveOreTypeExtras.PricingMethod.UNKNOWN
        )

    @patch(MANAGERS_PATH + ".MOONMINING_USE_REPROCESS_PRICING", False)
    def test_should_use_reprocess_pricing_when_requested_explicitly(self):
        # given
        ore_type = EveOreTypeFactory(create_price=False, create_type_materials=False)
        material = OreTypeMaterialFactory(eve_type=ore_type, quantity=10)
        EveMarketPriceFactory(eve_type=material.material_eve_type, average_price=100)

        # when
        EveOreType.objects.update_current_prices(use_process_pricing=True)

        # then
        ore_type.extras.refresh_from_db()
        self.assertEqual(
            ore_type.extras.pricing_method,
            EveOreTypeExtras.PricingMethod.REPROCESSED_MATERIALS,
        )


class TestExtractionManager(TestCase):
    def test_should_update_completed(self):
        # given
        refinery = RefineryFactory()
        extraction_1 = ExtractionFactory(
            refinery=refinery,
            started_at=dt.datetime(2021, 1, 1, 1, 0, tzinfo=dt.timezone.utc),
            chunk_arrival_at=dt.datetime(2021, 1, 1, 12, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2021, 1, 1, 15, 0, tzinfo=dt.timezone.utc),
            status=Extraction.Status.STARTED,
            create_products=False,
        )
        extraction_2 = ExtractionFactory(
            refinery=refinery,
            started_at=dt.datetime(2021, 1, 1, 2, 0, tzinfo=dt.timezone.utc),
            chunk_arrival_at=dt.datetime(2021, 1, 1, 15, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2021, 1, 1, 18, 0, tzinfo=dt.timezone.utc),
            status=Extraction.Status.STARTED,
            create_products=False,
        )
        extraction_3 = ExtractionFactory(
            refinery=refinery,
            started_at=dt.datetime(2021, 1, 1, 3, 0, tzinfo=dt.timezone.utc),
            chunk_arrival_at=dt.datetime(2021, 1, 1, 18, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2021, 1, 1, 21, 0, tzinfo=dt.timezone.utc),
            status=Extraction.Status.STARTED,
            create_products=False,
        )
        extraction_4 = ExtractionFactory(
            refinery=refinery,
            started_at=dt.datetime(2021, 1, 1, 4, 0, tzinfo=dt.timezone.utc),
            chunk_arrival_at=dt.datetime(2021, 1, 1, 4, 0, tzinfo=dt.timezone.utc),
            auto_fracture_at=dt.datetime(2021, 1, 1, 7, 0, tzinfo=dt.timezone.utc),
            status=Extraction.Status.CANCELED,
            create_products=False,
        )

        # when
        with patch(MANAGERS_PATH + ".now") as mock_now:
            mock_now.return_value = dt.datetime(
                2021, 1, 1, 15, 30, tzinfo=dt.timezone.utc
            )
            Extraction.objects.all().update_status()

        # then
        extraction_1.refresh_from_db()
        self.assertEqual(extraction_1.status, Extraction.Status.COMPLETED)
        extraction_2.refresh_from_db()
        self.assertEqual(extraction_2.status, Extraction.Status.READY)
        extraction_3.refresh_from_db()
        self.assertEqual(extraction_3.status, Extraction.Status.STARTED)
        extraction_4.refresh_from_db()
        self.assertEqual(extraction_4.status, Extraction.Status.CANCELED)


class TestExtractionManagerUpdateFromCalculated(NoSocketsTestCase):
    def test_should_match_by_auto_fracture_when_chunk_arrival_unknown(self):
        # given
        extraction = ExtractionFactory(
            status=Extraction.Status.STARTED, create_products=False
        )
        ore_type = EveOreTypeFactory()
        calculated = CalculatedExtraction(
            refinery_id=extraction.refinery_id,
            status=CalculatedExtraction.Status.READY,
            auto_fracture_at=extraction.auto_fracture_at,
            products=[CalculatedExtractionProduct(ore_type.id, 1000.0)],
        )

        # when
        result = Extraction.objects.update_from_calculated(calculated)

        # then
        self.assertTrue(result)
        extraction.refresh_from_db()
        self.assertEqual(extraction.status, Extraction.Status.READY)
        self.assertEqual(extraction.products.get().ore_type, ore_type)

    def test_should_not_update_when_calculated_has_no_dates(self):
        # given
        extraction = ExtractionFactory(
            status=Extraction.Status.STARTED, create_products=False
        )
        calculated = CalculatedExtraction(
            refinery_id=extraction.refinery_id,
            status=CalculatedExtraction.Status.CANCELED,
            canceled_at=now(),
        )

        # when
        result = Extraction.objects.update_from_calculated(calculated)

        # then
        self.assertFalse(result)
        extraction.refresh_from_db()
        self.assertEqual(extraction.status, Extraction.Status.STARTED)
        self.assertIsNone(extraction.canceled_at)

    def test_should_not_overwrite_existing_started_by(self):
        # given
        started_by = EveEntityCharacterFactory()
        extraction = ExtractionFactory(
            status=Extraction.Status.STARTED,
            started_by=started_by,
            create_products=False,
        )
        other_character = EveEntityCharacterFactory()
        calculated = CalculatedExtraction(
            refinery_id=extraction.refinery_id,
            status=CalculatedExtraction.Status.STARTED,
            chunk_arrival_at=extraction.chunk_arrival_at,
            started_by=other_character.id,
        )

        # when
        result = Extraction.objects.update_from_calculated(calculated)

        # then
        self.assertFalse(result)
        extraction.refresh_from_db()
        self.assertEqual(extraction.started_by, started_by)

    def test_should_add_missing_canceled_by_on_later_update(self):
        # given
        canceled_at = now()
        extraction = ExtractionFactory(
            status=Extraction.Status.CANCELED,
            canceled_at=canceled_at,
            canceled_by=None,
            create_products=False,
        )
        character = EveEntityCharacterFactory()
        calculated = CalculatedExtraction(
            refinery_id=extraction.refinery_id,
            status=CalculatedExtraction.Status.CANCELED,
            chunk_arrival_at=extraction.chunk_arrival_at,
            canceled_at=canceled_at,
            canceled_by=character.id,
        )

        # when
        result = Extraction.objects.update_from_calculated(calculated)

        # then
        self.assertTrue(result)
        extraction.refresh_from_db()
        self.assertEqual(extraction.canceled_by, character)

    def test_should_not_overwrite_existing_canceled_by(self):
        # given
        canceled_at = now()
        canceled_by = EveEntityCharacterFactory()
        extraction = ExtractionFactory(
            status=Extraction.Status.CANCELED,
            canceled_at=canceled_at,
            canceled_by=canceled_by,
            create_products=False,
        )
        other_character = EveEntityCharacterFactory()
        calculated = CalculatedExtraction(
            refinery_id=extraction.refinery_id,
            status=CalculatedExtraction.Status.CANCELED,
            chunk_arrival_at=extraction.chunk_arrival_at,
            canceled_at=canceled_at,
            canceled_by=other_character.id,
        )

        # when
        result = Extraction.objects.update_from_calculated(calculated)

        # then
        self.assertFalse(result)
        extraction.refresh_from_db()
        self.assertEqual(extraction.canceled_by, canceled_by)

    def test_should_cancel_extraction_when_canceled_by_can_not_be_resolved(self):
        # given
        extraction = ExtractionFactory(
            status=Extraction.Status.STARTED, create_products=False
        )
        canceled_at = now()
        calculated = CalculatedExtraction(
            refinery_id=extraction.refinery_id,
            status=CalculatedExtraction.Status.CANCELED,
            chunk_arrival_at=extraction.chunk_arrival_at,
            canceled_at=canceled_at,
            canceled_by=90_000_001,
        )

        # when
        with patch(
            MANAGERS_PATH + ".eve_entity_get_or_create_esi_safe", return_value=None
        ):
            result = Extraction.objects.update_from_calculated(calculated)

        # then
        self.assertTrue(result)
        extraction.refresh_from_db()
        self.assertEqual(extraction.status, Extraction.Status.CANCELED)
        self.assertEqual(extraction.canceled_at, canceled_at)
        self.assertIsNone(extraction.canceled_by)


class TestMiningLedgerRecordManager(NoSocketsTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.refinery = RefineryFactory()

    def _create_equal_records(self):
        ore_type = EveOreTypeFactory(volume=10, create_price__average_price=20)
        for day in (1, 2):
            MiningLedgerRecordFactory(
                refinery=self.refinery,
                day=dt.date(2021, 1, day),
                ore_type=ore_type,
                quantity=100,
            )

    def test_should_calculate_price_and_volume_per_record(self):
        # given
        self._create_equal_records()
        # when
        records = list(MiningLedgerRecord.objects.all())
        # then
        self.assertEqual([obj.total_volume for obj in records], [1000, 1000])
        self.assertEqual([obj.total_price for obj in records], [2000, 2000])

    def test_should_add_up_equal_records_in_full(self):
        # given
        self._create_equal_records()
        # when
        totals = MiningLedgerRecord.objects.aggregate(
            price=Sum("total_price"), volume=Sum("total_volume")
        )
        # then
        self.assertEqual(totals, {"price": 4000, "volume": 2000})

    def test_should_return_zero_price_when_ore_has_no_price(self):
        # given
        MiningLedgerRecordFactory(
            refinery=self.refinery,
            ore_type=EveOreTypeFactory(volume=10, create_price=False),
            quantity=100,
        )
        # when
        record = MiningLedgerRecord.objects.get()
        # then
        self.assertEqual(record.total_volume, 1000)
        self.assertEqual(record.total_price, 0)


class TestProcessSurveyInput(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.survey_data = fetch_survey_data()

    @patch(MANAGERS_PATH + ".notify", new=lambda *args, **kwargs: None)
    def test_should_process_survey_normally(self):
        # given
        user = UserMainMemberFactory()
        EveMoonFactory(
            id=40161708,
            name="Auga V - Moon 1",
            eve_planet__id=40161707,
            eve_planet__name="Auga V",
            eve_planet__eve_solar_system__id=30002542,
            eve_planet__eve_solar_system__name="Auga",
        )
        EveMoonFactory(
            id=40161709,
            name="Auga V - Moon 2",
            eve_planet__id=40161708,
            eve_planet__name="Auga V",
            eve_planet__eve_solar_system__id=30002542,
            eve_planet__eve_solar_system__name="Auga",
        )
        EveOreTypeFactory(id=45492, name="Bitumens")
        EveOreTypeFactory(id=45494, name="Cobaltite")
        EveOreTypeFactory(id=45506, name="Cinnabar")
        EveOreTypeFactory(id=46676, name="Cubic Bistot")
        EveOreTypeFactory(id=46678, name="Flawless Arkonor")
        EveOreTypeFactory(id=46689, name="Stable Veldspar")

        # when
        result = Moon.objects.update_moons_from_survey(self.survey_data.get(2), user)

        # then
        self.assertTrue(result)
        m1 = Moon.objects.get(pk=40161708)
        self.assertEqual(m1.products_updated_by, user)
        self.assertAlmostEqual(m1.products_updated_at, now(), delta=dt.timedelta(30))
        self.assertEqual(m1.products.count(), 4)
        self.assertEqual(m1.products.get(ore_type_id=45506).amount, 0.19)
        self.assertEqual(m1.products.get(ore_type_id=46676).amount, 0.23)
        self.assertEqual(m1.products.get(ore_type_id=46678).amount, 0.25)
        self.assertEqual(m1.products.get(ore_type_id=46689).amount, 0.33)

        m2 = Moon.objects.get(pk=40161709)
        self.assertEqual(m2.products_updated_by, user)
        self.assertAlmostEqual(m2.products_updated_at, now(), delta=dt.timedelta(30))
        self.assertEqual(m2.products.count(), 4)
        self.assertEqual(m2.products.get(ore_type_id=45492).amount, 0.27)
        self.assertEqual(m2.products.get(ore_type_id=45494).amount, 0.23)
        self.assertEqual(m2.products.get(ore_type_id=46676).amount, 0.21)
        self.assertEqual(m2.products.get(ore_type_id=46678).amount, 0.29)

    @patch(MANAGERS_PATH + ".notify", spec=True)
    def test_should_reject_input_when_one_moon_is_invalid(self, mock_notify):
        # given
        user = UserMainMemberFactory()
        EveMoonFactory(id=40161708, name="Auga V - Moon 1")
        EveMoonFactory(id=40161709, name="Auga V - Moon 2")
        EveOreTypeFactory(id=45492, name="Bitumens")
        EveOreTypeFactory(id=45506, name="Cinnabar")
        rows = [
            ["Auga V - Moon 1"],
            ["", "Cinnabar", "0.19", "45506", "30002542", "40161707", "40161708"],
            ["Auga V - Moon 2"],
            ["", "Bitumens", "0.27"],
        ]
        text = "\n".join("\t".join(row) for row in rows)

        # when
        with self.assertLogs("extensions." + MANAGERS_PATH, "ERROR") as logs:
            result = Moon.objects.update_moons_from_survey(text, user)

        # then
        self.assertFalse(result)
        self.assertFalse(Moon.objects.exists())
        reason = "Auga V - Moon 2: invalid row for Bitumens"
        self.assertIn(reason, logs.output[0])
        mock_notify.assert_called_once_with(
            user=user,
            title="Moon survey rejected: Invalid input",
            message=reason,
            level="danger",
        )

    @pook.on
    @patch(MANAGERS_PATH + ".notify", spec=True)
    def test_should_report_unknown_moon_and_save_the_others(self, mock_notify):
        # given
        user = UserMainMemberFactory()
        EveMoonFactory(id=40161708, name="Auga V - Moon 1")
        EveOreTypeFactory(id=45492, name="Bitumens")
        EveOreTypeFactory(id=45506, name="Cinnabar")
        pook.get(
            make_esi_url("universe/moons/49999999"),
            reply=HTTPStatus.NOT_FOUND,
            response_json={"error": "Moon not found"},
        )
        rows = [
            ["Auga V - Moon 1"],
            ["", "Cinnabar", "0.19", "45506", "30002542", "40161707", "40161708"],
            ["Auga V - Moon 2"],
            ["", "Bitumens", "0.27", "45492", "30002542", "40161707", "49999999"],
        ]
        text = "\n".join("\t".join(row) for row in rows)

        # when
        with self.assertLogs("extensions." + MANAGERS_PATH, "WARNING") as logs:
            result = Moon.objects.update_moons_from_survey(text, user)

        # then
        self.assertFalse(result)
        self.assertEqual(
            [record.getMessage() for record in logs.records],
            ["Survey for Auga V - Moon 2 failed: Moon not found (ESI error 404)"],
        )
        self.assertIsNone(logs.records[0].exc_info)
        self.assertEqual(Moon.objects.get().pk, 40161708)
        lines = mock_notify.call_args.kwargs["message"].splitlines()
        self.assertEqual(
            [line.strip() for line in lines[2:]],
            [
                "#1: Auga V - Moon 1: OK",
                "#2: Auga V - Moon 2: FAILED - Moon not found (ESI error 404)",
            ],
        )

    @pook.on
    @patch(MANAGERS_PATH + ".notify", spec=True)
    def test_should_not_create_moon_when_ore_is_unknown(self, mock_notify):
        # given
        user = UserMainMemberFactory()
        EveMoonFactory(id=40161708, name="Auga V - Moon 1")
        EveOreTypeFactory(id=45506, name="Cinnabar")
        pook.get(
            make_esi_url("universe/types/99"),
            reply=HTTPStatus.NOT_FOUND,
            response_json={"error": "Type not found"},
        )
        rows = [
            ["Auga V - Moon 1"],
            ["", "Cinnabar", "0.19", "45506", "30002542", "40161707", "40161708"],
            ["", "Bitumens", "0.27", "99", "30002542", "40161707", "40161708"],
        ]
        text = "\n".join("\t".join(row) for row in rows)

        # when
        result = Moon.objects.update_moons_from_survey(text, user)

        # then
        self.assertFalse(result)
        self.assertIn(
            "#1: Auga V - Moon 1: FAILED - Type not found (ESI error 404)",
            mock_notify.call_args.kwargs["message"],
        )
        self.assertFalse(Moon.objects.exists())

    def test_should_report_reason_when_processing_failed(self):
        error_data = SimpleNamespace(error="Bad gateway")
        cases = [
            (
                HTTPServerError(status_code=502, headers={}, data=error_data),
                "Bad gateway (ESI error 502)",
                False,
            ),
            (
                HTTPServerError(status_code=502, headers={}, data=None),
                "ESI error 502",
                False,
            ),
            (
                HTTPClientError(status_code=420, headers={}, data="x"),
                "ESI error 420",
                False,
            ),
            (ValueError("technical details"), "ValueError", True),
        ]
        user = UserMainMemberFactory()
        text = "Auga V - Moon 1\n\tCinnabar\t0.19\t45506\t30002542\t40161707\t40161708"
        for exception, reason, has_traceback in cases:
            with (
                self.subTest(reason),
                patch(MANAGERS_PATH + ".notify", spec=True) as mock_notify,
                patch(
                    MANAGERS_PATH + ".EveMoon.objects.get_or_create_esi",
                    side_effect=exception,
                ),
                self.assertLogs("extensions." + MANAGERS_PATH, "WARNING") as logs,
            ):
                # when
                result = Moon.objects.update_moons_from_survey(text, user)

                # then
                self.assertFalse(result)
                message = mock_notify.call_args.kwargs["message"]
                self.assertEqual(
                    message.splitlines()[-1], f"#1: Auga V - Moon 1: FAILED - {reason}"
                )
                self.assertEqual(bool(logs.records[0].exc_info), has_traceback)

    @patch(MANAGERS_PATH + ".notify", new=lambda *args, **kwargs: None)
    def test_should_process_last_moon_when_input_ends_with_newline(self):
        # given
        user = UserMainMemberFactory()
        EveMoonFactory(id=40161708, name="Auga V - Moon 1")
        EveMoonFactory(id=40161709, name="Auga V - Moon 2")
        EveOreTypeFactory(id=45492, name="Bitumens")
        EveOreTypeFactory(id=45506, name="Cinnabar")
        rows = [
            ["Auga V - Moon 1"],
            ["", "Cinnabar", "0.19", "45506", "30002542", "40161707", "40161708"],
            ["Auga V - Moon 2"],
            ["", "Bitumens", "0.27", "45492", "30002542", "40161707", "40161709"],
        ]
        text = "\n".join("\t".join(row) for row in rows) + "\n"

        # when
        result = Moon.objects.update_moons_from_survey(text, user)

        # then
        self.assertTrue(result)
        m1 = Moon.objects.get(pk=40161708)
        self.assertEqual(m1.products.get(ore_type_id=45506).amount, 0.19)
        m2 = Moon.objects.get(pk=40161709)
        self.assertEqual(m2.products.get(ore_type_id=45492).amount, 0.27)
