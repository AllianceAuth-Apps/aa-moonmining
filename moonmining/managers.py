"""Managers."""

from typing import TYPE_CHECKING, NamedTuple

from typing_extensions import override

from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist
from django.db import models, transaction
from django.db.models import ExpressionWrapper, F, FloatField, IntegerField, Q, Sum
from django.db.models.functions import Coalesce
from django.utils.timezone import now
from django.utils.translation import gettext_lazy as _
from esi.exceptions import HTTPClientError, HTTPServerError
from eveuniverse.managers import EveTypeManager
from eveuniverse.models import EveMoon

from allianceauth.notifications import notify
from allianceauth.services.hooks import get_extension_logger

from moonmining.app_settings import (
    MOONMINING_REPROCESSING_YIELD,
    MOONMINING_USE_REPROCESS_PRICING,
)
from moonmining.constants import EveCategoryId
from moonmining.core import surveys
from moonmining.core.extractions import CalculatedExtraction
from moonmining.helpers import eve_entity_get_or_create_esi_safe

if TYPE_CHECKING:
    from moonmining.models import Extraction, Moon

MAX_THREAD_WORKERS = 20
BULK_BATCH_SIZE = 500
logger = get_extension_logger(__name__)


class ProcessedSurvey(NamedTuple):
    """Processed result of a survey for a moon."""

    moon_name: str
    success: bool
    reason: str


def _esi_failure_reason(ex: HTTPClientError | HTTPServerError) -> str:
    status = f"ESI error {ex.status_code}"
    text = getattr(ex.data, "error", None)
    return f"{text} ({status})" if text else status


class EveOreTypeManger(EveTypeManager):
    """Manager for ore types."""

    @override
    def get_queryset(self):
        """Return ore types only."""
        return (
            super()
            .get_queryset()
            .select_related("eve_group")
            .filter(published=True)
            .filter(eve_group__eve_category_id=EveCategoryId.ASTEROID)
        )

    def update_current_prices(self, use_process_pricing: bool | None = None):
        """Update current prices for all ores."""
        from moonmining.models import EveOreType, EveOreTypeExtras

        if use_process_pricing is None:
            use_process_pricing = MOONMINING_USE_REPROCESS_PRICING

        obj: EveOreType
        for obj in self.filter(published=True).select_related("market_price"):
            if use_process_pricing:
                price = obj.calc_refined_value_per_unit(MOONMINING_REPROCESSING_YIELD)
                pricing_method = EveOreTypeExtras.PricingMethod.REPROCESSED_MATERIALS
            else:
                try:
                    price = obj.market_price.average_price
                    pricing_method = EveOreTypeExtras.PricingMethod.EVE_CLIENT
                except ObjectDoesNotExist:
                    price = None
                    pricing_method = EveOreTypeExtras.PricingMethod.UNKNOWN
            EveOreTypeExtras.objects.update_or_create(
                ore_type=obj,
                defaults={"current_price": price, "pricing_method": pricing_method},
            )


class MiningLedgerRecordManager(models.Manager):
    """Manager for mining ledger records."""

    @override
    def get_queryset(self):
        """Add calculated values to all object."""
        sum_price = ExpressionWrapper(
            F("quantity") * Coalesce(F("unit_price"), 0.0),
            output_field=FloatField(),
        )
        sum_volume = ExpressionWrapper(
            F("quantity") * F("ore_type__volume"), output_field=IntegerField()
        )
        return (
            super()
            .get_queryset()
            .select_related("ore_type", "ore_type__extras")
            .annotate(unit_price=F("ore_type__extras__current_price"))
            .annotate(total_price=Sum(sum_price))
            .annotate(total_volume=Sum(sum_volume))
        )


