# Author: Mani Padisetti
"""Health and status endpoints."""

from fastapi import APIRouter

from app.version import APP_NAME, APP_VERSION

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "healthy", "version": APP_VERSION, "name": APP_NAME}
