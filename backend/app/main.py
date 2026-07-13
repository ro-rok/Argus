from contextlib import asynccontextmanager

from fastapi import FastAPI
from pymongo import AsyncMongoClient

from app.core.config import get_settings
from app.api.router import api_router
from app.repositories.incidents import InMemoryIncidentRepository, MongoIncidentRepository
from app.repositories.investigation_events import InMemoryInvestigationEventRepository, build_mongo_investigation_event_repository
from app.services.jobs import ArqInvestigationQueue, NoopInvestigationQueue


async def build_investigation_queue(redis_url: str):
    if not redis_url:
        return NoopInvestigationQueue()
    try:
        from arq import create_pool
        from arq.connections import RedisSettings
    except ImportError as exc:
        raise RuntimeError("ARQ is required when REDIS_URL is configured") from exc

    redis_pool = await create_pool(RedisSettings.from_dsn(redis_url))
    return ArqInvestigationQueue(redis_pool)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    mongo_client = None

    if settings.mongodb_uri:
        mongo_client = AsyncMongoClient(settings.mongodb_uri)
        repository = MongoIncidentRepository(mongo_client[settings.mongodb_database])
        await repository.ensure_indexes()
        # M10.0: a separate, sync-native pymongo.MongoClient -- see
        # app/repositories/investigation_events.py's module docstring for
        # why the durable event log uses its own driver instead of the
        # AsyncMongoClient above.
        event_repository = build_mongo_investigation_event_repository(settings.mongodb_uri, settings.mongodb_database)
        await event_repository.ensure_indexes()
    else:
        repository = InMemoryIncidentRepository()
        event_repository = InMemoryInvestigationEventRepository()

    investigation_queue = await build_investigation_queue(settings.redis_url)
    app.state.mongo_client = mongo_client
    app.state.incident_repository = repository
    app.state.investigation_event_repository = event_repository
    app.state.investigation_queue = investigation_queue

    try:
        yield
    finally:
        await investigation_queue.close()
        if mongo_client is not None:
            await mongo_client.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.include_router(api_router)

    @app.get("/health")
    async def health():
        # M11: process-liveness only -- proves the FastAPI process is up and
        # routing requests. Deliberately does NOT probe Mongo/Redis/Groq/
        # OpenAI; a health check must never claim an external dependency is
        # healthy without actually checking it. Used as Render's Web Service
        # health-check path.
        return {"status": "ok"}

    return app


app = create_app()
