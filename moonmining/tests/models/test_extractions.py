from eveuniverse.tests.testdata.factories_2 import EveMarketPriceFactory

from app_utils.testing import NoSocketsTestCase

from moonmining.core.extractions import CalculatedExtraction
from moonmining.models import (
    EveOreType,
    Extraction,
    NotificationType,
    OreQualityClass,
)
from moonmining.tests.testdata.factories import (
    EveOreTypeFactory,
    ExtractionFactory,
    OreTypeMaterialFactory,
    RefineryFactory,
)


class TestEveOreTypeCalcRefinedValues(NoSocketsTestCase):
    def test_with_factories(self) -> None:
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
        got = cinnabar.calc_refined_value_per_unit(0.7)

        # then
        self.assertEqual(got, 4002.25)

    def test_should_skip_materials_without_price(self) -> None:
        # given
        ore_type: EveOreType = EveOreTypeFactory(
            create_price=False, create_type_materials=False
        )
        priced = OreTypeMaterialFactory(eve_type=ore_type, quantity=100)
        OreTypeMaterialFactory(eve_type=ore_type, quantity=50)  # no market price
        zero_priced = OreTypeMaterialFactory(eve_type=ore_type, quantity=20)
        EveMarketPriceFactory(eve_type=priced.material_eve_type, average_price=1000)
        EveMarketPriceFactory(eve_type=zero_priced.material_eve_type, average_price=0)

        # when
        result = ore_type.calc_refined_value_per_unit(1.0)

        # then
        self.assertEqual(result, 1000.0)


class TestEveOreTypePriceByVolume(NoSocketsTestCase):
    def test_should_return_price_for_volume(self):
        # given
        ore_type: EveOreType = EveOreTypeFactory(
            volume=10, create_price__average_price=5
        )
        # when
        result = ore_type.price_by_volume(1000)
        # then
        self.assertEqual(result, 500)

    def test_should_return_none_when_ore_has_no_volume(self):
        # given
        ore_type: EveOreType = EveOreTypeFactory(volume=0)
        # when
        result = ore_type.price_by_volume(1000)
        # then
        self.assertIsNone(result)


class TestEveOreTypeProfileUrl(NoSocketsTestCase):
    def test_should_return_correct_value(self):
        # given
        cinnabar = EveOreTypeFactory(id=45506)
        # when
        result = cinnabar.profile_url
        # then
        self.assertTrue(result)


class TestExtraction(NoSocketsTestCase):
    def test_should_convert_to_calculated_extraction(self):
        # given
        refinery = RefineryFactory()
        my_map = [
            (Extraction.Status.STARTED, CalculatedExtraction.Status.STARTED),
            (Extraction.Status.CANCELED, CalculatedExtraction.Status.CANCELED),
            (Extraction.Status.READY, CalculatedExtraction.Status.READY),
            (Extraction.Status.COMPLETED, CalculatedExtraction.Status.COMPLETED),
        ]
        for in_status, out_status in my_map:
            with self.subTest(status=in_status):
                extraction = ExtractionFactory(status=in_status, refinery=refinery)
                # when
                obj = extraction.to_calculated_extraction()
                # then
                self.assertEqual(obj.status, out_status)

    def test_should_return_none_for_jackpot_when_no_products(self):
        # given
        extraction = ExtractionFactory(create_products=False)
        # when
        result = extraction.calc_is_jackpot()
        # then
        self.assertIsNone(result)


class TestExtractionStatus(NoSocketsTestCase):
    def test_should_map_status_to_notification_type(self):
        cases = [
            (
                Extraction.Status.STARTED,
                NotificationType.MOONMINING_EXTRACTION_STARTED,
            ),
            (
                Extraction.Status.CANCELED,
                NotificationType.MOONMINING_EXTRACTION_CANCELLED,
            ),
            (
                Extraction.Status.READY,
                NotificationType.MOONMINING_EXTRACTION_FINISHED,
            ),
            (Extraction.Status.COMPLETED, NotificationType.MOONMINING_LASER_FIRED),
        ]
        for status, want in cases:
            with self.subTest(status=status):
                self.assertEqual(status.to_notification_type, want)

    def test_should_raise_error_when_mapping_undefined_status(self):
        with self.assertRaises(ValueError):
            _ = Extraction.Status.UNDEFINED.to_notification_type


class TestOreQualityClass2(NoSocketsTestCase):
    def test_from_eve_type(self):
        cases = [
            (
                "regular",
                EveOreTypeFactory(ore_quality_class=OreQualityClass.REGULAR),
                OreQualityClass.REGULAR,
            ),
            (
                "improved",
                EveOreTypeFactory(ore_quality_class=OreQualityClass.IMPROVED),
                OreQualityClass.IMPROVED,
            ),
            (
                "excellent",
                EveOreTypeFactory(ore_quality_class=OreQualityClass.EXCELLENT),
                OreQualityClass.EXCELLENT,
            ),
            (
                "undefined",
                EveOreTypeFactory(ore_quality_class=False),
                OreQualityClass.UNDEFINED,
            ),
        ]
        for name, ot, want in cases:
            with self.subTest(name=name):
                got = OreQualityClass.from_eve_type(ot)
                self.assertEqual(got, want)

    def test_should_return_correct_tag(self):
        self.assertIn("+100%", OreQualityClass.EXCELLENT.bootstrap_tag_html)
