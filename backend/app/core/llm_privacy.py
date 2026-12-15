"""Redact credentials and strip personal identifiers from LLM contexts."""

import re

_SECRETS = re.compile(
    r"(?i)\bBearer\s+[A-Za-z0-9_./+\-=]+"
    r"|\b(?:gsk_|AIza|sk-)[A-Za-z0-9_-]+"
    r"|\b(?:api[ _-]?key|password|token)\s*[:=]\s*['\"]?[^\s,;'\"]+"
)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<![\w.,])(?:\+84|0)(?:[ .-]?\d){9,10}(?![\d.,])")
_ADDRESS = re.compile(
    r"(?i)\b(?:địa chỉ\s*[:=]|số nhà\s+|\d+[a-z]?\s+đường\s+)\s*[^\n;]+"
)
_PERSON_FIELDS = {
    "name",
    "fullname",
    "displayname",
    "firstname",
    "lastname",
    "familyname",
    "membername",
    "patientname",
    "username",
    "email",
    "emailaddress",
    "phone",
    "phonenumber",
    "mobile",
    "mobilephone",
    "address",
    "streetaddress",
    "postalcode",
    "userid",
    "memberid",
    "householdid",
    "accountid",
    "sessionid",
    "patientid",
    "birthdate",
    "dateofbirth",
    "dob",
    "nationalid",
    "password",
    "token",
    "apikey",
}


def redact_secrets(text: str, secrets=()) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[redacted]")
    return _SECRETS.sub("[redacted]", text)


def _field_name(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _identifiers(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if _field_name(key) in _PERSON_FIELDS:
                if isinstance(item, str) and len(item.strip()) >= 4:
                    yield item.strip()
            else:
                yield from _identifiers(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _identifiers(item)


def private_context(context):
    identifiers = sorted(set(_identifiers(context)), key=len, reverse=True)

    def clean(value):
        if isinstance(value, dict):
            return {
                key: clean(item)
                for key, item in value.items()
                if _field_name(key) not in _PERSON_FIELDS
            }
        if isinstance(value, (list, tuple)):
            return [clean(item) for item in value]
        if isinstance(value, str):
            text = redact_secrets(value)
            for identifier in identifiers:
                text = re.sub(re.escape(identifier), "[redacted]", text, flags=re.I)
            text = _EMAIL.sub("[redacted]", text)
            text = _PHONE.sub("[redacted]", text)
            return _ADDRESS.sub("[redacted]", text)
        return value

    return clean(context)