class MoonQuerySet(models.QuerySet):
    """Query set for moons."""

    def selected_related_defaults(self) -> models.QuerySet:
        """Apply default select_related."""
        return self.select_related(
            "eve_moon",
            "eve_moon__eve_planet__eve_solar_system",
            "eve_moon__eve_planet__eve_solar_system__eve_constellation__eve_region",
            "refinery",
            "refinery__eve_type",
            "refinery__owner",
            "refinery__owner__corporation",
            "refinery__owner__corporation__alliance",
            "label",
        )

    def visible_to_user(self, user: User) -> models.QuerySet:
        """Return moons the user can find in the moons list, extractions or reports."""
        if user.has_perm("moonmining.view_all_moons"):
            return self

        visible = Q(pk__in=[])
        if user.has_perm("moonmining.extractions_access") or user.has_perm(
            "moonmining.reports_access"
        ):
            visible |= Q(refinery__isnull=False)

        if user.has_perm("moonmining.upload_moon_scan"):
            visible |= Q(products_updated_by=user)

        return self.filter(visible)


class MoonManagerBase(models.Manager):
    """Manager for moons."""

    def update_moons_from_survey(self, text: str, user: User | None = None) -> bool:
        """Update moons from survey input.

        Args:
            text: raw text input from user containing moon survey data
            user: (optional) user who submitted the data
        """
        try:
            parsed_surveys = surveys.parse(text)
        except surveys.SurveyError as ex:
            # Should not happen, because the form rejects invalid surveys.
            logger.error("Survey from user %s is invalid: %s", user, ex)
            if user:
                notify(
                    user=user,
                    title=_("Moon survey rejected: Invalid input"),
                    message=str(ex),
                    level="danger",
                )
            return False

        process_results, success = self._process_surveys(parsed_surveys, user)
        if user:
            success = self._send_survey_process_report_to_user(
                process_results, user, success
            )
        return success

    def _process_surveys(
        self, parsed_surveys: list[surveys.ParsedSurvey], user: User | None
    ) -> tuple[list[ProcessedSurvey], bool]:
        overall_success = True
        process_results = []
        for survey in parsed_surveys:
            try:
                moon = self._update_or_create_from_survey(survey, user)
                logger.info("Added moon survey for %s", moon.name)

            except (HTTPClientError, HTTPServerError) as ex:
                # No traceback, because this is not a bug, e.g. an invalid moon ID.
                reason = _esi_failure_reason(ex)
                logger.warning("Survey for %s failed: %s", survey[0][0], reason)
                overall_success = success = False
            except Exception as ex:
                # FIXME: Reduce broad exception
                logger.warning(
                    "An issue occurred while processing the following moon survey: %s",
                    survey,
                    exc_info=True,
                )
                reason = type(ex).__name__
                overall_success = success = False
            else:
                success = True
                reason = ""

            process_results.append(
                ProcessedSurvey(
                    moon_name=survey[0][0],
                    success=success,
                    reason=reason,
                )
            )
        return process_results, overall_success

    def _update_or_create_from_survey(
        self, survey: surveys.ParsedSurvey, user: User | None
    ) -> "Moon":
        from moonmining.models import EveOreType, MoonProduct

        product_rows = survey[1:]
        eve_moon = EveMoon.objects.get_or_create_esi(id=product_rows[0][6])[0]
        ore_types = [
            EveOreType.objects.get_or_create_esi(id=row[3])[0] for row in product_rows
        ]

        # Create our own moon only after all ESI lookups have worked,
        # else it would remain in the moon list without ores.
        moon = self.get_or_create(eve_moon=eve_moon)[0]
        moon_products = [
            MoonProduct(moon=moon, amount=row[2], ore_type=ore_type)
            for row, ore_type in zip(product_rows, ore_types, strict=True)
        ]
        moon.update_products(moon_products, updated_by=user)
        return moon

    @staticmethod
    def _send_survey_process_report_to_user(
        process_results: list[ProcessedSurvey],
        user: User,
        success: bool,
    ) -> bool:
        message = "We have completed processing your moon survey input:\n\n"
        for num, process_result in enumerate(process_results):
            moon_name = process_result.moon_name
            if process_result.success:
                status = "OK"
            else:
                status = f"FAILED - {process_result.reason}"
                success = False
            message += f"#{num + 1}: {moon_name}: {status}\n"

        title_detail = "OK" if success else "FAILED"
        notify(
            user=user,
            title=_("Moon survey input processing results: %s") % title_detail,
            message=message,
            level="success" if success else "danger",
        )
        return success


MoonManager = MoonManagerBase.from_queryset(MoonQuerySet)


