from __future__ import annotations
from fastapi import Request
from soc_copilot.config import get_settings, Settings


async def get_db(request: Request):
    async with request.app.state.db() as session:
        yield session


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings
