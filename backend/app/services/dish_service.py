from app.repositories import dish_repository
from app.services import nutrition_service, vietfood


def serialize(row, *, expanded=True):
    food_id = row.get("vietfood_food_id")
    food, definitions = vietfood.catalog_record(food_id)
    attributes = vietfood.food_attributes(food_id)
    nutrition = (
        nutrition_service.display_portion(
            nutrition_service.catalog_portion(
                food["nutrition"], definitions if expanded else {}, 100
            )
        )
        if food
        else nutrition_service.portion(row, 100, keys=nutrition_service.LEGACY_KEYS)
    )
    return {
        "dishId": row["food_id"],
        "name": row["name"],
        "category": row.get("category"),
        "entityType": attributes.get("entity_type") or row.get("entity_type") or "DISH",
        "defaultPortionG": float(row["default_portion_g"])
        if row.get("default_portion_g") is not None
        else None,
        "referencePortion": row.get("entity_type") == "RECIPE",
        "per100g": nutrition,
        "tastes": attributes.get("tastes", []),
        "mealTypes": attributes.get("meal_types", []),
        "allergens": [
            {"code": code, "status": status}
            for code, status in vietfood.allergen_statuses(food_id).items()
            if status in {"contains", "possible"}
        ],
        "source": {
            "name": row.get("source_name"),
            "url": row.get("source_url"),
            "recordId": food["nutrition"]["record_id"] if food else None,
        },
    }


def search(db, q, category, limit, cursor):
    rows = dish_repository.search(db, q, category, limit, cursor)
    return {
        "data": [serialize(row, expanded=False) for row in rows],
        "meta": {"nextCursor": rows[-1]["food_id"] if len(rows) == limit else None},
    }


def detail(db, dish_id):
    from app.core.exceptions import AppException

    row = dish_repository.find(db, dish_id)
    if not row:
        raise AppException("NOT_FOUND", "Dish not found", 404)
    return {"data": serialize(row)}
