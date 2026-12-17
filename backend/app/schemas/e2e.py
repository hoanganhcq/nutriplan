from datetime import date as Date
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.profiles import ALLOWED_ALLERGIES, ALLOWED_CONDITIONS


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=lambda s: (
            s.split("_")[0] + "".join(p.title() for p in s.split("_")[1:])
        ),
        populate_by_name=True,
    )


ConsentType = Literal[
    "store_health_profile",
    "send_image_to_ai_provider",
    "llm_explanation",
    "usage_analytics",
]


class ConsentUpdate(CamelModel):
    household_id: int = Field(gt=0)
    policy_version: str = Field(min_length=1, max_length=30)
    consents: dict[ConsentType, bool] = Field(min_length=1)


class MemberInput(CamelModel):
    household_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    age: int = Field(ge=1, le=120)
    sex: Literal["male", "female", "other", "undisclosed"] | None = None
    weight_kg: float | None = Field(default=None, gt=0, le=500)
    height_cm: float | None = Field(default=None, gt=30, le=250)
    conditions: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    energy_goal_kcal: int | None = Field(default=None, ge=1, le=10000)
    preferences: list[str] = Field(default_factory=list)
    texture: Literal["normal", "soft", "minced", "liquid", "other"] | None = None
    is_simulated: bool = False

    @field_validator("conditions")
    @classmethod
    def validate_conditions(cls, values: list[str]) -> list[str]:
        if set(values) - ALLOWED_CONDITIONS or ("none" in values and len(values) > 1):
            raise ValueError("Unsupported conditions")
        return values

    @field_validator("allergies")
    @classmethod
    def validate_allergies(cls, values: list[str]) -> list[str]:
        if set(values) - ALLOWED_ALLERGIES or ("none" in values and len(values) > 1):
            raise ValueError("Unsupported allergies")
        return values


class RecognitionRegion(CamelModel):
    image_index: int = Field(ge=0, lt=5, strict=True)
    bbox: tuple[float, float, float, float]

    @field_validator("bbox", mode="before")
    @classmethod
    def validate_bbox(cls, value):
        if (
            not isinstance(value, (list, tuple))
            or len(value) != 4
            or any(type(coord) not in (int, float) for coord in value)
        ):
            raise ValueError("Use four numeric coordinates")
        x1, y1, x2, y2 = value
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError("Use an ordered box within the image")
        return value


class MealItemUpdate(CamelModel):
    dish_id: int | None = Field(default=None, gt=0)
    grams: float | None = Field(default=None, ge=0.01, le=10000, allow_inf_nan=False)
    reference_servings: float | None = Field(
        default=None, ge=0.01, le=20, allow_inf_nan=False
    )
    seasoning: str | None = Field(default=None, max_length=500)
    confirm_weight: bool = False
    recognition_id: int | None = Field(default=None, gt=0)
    suggestion_id: int | None = Field(default=None, gt=0)


class MealItemAdd(MealItemUpdate):
    region: RecognitionRegion | None = None
    expected_revision: int | None = Field(default=None, gt=0)


class ManualMealItem(CamelModel):
    dish_id: int = Field(gt=0)
    grams: float | None = Field(default=None, ge=0.01, le=10000, allow_inf_nan=False)
    reference_servings: float | None = Field(
        default=None, ge=0.01, le=20, allow_inf_nan=False
    )


class ManualMealInput(CamelModel):
    household_id: int = Field(gt=0)
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"] = "lunch"
    eaten_at: datetime | None = None
    member_ids: list[int] = Field(default_factory=list, max_length=50)
    items: list[ManualMealItem] = Field(min_length=1, max_length=50)

    @field_validator("member_ids")
    @classmethod
    def validate_member_ids(cls, values):
        if any(value <= 0 for value in values):
            raise ValueError("memberIds must contain positive IDs")
        return list(dict.fromkeys(values))


class AssessmentInput(CamelModel):
    member_ids: list[int] | None = None


class UndoInput(CamelModel):
    steps: int = Field(default=1, ge=1, le=5)


class ConfirmInput(CamelModel):
    eaten_by: list[int] | None = Field(default=None, min_length=1)
    note: str | None = Field(default=None, max_length=2000)


class ExplainInput(CamelModel):
    style: Literal["simple"] = "simple"
    max_words: int = Field(default=80, ge=1, le=200)


class MealExplainInput(ExplainInput):
    member_id: int = Field(gt=0)
    meal_revision: int = Field(gt=0)


