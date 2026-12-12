from __future__ import annotations

import asyncio
import sys

from app.config import Settings
from app.db import Database


async def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    settings = Settings()
    db = Database(settings.db_path)
    await db.connect()
    codes = await db.create_invite_codes(count)
    await db.close()
    print(f"Generated {len(codes)} invite codes:")
    for c in codes:
        print(c)


if __name__ == "__main__":
    asyncio.run(main())
