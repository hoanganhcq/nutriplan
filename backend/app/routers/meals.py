import json
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import AppException
from app.dependencies import database_transaction, get_current_session
from app.repositories import meal_repository
from app.schemas.e2e import (
    AssessmentInput,
    AssessmentResponse,
    ConfirmInput,
    ConfirmResponse,
    DismissRecognitionInput,
    ManualMealInput,
    MealExplainInput,
    MealExplainResponse,
    MealItemAdd,
    MealItemUpdate,
    MealListResponse,
    MealNutritionResponse,
    MealResponse,
    MealUndoResponse,
    RecognitionRegion,
    UndoInput,
)
from app.schemas.error import ErrorResponse
from app.services import (
    assessment_service,
    continuous_learning,
    meal_service,
    medical_advice,
    vietfood,
)

router = APIRouter(
    prefix="/meals",
    tags=["Meals"],
    responses={
        code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 413, 415, 503)
    },
)


class ClarificationAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=1000)


class MealAdviceInput(BaseModel):
    member_id: int = Field(alias="memberId", gt=0)
    revision: int | None = Field(default=None, ge=0)
    explain_with_llm: bool = Field(default=True, alias="explainWithLlm")


class VisionFeedbackInput(BaseModel):
    verdict: Literal[
        "correct",
        "wrong_dish",
        "wrong_portion",
        "missed_dish",
        "false_positive",
    ]
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)


class PortionEstimate(BaseModel):
    grams: float | None


class PortionEstimateResponse(BaseModel):
    data: PortionEstimate


@router.post("", status_code=201, response_model=MealResponse)
def create_manual_meal(
    payload: ManualMealInput,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {"data": meal_service.create_manual(db, session["session_id"], payload)}


@router.post("/analyze", status_code=201, response_model=MealResponse)
async def analyze_meal(
    images: list[UploadFile] = File(...),
    household_id: int = Form(..., alias="householdId"),
    meal_type: str | None = Form(None, alias="mealType"),
    eaten_at: datetime | None = Form(None, alias="eatenAt"),
    member_ids: str = Form("[]", alias="memberIds"),
    reference_object: str | None = Form(None, alias="referenceObject"),
    portion_method: str | None = Form("reference_object", alias="portionMethod"),
    use_external_vision: bool = Form(False, alias="useExternalVision"),
    session=Depends(get_current_session),
    db=database_transaction,
):
    try:
        parsed_ids = json.loads(member_ids)
        if not isinstance(parsed_ids, list) or any(
            not isinstance(value, int) or value <= 0 for value in parsed_ids
        ):
            raise ValueError
    except ValueError as exc:
        raise AppException(
            "VALIDATION_ERROR", "memberIds must be a JSON array of IDs", 422
        ) from exc
    validated = await meal_service.validate_images(images)
    return {
        "data": await run_in_threadpool(
            meal_service.analyze,
            db,
            session["session_id"],
            household_id,
            validated,
            meal_type,
            eaten_at,
            parsed_ids,
            use_external_vision,
            reference_object,
            portion_method,
        )
    }


@router.get("", response_model=MealListResponse)
def list_meals(
    member_id: int | None = Query(None, alias="memberId"),
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
    status: Literal["confirmed", "draft", "all"] = "confirmed",
    limit: int = Query(20, ge=1, le=100),
    cursor: int = Query(0, ge=0),
    session=Depends(get_current_session),
    db=database_transaction,
):
    return meal_service.journal(
        db,
        session["session_id"],
        member_id,
        from_date,
        to_date,
        limit,
        cursor,
        status,
    )


@router.get("/{meal_id}", response_model=MealResponse)
def get_meal(
    meal_id: int, session=Depends(get_current_session), db=database_transaction
):
    return {"data": meal_service.detail(db, session["session_id"], meal_id)}


@router.get("/{meal_id}/nutrition", response_model=MealNutritionResponse)
def get_nutrition(
    meal_id: int,
    revision: int | None = Query(None, ge=0),
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": meal_service.full_nutrition(
            db, session["session_id"], meal_id, revision
        )
    }


@router.post("/{meal_id}/portion-estimate", response_model=PortionEstimateResponse)
async def estimate_portion(
    meal_id: int,
    image: UploadFile = File(...),
    bbox: str = Form(..., max_length=200),
    image_index: int = Form(0, alias="imageIndex", ge=0, lt=5),
    session=Depends(get_current_session),
    db=database_transaction,
):
    row = meal_service.owned(db, session["session_id"], meal_id)
    if row["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be edited", 409)
    try:
        region = RecognitionRegion(image_index=image_index, bbox=json.loads(bbox))
    except ValueError as exc:
        raise AppException("INVALID_BBOX", "Choose a valid image region", 422) from exc

    ((_, content),) = await meal_service.validate_images([image])
    meal_service.require_original_image(row, region.image_index, content)
    grams = await run_in_threadpool(vietfood.estimate_region, content, region.bbox)
    return {"data": {"grams": grams}}


@router.patch("/{meal_id}/items/{item_id}", response_model=MealResponse)
def patch_item(
    meal_id: int,
    item_id: int,
    payload: MealItemUpdate,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": meal_service.change_item(
            db, session["session_id"], meal_id, item_id, payload
        )
    }