class DismissRecognitionInput(CamelModel):
    suggestion_ids: list[int] = Field(min_length=1, max_length=100)


MealType = Literal["breakfast", "lunch", "dinner", "snack"]
Taste = Literal["sour", "spicy", "sweet", "salty", "bitter"]


class MealDinerInput(CamelModel):
    member_id: int = Field(gt=0)
    tastes: list[Taste] | None = Field(default=None, max_length=5)
    energy_goal_kcal: float | None = Field(
        default=None, ge=500, le=6000, allow_inf_nan=False
    )


class HouseholdMealInput(CamelModel):
    household_id: int = Field(gt=0)
    meal_type: MealType
    members: list[MealDinerInput] = Field(min_length=1, max_length=50)
    exclude_dish_ids: list[int] = Field(default_factory=list, max_length=100)

    @field_validator("members")
    @classmethod
    def unique_members(cls, members):
        if len({member.member_id for member in members}) != len(members):
            raise ValueError("Each member can only be selected once")
        return members


class MenuPreviewInput(CamelModel):
    start_date: Date
    energy_goal_kcal: float = Field(ge=0.01, le=10000, allow_inf_nan=False)


class MenuGenerateInput(CamelModel):
    member_id: int = Field(gt=0)
    days: Literal[1] = 1
    start_date: Date
    energy_goal_kcal: float | None = Field(
        default=None, ge=0.01, le=10000, allow_inf_nan=False
    )
    planning_mode: Literal["draft", "verified"] = "draft"
    meals_per_day: (
        list[Literal["breakfast", "lunch", "dinner", "snack", "snack2", "snack3"]] | int
    ) = Field(default_factory=lambda: ["breakfast", "lunch", "dinner"])
    prefer_dish_ids: list[int] = Field(default_factory=list)
    exclude_dish_ids: list[int] = Field(default_factory=list)
    max_cooking_effort: Literal["easy", "medium", "hard"] | None = None
    seed: int | None = None

    @field_validator("meals_per_day")
    @classmethod
    def validate_meals_per_day(cls, value):
        if isinstance(value, int):
            if not 1 <= value <= 6:
                raise ValueError("mealsPerDay count must be between 1 and 6")
        elif not value or len(value) > 6 or len(set(value)) != len(value):
            raise ValueError("mealsPerDay must contain 1 to 6 unique meal types")
        return value

    @property
    def meal_types(self):
        if isinstance(self.meals_per_day, int):
            return ["breakfast", "lunch", "dinner", "snack", "snack2", "snack3"][
                : self.meals_per_day
            ]
        return self.meals_per_day


class MenuDraftItem(CamelModel):
    dish_id: int = Field(gt=0)
    grams: float = Field(gt=0, le=10000, allow_inf_nan=False)
    meal_type: Literal["breakfast", "lunch", "dinner", "snack", "snack2", "snack3"]
    day_index: int = Field(ge=1, le=1)


class MenuConfirmInput(CamelModel):
    member_id: int = Field(gt=0)
    start_date: Date
    energy_goal_kcal: float = Field(gt=0, le=10000, allow_inf_nan=False)
    planning_mode: Literal["draft", "verified"] = "draft"
    allow_fallback: bool = False
    items: list[MenuDraftItem] = Field(min_length=1)


class MenuDraftAlternativesInput(MenuConfirmInput):
    item_id: int = Field(gt=0)


class MenuItemUpdate(CamelModel):
    dish_id: int = Field(gt=0)
    grams: float = Field(ge=0.01, le=10000, allow_inf_nan=False)


class MenuItemLock(CamelModel):
    locked: bool


class MenuRegenerateInput(CamelModel):
    scope: Literal["all_unlocked", "day", "meal", "item"] = "all_unlocked"
    date: Date | None = None
    meal_type: (
        Literal["breakfast", "lunch", "dinner", "snack", "snack2", "snack3"] | None
    ) = None
    item_id: int | None = Field(default=None, gt=0)
    seed: int | None = None

    @model_validator(mode="after")
    def validate_scope_fields(self):
        if self.scope == "day" and self.date is None:
            raise ValueError("date is required for day scope")
        if self.scope == "meal" and (self.date is None or self.meal_type is None):
            raise ValueError("date and mealType are required for meal scope")
        if self.scope == "item" and self.item_id is None:
            raise ValueError("itemId is required for item scope")
        return self


