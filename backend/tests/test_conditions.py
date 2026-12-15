import pytest
from pydantic import ValidationError

from app.db import demo_data
from app.schemas.e2e import MemberInput
from app.schemas.profiles import MemberCreate, MemberResponse, MemberUpdate
from app.services.menu_plan_service import _condition_codes


@pytest.mark.parametrize("schema", [MemberCreate, MemberUpdate, MemberInput])
@pytest.mark.parametrize(
    "condition",
    ["diabetes", "kidney_disease", "cardiovascular_disease", "hypertension"],
)
def test_profile_inputs_accept_supported_conditions(schema, condition):
    payload = schema(
        householdId=1, name="Test member", age=30, conditions=[condition]
    )
    assert payload.conditions == [condition]


@pytest.mark.parametrize("schema", [MemberCreate, MemberUpdate, MemberInput])
@pytest.mark.parametrize(
    "condition", ["dyslipidemia", "obesity", "gout", "celiac"]
)
def test_profile_inputs_reject_conditions_outside_current_scope(schema, condition):
    with pytest.raises(ValidationError):
        schema(householdId=1, name="Test member", age=30, conditions=[condition])


@pytest.mark.parametrize("schema", [MemberCreate, MemberUpdate, MemberInput])
def test_no_condition_and_multiple_supported_conditions(schema):
    fields = {"householdId": 1, "name": "Test member", "age": 30}
    assert schema(**fields).conditions == []
    assert schema(**fields, conditions=["none"]).conditions == ["none"]
    conditions = ["diabetes", "kidney_disease", "cardiovascular_disease"]
    assert schema(**fields, conditions=conditions).conditions == conditions
    with pytest.raises(ValidationError):
        schema(**fields, conditions=["none", "diabetes"])


def test_existing_profiles_keep_readable_historical_conditions():
    member = MemberResponse(
        member_id=1, name="Existing member", age=30, conditions=["dyslipidemia"]
    )
    assert member.conditions == ["dyslipidemia"]


def test_cardiovascular_rules_have_their_own_condition_code():
    conditions, codes = _condition_codes(
        {"health_conditions": '["cardiovascular_disease"]'}
    )
    assert conditions == ["cardiovascular_disease"]
    assert codes == {"cardiovascular_disease", "cvd"}
    assert "htn" not in codes


def test_new_demo_profiles_and_rules_use_current_condition_groups():
    for values in demo_data.MEMBERS:
        MemberCreate(**values)
    assert {rule["condition"] for rule in demo_data.RULES} == {"T2D", "CKD", "CVD"}
