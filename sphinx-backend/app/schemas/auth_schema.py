from marshmallow import Schema, fields, validate, EXCLUDE


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=6))


class RegisterSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=8))
    first_name = fields.Str(required=True, validate=validate.Length(min=1, max=80))
    last_name = fields.Str(required=True, validate=validate.Length(min=1, max=80))
    role_name = fields.Str(required=True, validate=validate.OneOf(['ADMIN', 'DOCTOR', 'NURSE', 'RECEPTIONIST']))


class RefreshTokenSchema(Schema):
    refresh_token = fields.Str(required=True)


class ForgotPasswordSchema(Schema):
    email = fields.Email(required=True)


class ResetPasswordSchema(Schema):
    token = fields.Str(required=True)
    new_password = fields.Str(required=True, validate=validate.Length(min=8))


class PatientRegisterSchema(Schema):
    """Public patient self-registration schema — strictly omits role_name parameter and safely ignores client extra fields."""
    class Meta:
        unknown = EXCLUDE

    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=8))
    first_name = fields.Str(required=True, validate=validate.Length(min=1, max=80))
    last_name = fields.Str(required=True, validate=validate.Length(min=1, max=80))
    dob = fields.Str(required=False, allow_none=True)
    date_of_birth = fields.Str(required=False, allow_none=True)
    gender = fields.Str(required=False, allow_none=True)
    phone = fields.Str(required=False, allow_none=True)
    address = fields.Str(required=False, allow_none=True)
    emergency_contact = fields.Str(required=False, allow_none=True)