class PageMeta(CamelModel):
    next_cursor: int | None = None


class ConsentOutput(CamelModel):
    household_id: int
    policy_version: str
    consents: dict[ConsentType, bool]


class MemberOutput(CamelModel):
    member_id: int
    household_id: int
    name: str
    age: int
    sex: str | None
    weight_kg: float | None
    height_cm: float | None
    bmi: float | None
    conditions: list[str]
    allergies: list[str]
    preferences: list[str]
    energy_goal_kcal: int | None
    texture: str | None
    is_simulated: bool
    profile_version: int


class NutritionOutput(CamelModel):
    kcal: float | None
    protein_g: float | None
    carb_g: float | None
    fat_g: float | None


class NutrientAmount(BaseModel):
    label: str
    unit: str
    value: float


class MealNutritionOutput(NutritionOutput):
    sat_fat_g: float | None = None
    sugar_g: float | None = None
    added_sugar_g: float | None = None
    fiber_g: float | None = None
    sodium_mg: float | None = None
    potassium_mg: float | None = None
    phosphorus_mg: float | None = None
    extra_nutrients: dict[str, NutrientAmount] = Field(default_factory=dict)


class MealAllergenOutput(CamelModel):
    code: str
    status: Literal["contains", "possible"]


class SourceOutput(CamelModel):
    name: str | None
    url: str | None
    record_id: str | None = None


class DishOutput(CamelModel):
    dish_id: int
    name: str
    category: str | None
    entity_type: str = "DISH"
    default_portion_g: float | None
    reference_portion: bool = False
    serving_label: str | None = None
    per100g: MealNutritionOutput | None = None
    per_serving: MealNutritionOutput | None = None
    tastes: list[Taste] = Field(default_factory=list)
    meal_types: list[MealType] = Field(default_factory=list)
    allergens: list[MealAllergenOutput] = Field(default_factory=list)
    source: SourceOutput


class MealItemOutput(CamelModel):
    item_id: int
    dish_id: int
    name: str
    grams: float | None
    reference_servings: float | None = None
    seasoning: str | None
    confidence: float | None
    portion_confidence: float | None = None
    portion_method: str | None = None
    entity_type: str = "DISH"
    bbox: dict | None = None
    regions: list[RecognitionRegion] = Field(default_factory=list)
    is_estimate: bool
    nutrition: MealNutritionOutput
    allergens: list[MealAllergenOutput] = Field(default_factory=list)
    allergen_evidence: dict[str, str] = Field(default_factory=dict)


class RecognitionDish(CamelModel):
    dish_id: int
    name: str
    reference_portion: bool = False


class RecognitionSuggestion(CamelModel):
    recognition_id: int | None = None
    suggestion_id: int | None = None
    name: str
    confidence: float
    grams: float | None
    dishes: list[RecognitionDish]
    detection_count: int = 1
    estimated_count: int = 1
    regions: list[RecognitionRegion] = Field(default_factory=list)


class MealOutput(CamelModel):
    meal_id: int
    household_id: int
    meal_type: str | None
    eaten_at: datetime
    status: str
    revision: int
    items: list[MealItemOutput]
    confidence: float | None
    totals: MealNutritionOutput
    known_totals: MealNutritionOutput
    missing_nutrients: list[str]
    member_ids: list[int]
    is_estimate: bool
    warnings: list[str]
    recognition: list[RecognitionSuggestion] | None = None
    image_digests: list[str] = Field(default_factory=list)


class NutritionEstimate(CamelModel):
    dish_name: str
    value: float
    method: Literal[
        "similar_food_mean",
        "dish_energy_ratio_mean",
        "plain_food_assumption",
        "same_cut_fat_ratio",
        "related_dish_portion",
        "reference_recipe",
    ]
    sample_count: int
    source_url: str


class NutritionMetric(CamelModel):
    key: str
    label: str
    unit: Literal["kcal", "g", "mg"]
    value: float | None
    known_items: int
    total_items: int
    estimated_items: int
    available_subtotal: float | None
    missing_dish_names: list[str]
    estimates: list[NutritionEstimate]


class MealNutrition(CamelModel):
    revision: int
    metrics: list[NutritionMetric]


class MealNutritionResponse(BaseModel):
    data: MealNutrition


class AssessmentOutput(CamelModel):
    assessment_id: int
    member_id: int
    meal_revision: int
    profile_version: int
    level: str
    reasons: list[str]
    ruleset_version: str | None
    hard_constraints_passed: bool
    key_metrics: MealNutritionOutput
    alternatives: list[str]
    stale: bool