@router.post("/{meal_id}/items", status_code=201, response_model=MealResponse)
def post_item(
    meal_id: int,
    payload: MealItemAdd,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {"data": meal_service.add_item(db, session["session_id"], meal_id, payload)}


@router.post("/{meal_id}/items/region", status_code=201, response_model=MealResponse)
async def post_region_item(
    meal_id: int,
    item: str = Form(..., max_length=4096),
    image: UploadFile = File(...),
    session=Depends(get_current_session),
    db=database_transaction,
):
    try:
        payload = MealItemAdd.model_validate_json(item)
    except ValueError as exc:
        raise AppException("VALIDATION_ERROR", "Invalid region item data", 422) from exc
    if payload.region is None:
        raise AppException("INVALID_BBOX", "Choose a valid image region", 422)
    ((_, content),) = await meal_service.validate_images([image])
    return {
        "data": await run_in_threadpool(
            meal_service.add_item,
            db,
            session["session_id"],
            meal_id,
            payload,
            region_image=content,
        )
    }


@router.post("/{meal_id}/recognition/dismiss", response_model=MealResponse)
def dismiss_recognition(
    meal_id: int,
    payload: DismissRecognitionInput,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": meal_service.dismiss_recognition(
            db, session["session_id"], meal_id, payload.suggestion_ids
        )
    }


@router.post("/{meal_id}/explain", response_model=MealExplainResponse)
def explain_meal(
    meal_id: int,
    payload: MealExplainInput,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": assessment_service.explain_meal(
            db, session["session_id"], meal_id, payload
        )
    }


@router.delete("/{meal_id}/items/{item_id}", response_model=MealResponse)
def delete_item(
    meal_id: int,
    item_id: int,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": meal_service.remove_item(db, session["session_id"], meal_id, item_id)
    }


@router.post("/{meal_id}/assessments", response_model=AssessmentResponse)
def assess(
    meal_id: int,
    payload: AssessmentInput,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": assessment_service.assess(
            db, session["session_id"], meal_id, payload.member_ids
        )
    }


@router.get("/{meal_id}/assessments", response_model=AssessmentResponse)
def get_assessments(
    meal_id: int,
    member_id: int | None = Query(None, alias="memberId"),
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": assessment_service.get_assessments(
            db, session["session_id"], meal_id, member_id
        )
    }


@router.post("/{meal_id}/medical-advice")
def get_medical_advice(
    meal_id: int,
    payload: MealAdviceInput,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": medical_advice.for_meal(
            db,
            session["session_id"],
            meal_id,
            payload.member_id,
            payload.revision,
            explain_with_llm=payload.explain_with_llm,
        )
    }


@router.post("/{meal_id}/undo", response_model=MealUndoResponse)
def undo_meal(
    meal_id: int,
    payload: UndoInput = UndoInput(),
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": meal_service.undo(db, session["session_id"], meal_id, payload.steps)
    }


@router.post("/{meal_id}/confirm", response_model=ConfirmResponse)
def confirm(
    meal_id: int,
    payload: ConfirmInput | None = None,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": assessment_service.confirm(
            db,
            session["session_id"],
            meal_id,
            payload.eaten_by if payload else None,
            payload.note if payload else None,
        )
    }


@router.post(
    "/{meal_id}/clarifications/{question_id}/answer",
    response_model=MealResponse,
)
def answer_clarification(
    meal_id: int,
    question_id: int,
    payload: ClarificationAnswer,
    session=Depends(get_current_session),
    db=database_transaction,
):
    row = meal_service.owned(db, session["session_id"], meal_id, lock=True)
    if row["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be edited", 409)
    meal_repository.increment_revision(db, meal_id)
    return {"data": meal_service.detail(db, session["session_id"], meal_id)}


@router.get("/{meal_id}/vision-feedback")
def get_vision_feedback(
    meal_id: int,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": continuous_learning.list_meal_feedback(
            db, session["session_id"], meal_id
        )
    }


@router.post("/{meal_id}/vision-feedback", status_code=201)
def create_vision_feedback(
    meal_id: int,
    payload: VisionFeedbackInput,
    session=Depends(get_current_session),
    db=database_transaction,
):
    return {
        "data": continuous_learning.submit_feedback(
            db,
            session["session_id"],
            meal_id,
            verdict=payload.verdict,
            rating=payload.rating,
            comment=payload.comment,
        )
    }


@router.post("/{meal_id}/vision-feedback/image", status_code=201)
async def create_vision_feedback_with_image(
    meal_id: int,
    image: UploadFile = File(...),
    verdict: Literal[
        "correct",
        "wrong_dish",
        "wrong_portion",
        "missed_dish",
        "false_positive",
    ] = Form(...),
    rating: int = Form(..., ge=1, le=5),
    comment: str | None = Form(None, max_length=500),
    image_index: int = Form(0, alias="imageIndex", ge=0, lt=5),
    session=Depends(get_current_session),
    db=database_transaction,
):
    ((_, content),) = await meal_service.validate_images([image])
    return {
        "data": continuous_learning.submit_feedback(
            db,
            session["session_id"],
            meal_id,
            verdict=verdict,
            rating=rating,
            comment=comment,
            image_bytes=content,
            image_index=image_index,
        )
    }


@router.delete("/{meal_id}", status_code=204)
def delete_meal(
    meal_id: int, session=Depends(get_current_session), db=database_transaction
):
    meal_service.delete(db, session["session_id"], meal_id)
