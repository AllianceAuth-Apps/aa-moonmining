"""Forms."""

from django import forms

from moonmining.core import surveys


class MoonScanForm(forms.Form):
    """A form for moon scanning."""

    # Stripping would remove the indent that marks the first row as ore row.
    scan = forms.CharField(widget=forms.Textarea, strip=False)

    moon_count: int  # set when the survey is valid

    def clean_scan(self) -> str:
        """Reject text that is not a valid survey."""
        text = self.cleaned_data["scan"]
        try:
            parsed_surveys = surveys.parse(text)
        except surveys.SurveyError as ex:
            raise forms.ValidationError(str(ex)) from ex
        self.moon_count = len(parsed_surveys)
        return text
