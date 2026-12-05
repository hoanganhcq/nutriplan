from app.core.exceptions import AppException
from app.repositories import household_repository, member_repository
from app.schemas.profiles import MemberUpdate, ProfileCreateRequest, ProfileResponse
from app.services import consent_service
from app.services.member_mapper import member_response


def _profile_response(db, household_id: int, household_name: str) -> ProfileResponse:
    rows = member_repository.list_by_household(db, household_id)
    return ProfileResponse(
        profile_id=household_id,
        household_name=household_name,
        members=[member_response(row) for row in rows],
    )


def _owned_member(db, member_id: int, session_id: int):
    row = member_repository.find_owned(db, member_id, session_id)
    if not row:
        raise AppException("NOT_FOUND", "Không tìm thấy hồ sơ", 404)
    return row


def create_profile(db, session_id: int, payload: ProfileCreateRequest):
    # A new household has no store_health_profile consent. This legacy payload
    # cannot identify an existing household or grant consent; never inherit it
    # from another household, implicitly grant it, or INSERT before denying.
    raise AppException(
        "CONSENT_REQUIRED",
        "Consent required: store_health_profile. Create a household, grant consent, "
        "then add members through the existing member endpoints.",
        403,
    )


def list_profiles(db, session_id: int):
    households = household_repository.list_by_session(db, session_id)
    return [
        _profile_response(db, row["household_id"], row["name"]) for row in households
    ]


def get_profile(db, session_id: int, profile_id: int):
    return member_response(_owned_member(db, profile_id, session_id))


def update_profile(db, session_id: int, profile_id: int, payload: MemberUpdate):
    row = _owned_member(db, profile_id, session_id)
    consent_service.require(db, session_id, row["household_id"], "store_health_profile")
    member_repository.update(db, profile_id, payload)
    member_repository.bump_version_if_available(db, profile_id)
    return member_response(_owned_member(db, profile_id, session_id))


def delete_profile(db, session_id: int, profile_id: int) -> None:
    _owned_member(db, profile_id, session_id)
    member_repository.delete(db, profile_id)
