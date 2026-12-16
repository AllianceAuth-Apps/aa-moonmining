"""Survey views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from moonmining import tasks
from moonmining.forms import UploadSurveysForm


@permission_required(["moonmining.basic_access", "moonmining.upload_moon_scan"])
@login_required()
def upload_surveys(request):
    """Render upload surveys page."""
    form = UploadSurveysForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        text = form.cleaned_data["survey_text"]
        tasks.process_survey_input.delay(text, request.user.pk)
        messages.success(
            request,
            ngettext(
                "Survey submitted for %(count)d moon. "
                "You will receive a notification once processing is complete.",
                "Survey submitted for %(count)d moons. "
                "You will receive a notification once processing is complete.",
                form.moon_count,
            )
            % {"count": form.moon_count},
        )
        return redirect("moonmining:upload_surveys")
    context = {"page_title": _("Upload Moon Surveys"), "form": form}
    return render(request, "moonmining/upload_surveys.html", context=context)