class ExtractionQuerySet(models.QuerySet):
    """Query set for extractions."""

    def selected_related_defaults(self) -> models.QuerySet:
        """Apply default select related."""
        return self.select_related(
            "refinery",
            "refinery__moon",
            "refinery__moon__eve_moon",
            "refinery__owner",
            "refinery__owner__corporation",
            "refinery__owner__corporation__alliance",
            "refinery__moon__label",
        )

    def update_status(self):
        """Update status of given extractions according to current time."""
        self.exclude(
            status__in=[self.model.Status.READY, self.model.Status.CANCELED]
        ).filter(
            chunk_arrival_at__lte=now(),
            auto_fracture_at__gt=now(),
        ).update(status=self.model.Status.READY)
        self.exclude(
            status__in=[self.model.Status.COMPLETED, self.model.Status.CANCELED]
        ).filter(auto_fracture_at__lte=now()).update(status=self.model.Status.COMPLETED)

    def annotate_volume(self) -> models.QuerySet:
        """Add volume of all products"""
        return self.annotate(volume=Sum("products__volume"))


class ExtractionManagerBase(models.Manager):
    """Manager for extractions."""

    def update_from_calculated(self, calculated: CalculatedExtraction) -> bool:
        """Update an extraction object from related calculated extraction
        when there is new information.

        Return True when updated, else False.
        """
        from moonmining.models import EveOreType, ExtractionProduct

        try:
            extraction = self._find_matching_extraction(calculated)
        except self.model.DoesNotExist:
            logger.debug("%s: Could not find matching extraction", calculated)
            return False

        needs_update, status_changed = self._calc_update_need_and_status_change(
            calculated, extraction
        )

        updated = False
        if needs_update:
            extraction.save()
            updated = True

        if calculated.products and (status_changed or not extraction.products.exists()):
            # preload eve ore types before transaction starts
            EveOreType.objects.bulk_get_or_create_esi(
                ids=[product.ore_type_id for product in calculated.products]
            )
            products = [
                ExtractionProduct(
                    extraction=extraction,
                    ore_type_id=product.ore_type_id,
                    volume=product.volume,
                )
                for product in calculated.products
            ]
            with transaction.atomic():
                ExtractionProduct.objects.filter(extraction=extraction).delete()
                ExtractionProduct.objects.bulk_create(
                    products, batch_size=BULK_BATCH_SIZE
                )
            extraction.update_calculated_properties()
            updated = True
        return updated

    def _find_matching_extraction(
        self, calculated: CalculatedExtraction
    ) -> "Extraction":
        if calculated.chunk_arrival_at:
            return self.get(
                refinery_id=calculated.refinery_id,
                chunk_arrival_at=calculated.chunk_arrival_at,
            )

        if calculated.auto_fracture_at:
            return self.get(
                refinery_id=calculated.refinery_id,
                auto_fracture_at=calculated.auto_fracture_at,
            )

        logger.debug(
            "%s: Not enough data to search for matching extraction", calculated
        )
        raise self.model.DoesNotExist

    def _calc_update_need_and_status_change(
        self, calculated: CalculatedExtraction, extraction: "Extraction"
    ) -> tuple[bool, bool]:
        needs_update = False
        if calculated.canceled_at and not extraction.canceled_at:
            extraction.canceled_at = calculated.canceled_at
            needs_update = True

        if calculated.canceled_by and not extraction.canceled_by:
            extraction.canceled_by = eve_entity_get_or_create_esi_safe(
                calculated.canceled_by
            )
            needs_update = True

        if calculated.fractured_by and not extraction.fractured_by:
            extraction.fractured_by = eve_entity_get_or_create_esi_safe(
                calculated.fractured_by
            )
            needs_update = True

        if calculated.fractured_at and not extraction.fractured_at:
            extraction.fractured_at = calculated.fractured_at
            needs_update = True

        if self.model.Status.from_calculated(calculated) != extraction.status:
            extraction.status = self.model.Status.from_calculated(calculated)
            needs_update = True
            status_changed = True
        else:
            status_changed = False

        if calculated.started_by and not extraction.started_by:
            extraction.started_by = eve_entity_get_or_create_esi_safe(
                calculated.started_by
            )
            needs_update = True
        return needs_update, status_changed


ExtractionManager = ExtractionManagerBase.from_queryset(ExtractionQuerySet)
