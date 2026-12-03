"""Export FastAPI OpenAPI schema to packages/api-client/openapi.json."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings
from app.main import create_app


def main() -> None:
    app = create_app(
        Settings(
            app_env="test",
            database_url="sqlite+aiosqlite:///:memory:",
        )
    )
    schema = app.openapi()
    output = ROOT / "packages" / "api-client" / "openapi.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Exported OpenAPI schema to {output}")


if __name__ == "__main__":
    main()
