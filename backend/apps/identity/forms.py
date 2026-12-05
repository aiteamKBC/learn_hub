"""Extra sign-up fields. allauth headless validates the POST /auth/signup body with this
form, so the optional LinkedIn link arrives with the email and password."""

from django import forms


class SignupForm(forms.Form):
    linkedin_url = forms.CharField(max_length=300, required=False)

    def clean_linkedin_url(self):
        from core.errors import ServiceError

        from .services import clean_linkedin

        try:
            return clean_linkedin(self.cleaned_data.get("linkedin_url"))
        except ServiceError as e:
            raise forms.ValidationError(e.message, code="bad_linkedin") from e

    def signup(self, request, user):
        link = self.cleaned_data.get("linkedin_url") or ""
        if link:
            user.linkedin_url = link
            user.save(update_fields=["linkedin_url"])
