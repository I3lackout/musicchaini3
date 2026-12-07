"""WTForms used by auth routes (extracted from legacy monolith)."""

from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length


class SignupForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=25)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6)])
    submit = SubmitField("Sign Up")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    otp = StringField("2FA Code")
    submit = SubmitField("Login")


class ResendVerificationForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    submit = SubmitField("Resend Verification Email")


class DeleteAccountForm(FlaskForm):
    """Form for account deletion with CSRF protection."""
    confirmation_text = StringField("Confirmation", validators=[DataRequired()])


class CSRFOnlyForm(FlaskForm):
    """Minimal form for CSRF token on pages without other fields."""
    pass
