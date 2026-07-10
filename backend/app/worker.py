from pymongo import AsyncMongoClient

from app.core.config import get_settings
from app.repositories.incidents import MongoIncidentRepository
from app.repositories.investigation_events import build_mongo_investigation_event_repository
from app.services.investigation import InvestigationService

try:
    from arq.connections import RedisSettings
except ImportError:
    RedisSettings = None


async def startup(ctx):
    settings = get_settings()
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI is required for the ARQ worker")
    mongo_client = AsyncMongoClient(settings.mongodb_uri)
    repository = MongoIncidentRepository(mongo_client[settings.mongodb_database])
    await repository.ensure_indexes()
    # M10.0: separate sync-native driver -- see app/repositories/
    # investigation_events.py's module docstring.
    event_repository = build_mongo_investigation_event_repository(settings.mongodb_uri, settings.mongodb_database)
    await event_repository.ensure_indexes()
    ctx["mongo_client"] = mongo_client
    ctx["incident_repository"] = repository
    ctx["investigation_event_repository"] = event_repository


async def shutdown(ctx):
    mongo_client = ctx.get("mongo_client")
    if mongo_client is not None:
        await mongo_client.close()


async def run_investigation_job(ctx, incident_id: str):
    service = InvestigationService(ctx["incident_repository"], ctx.get("investigation_event_repository"))
    await service.run_investigation(incident_id)


class WorkerSettings:
    settings = get_settings()
    functions = [run_investigation_job]
    on_startup = startup
    on_shutdown = shutdown
    max_tries = 1
    job_timeout = 600
    redis_settings = RedisSettings.from_dsn(settings.redis_url) if RedisSettings and settings.redis_url else None
