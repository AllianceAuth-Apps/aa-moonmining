"""Forms."""

from django import forms

from moonmining.core import surveys


class UploadSurveysForm(forms.Form):
    """A form for uploading moon surveys."""

    # Stripping would remove the indent that marks the first row as ore row.
    survey_text = forms.CharField(widget=forms.Textarea, strip=False)

    moon_count: int  # set when the survey is valid

    def clean_survey_text(self) -> str:
        """Reject text that is not a valid survey."""
        text = self.cleaned_data["survey_text"]
        try:
            parsed_surveys = surveys.parse(text)
        except surveys.SurveyError as ex:
            raise forms.ValidationError(str(ex)) from ex
        self.moon_count = len(parsed_surveys)
        return text
