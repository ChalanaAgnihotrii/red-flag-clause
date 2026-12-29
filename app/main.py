"""The web API.

    uvicorn --factory app.main:from_env

Open http://localhost:8080/docs to try it in the browser (see app/README.md).
"""
import logging
from contextlib import asynccontextmanager
from secrets import compare_digest

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

from app.schemas import Decision, NewReview, Question, Review, Sample
from app.service import Busy, Conflict, NotFound, ReviewService, samples
from app.settings import Settings
from models.client import HttpClient, ModelClient
from models.embed import HttpEmbedder
from playbook.ask import Answer, ask
from playbook.search import Guide

log = logging.getLogger("clauseai")


def create_app(client: ModelClient, settings: Settings, guide: Guide | None = None) -> FastAPI:
    service = ReviewService(client, settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        service.close()

    app = FastAPI(title="ClauseAI", lifespan=lifespan,
                  description="Flags risky clauses in creator contracts. Not legal advice. It never sends or signs.")
    header = APIKeyHeader(name="X-API-Key", auto_error=False)

    def allowed(key: str | None = Security(header)) -> None:
        if not key or not compare_digest(key.encode(), settings.api_key.encode()):
            raise HTTPException(401, "Missing or wrong X-API-Key.")

    locked = [Depends(allowed)]

    @app.exception_handler(NotFound)
    def not_found(_, __):
        return JSONResponse({"detail": "Not found."}, 404)

    @app.exception_handler(Conflict)
    def conflict(_, error):
        return JSONResponse({"detail": str(error)}, 409)

    @app.exception_handler(Busy)
    def busy(_, __):
        return JSONResponse({"detail": "Too many reviews are waiting. Try again in a few minutes."}, 429)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/samples")
    def list_samples() -> list[Sample]:
        return list(samples().values())

    @app.post("/reviews", status_code=202, dependencies=locked)
    def start(request: NewReview) -> Review:
        """Start reading a sample contract. Then ask for the review until its status is "waiting"."""
        return service.start(request)

    @app.get("/reviews/{review_id}", dependencies=locked)
    def read(review_id: str) -> Review:
        return service.get(review_id)

    @app.post("/reviews/{review_id}/decision", status_code=202, dependencies=locked)
    def decide(review_id: str, answer: Decision) -> Review:
        """Approve, redraft or stop. Only an approval saves the deal."""
        return service.decide(review_id, answer)

    @app.post("/reviews/{review_id}/retry", status_code=202, dependencies=locked)
    def retry(review_id: str) -> Review:
        """Continue a failed review from the step that failed."""
        return service.retry(review_id)

    @app.post("/playbook/ask", dependencies=locked)
    def ask_playbook(request: Question) -> Answer:
        """Answer from the playbook, with the notes it used. It says so when the playbook has no answer."""
        if not guide:
            raise HTTPException(503, "The playbook search needs a Postgres database.")
        try:
            guide.build()  # does nothing unless the playbook has changed
            return ask(client, guide, request.question)
        except OSError:
            log.exception("The playbook search failed")
            raise HTTPException(503, "The model is not available. Try again later.")

    return app


def from_env() -> FastAPI:
    settings = Settings.from_env()
    guide = None
    if settings.database_url:
        embedder = HttpEmbedder()
        guide = Guide(settings.database_url, embedder, embedder.model)
    return create_app(HttpClient(), settings, guide)
