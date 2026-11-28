"""Root API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1 import action_plan, ai, auth, community, environment, health, locations, profile, simulator

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(locations.router)
api_router.include_router(environment.router)
api_router.include_router(action_plan.router)
api_router.include_router(ai.router)
api_router.include_router(simulator.router)
api_router.include_router(community.router)
