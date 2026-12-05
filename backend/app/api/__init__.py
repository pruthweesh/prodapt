"""Root API router registration."""

from fastapi import APIRouter

from app.api.agents import router as agents_router
from app.api.auth import public_router, router as auth_router
from app.api.copilot import router as copilot_router
from app.api.health import router as health_router
from app.api.jobs import router as jobs_router
from app.api.knowledge_ingestion import router as knowledge_ingestion_router
from app.api.knowledge_retrieval import router as knowledge_retrieval_router
from app.api.locations import router as locations_router
from app.api.pipelines import router as pipelines_router
from app.api.playbooks import router as playbooks_router
from app.api.products import router as products_router

router = APIRouter()
router.include_router(health_router, prefix="/api")
router.include_router(public_router, prefix="/api/public")
router.include_router(auth_router, prefix="/api/auth")
router.include_router(products_router, prefix="/api/products")
router.include_router(locations_router, prefix="/api/locations")
router.include_router(jobs_router, prefix="/api/jobs")
router.include_router(pipelines_router, prefix="/api/pipelines")
router.include_router(playbooks_router, prefix="/api/playbooks")
router.include_router(copilot_router, prefix="/api/copilot")
router.include_router(knowledge_ingestion_router, prefix="/api/knowledge")
router.include_router(knowledge_retrieval_router, prefix="/api/knowledge")
router.include_router(agents_router, prefix="/api/agents")
