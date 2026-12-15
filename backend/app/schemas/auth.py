import re
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)


def normalize_phone(value: str) -> str:
    value = re.sub(r"[\s().-]", "", value)
    if re.fullmatch(r"0[0-9]{9}", value):
        value = "+84" + value[1:]
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", value):
        raise ValueError(
            "Số điện thoại không hợp lệ; dùng dạng 0901234567 hoặc +84901234567"
        )
    return value


class Credentials(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")
    username: str | None = Field(
        default=None, min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$"
    )
    identifier: str | None = Field(default=None, min_length=3, max_length=255)
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("identifier", mode="before")
    @classmethod
    def normalize_identifier(cls, value):
        if not isinstance(value, str):
            return value
        value = value.strip().lower()
        if value.startswith("+") or re.fullmatch(r"0[0-9\s().-]{9,}", value):
            return normalize_phone(value)
        return value

    @model_validator(mode="after")
    def require_identifier(self):
        if bool(self.username) == bool(self.identifier):
            raise ValueError("Nhập email/số điện thoại hoặc tên đăng nhập")
        return self


class RegisterInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")
    username: str | None = Field(
        default=None, min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$"
    )
    password: SecretStr = Field(min_length=12, max_length=128)
    household_name: str | None = Field(
        default=None, alias="householdName", min_length=1, max_length=100
    )
    display_name: str | None = Field(
        default=None, alias="displayName", min_length=1, max_length=100
    )
    email: str | None = Field(default=None, max_length=255)
    phone_number: str | None = Field(default=None, alias="phoneNumber", max_length=30)
    terms_accepted: Literal[True] = Field(alias="termsAccepted")
    policy_version: str = Field(default="0.1", alias="policyVersion", max_length=30)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value):
        return normalize_phone(value) if value is not None else None

    @model_validator(mode="after")
    def require_contact(self):
        if not (self.username or self.email or self.phone_number):
            raise ValueError("Nhập email hoặc số điện thoại để đăng ký")
        return self

    @field_validator("household_name", "display_name", mode="before")
    @classmethod
    def trim_names(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Email không hợp lệ")
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Email không hợp lệ")
        return value


class AccountOutput(BaseModel):
    accountId: int
    username: str
    displayName: str | None
    email: str | None
    phoneNumber: str | None = None
    role: Literal["owner", "member"]


class AuthData(BaseModel):
    account: AccountOutput
    token: str
    tokenType: Literal["bearer"] = "bearer"
    expiresAt: datetime
    householdId: int
    name: str


class AuthResponse(BaseModel):
    data: AuthData
