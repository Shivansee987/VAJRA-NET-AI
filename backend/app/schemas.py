import ipaddress
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


def validate_public_https_url(value: HttpUrl) -> HttpUrl:
    if value.scheme != "https":
        raise ValueError("Source URLs must use HTTPS.")
    parsed = urlparse(str(value))
    host = (parsed.hostname or "").rstrip(".").casefold()
    if (
        not host
        or parsed.username
        or parsed.password
        or host == "localhost"
        or host.endswith((".localhost", ".local", ".internal"))
    ):
        raise ValueError("Source URL must use a public host.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and (
        address.is_private or address.is_loopback or address.is_link_local
        or address.is_multicast or address.is_reserved
    ):
        raise ValueError("Source URL must not use a private or reserved IP address.")
    return value


class ReferenceSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    authority: str = Field(min_length=2, max_length=255)
    organization: str | None = Field(default=None, min_length=2, max_length=255)
    recruitment_title: str = Field(min_length=2, max_length=500)
    notification_number: str = Field(min_length=1, max_length=128)
    source_url: HttpUrl
    publication_date: str | None = Field(default=None, max_length=32)
    application_start_date: str | None = Field(default=None, max_length=128)
    application_deadline: str | None = Field(default=None, max_length=128)
    eligibility_requirements: str | None = Field(default=None, max_length=6000)
    age_requirements: str | None = Field(default=None, max_length=2000)
    educational_qualifications: str | None = Field(default=None, max_length=4000)
    application_links: list[HttpUrl] = Field(default_factory=list, max_length=20)

    @field_validator("source_url")
    @classmethod
    def check_source_url(cls, value: HttpUrl) -> HttpUrl:
        return validate_public_https_url(value)

    @field_validator("application_links")
    @classmethod
    def check_application_links(cls, values: list[HttpUrl]) -> list[HttpUrl]:
        for value in values:
            validate_public_https_url(value)
        return values


class ReferenceApproval(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_reviewed: bool
    public_access_confirmed: bool
    review_notes: str = Field(min_length=10, max_length=2000)


class ReferenceSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)


class ClaimVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    claim: str = Field(min_length=3, max_length=2000)
    reference_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)
