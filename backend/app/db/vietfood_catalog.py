from app.db.database import get_connection
from app.db.health_rules import import_health_rules
from app.services.vietfood import import_catalog

if __name__ == "__main__":
    with get_connection() as db:
        count = import_catalog(db)
        rule_count = import_health_rules(db)
    print(f"VietFood catalog ready: {count} foods, {rule_count} health rules")
