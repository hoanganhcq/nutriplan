from app.repositories import dish_repository
from app.services import nutrition_service, vietfood


def serialize(row, *, expanded=True):
    food_id = row.get("vietfood_food_id")
    food, definitions = vietfood.catalog_record(food_id)
    attributes = vietfood.food_attributes(food_id)
    entity_type = attributes.get("entity_type") or row.get("entity_type") or "DISH"
    is_recipe = entity_type == "RECIPE"
    recipe = vietfood.reference_recipes().get(food_id) if is_recipe else None
    per_serving = (
        nutrition_service.catalog_portion(
            {
                "values": recipe.get("values", {}),
                "extra_values": recipe.get("extra_values", {}),
            },
            definitions if expanded else {},
            100,
        )
        if recipe
        else None
    )
    nutrition = (
        None
        if is_recipe
        else nutrition_service.display_portion(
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
        "entityType": entity_type,
        "defaultPortionG": float(row["default_portion_g"])
        if row.get("default_portion_g") is not None
        else None,
        "referencePortion": is_recipe,
        "servingLabel": (
            recipe.get("servingLabel")
            if recipe
            else food["reference_serving"]["label"]
            if food
            else None
        ),
        "per100g": nutrition,
        "perServing": per_serving,
        "tastes": attributes.get("tastes", []),
        "mealTypes": attributes.get("meal_types", []),
        "allergens": [
            {"code": code, "status": status}
            for code, status in vietfood.allergen_statuses(food_id).items()
            if status in {"contains", "possible"}
        ],
        "source": {
            "name": (recipe.get("sourceName") if recipe else None)
            or row.get("source_name"),
            "url": (recipe.get("sourceUrl") if recipe else None)
            or row.get("source_url"),
            "recordId": (
                recipe.get("sourceRecord")
                if recipe
                else food["nutrition"]["record_id"]
                if food
                else None
            ),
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
