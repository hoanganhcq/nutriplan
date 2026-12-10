"""Export production API metadata without opening a database connection."""

import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.environ.update(
    {
        "ENVIRONMENT": "production",
        "DATABASE_URL": "mysql://unused:unused@127.0.0.1:1/nutriplan",
        "CORS_ORIGINS": '["https://app.example.invalid"]',
        "VISION_PROVIDER": "unavailable",
    }
)

from app.main import app  # noqa: E402

schema = app.openapi()
schema["servers"] = [{"url": "/", "description": "API origin; no /api/v1 prefix"}]
# JSON is valid YAML 1.2 and avoids adding a serializer dependency.
target = BACKEND / "openapi.yaml"
target.write_text(
    json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
    newline="\n",
)
print(f"Exported {len(schema['paths'])} API paths")