class JournalLevelOutput(CamelModel):
    member_id: int
    level: str


class JournalEntryOutput(CamelModel):
    meal_id: int
    household_id: int
    status: str = "confirmed"
    eaten_at: datetime
    meal_type: str | None
    thumbnail_url: str | None
    item_names: list[str]
    totals: NutritionOutput
    levels: list[JournalLevelOutput]


class ExplainSource(CamelModel):
    title: str
    url: str
    locator: str | None = None


class AdviceOutput(CamelModel):
    advice_id: str
    text: str
    severity: Literal["avoid", "caution", "info"]
    source: ExplainSource
    nutrient: str | None = None
    dish_id: int | None = None


class GuardrailReport(CamelModel):
    passed: bool
    status: Literal["passed", "remediated", "not_run"]
    mode: Literal["free_text_rag", "closed_set_id", "template"]
    checked_rules: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)
    cited_ids: list[str] = Field(default_factory=list)


class GuidanceOutput(CamelModel):
    generated_by: Literal["template", "llm"]
    explanation: str
    sources: list[ExplainSource] = Field(default_factory=list)
    advice: list[AdviceOutput] = Field(default_factory=list)
    disclaimer: str
    retrieved_chunks: list[str] = Field(default_factory=list)
    guardrails: GuardrailReport | None = None
    clinical_overview: dict | None = None


class ExplainOutput(GuidanceOutput):
    assessment_id: int


class MealExplainOutput(GuidanceOutput):
    meal_id: int
    member_id: int
    meal_revision: int


class HouseholdMealItem(CamelModel):
    dish_id: int
    name: str
    grams: float
    nutrition: MealNutritionOutput
    source: SourceOutput
    shared: bool
    matched_tastes: list[Taste] = Field(default_factory=list)


class HouseholdMealDiner(CamelModel):
    member_id: int
    items: list[HouseholdMealItem]
    totals: MealNutritionOutput | None
    advice: list[AdviceOutput]
    unavailable_reason: str | None = None
    target_kcal: float | None = None
    reasons: list[str] = Field(default_factory=list)


class HouseholdMealOutput(CamelModel):
    date: Date
    meal_type: MealType
    status: Literal["shared", "individual", "partial", "unavailable"]
    generated_by: Literal["template", "llm", "catalog"]
    members: list[HouseholdMealDiner]
    totals: MealNutritionOutput | None


class MealUndoOutput(CamelModel):
    revision: int
    can_undo: bool
    meal: "MealOutput"


class AssessmentRunOutput(CamelModel):
    meal_id: int
    assessments: list[AssessmentOutput]
    warnings: list[str]


class ConfirmedMealOutput(CamelModel):
    meal_id: int
    status: str
    confirmed_at: datetime
    journal_entries: list[JournalLevelOutput]


class ValidationOutput(CamelModel):
    level: str
    reasons: list[str]
    ruleset_version: str | None
    hard_constraints_passed: bool


class MenuItemOutput(CamelModel):
    meal_type: str
    dish_id: int
    name: str
    grams: float
    nutrition: NutritionOutput


class MenuOutput(CamelModel):
    plan_id: int
    member_id: int
    start_date: Date
    days: int
    status: str
    revision: int
    meals: list[MenuItemOutput]
    day_totals: NutritionOutput
    validation: ValidationOutput
    soft_score: float | None


class ConsentResponse(BaseModel):
    data: ConsentOutput


class MemberResponseE2E(BaseModel):
    data: MemberOutput


class MemberListResponse(BaseModel):
    data: list[MemberOutput]


class DishListResponse(BaseModel):
    data: list[DishOutput]
    meta: PageMeta


class MealResponse(BaseModel):
    data: MealOutput


class MealListResponse(BaseModel):
    data: list[JournalEntryOutput]
    meta: PageMeta


class MealUndoResponse(BaseModel):
    data: MealUndoOutput


class AssessmentResponse(BaseModel):
    data: AssessmentRunOutput


class ExplainResponse(BaseModel):
    data: ExplainOutput


class MealExplainResponse(BaseModel):
    data: MealExplainOutput


class HouseholdMealResponse(BaseModel):
    data: HouseholdMealOutput


class ConfirmResponse(BaseModel):
    data: ConfirmedMealOutput


class MenuResponse(BaseModel):
    data: MenuOutput
