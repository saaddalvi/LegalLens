import asyncio
import json
import logging
import os
import threading
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from svix.webhooks import Webhook, WebhookVerificationError

from .ask.answer_cache import AnswerCache
from .ask.answering import Answerer
from .ask.database import LawConversationQueries
from .ask.fallback import WebFallback, default_fallback
from .ask.router import ask_router
from .core.auth import ClerkVerifier, InvalidToken, TokenVerifier
from .core.database import CoreDatabase
from .core.embeddings import VoyageEmbedder
from .core.llm import LLM, GeminiLLM
from .core.models import (
    Provision,
)
from .core.rate_limit import RateLimiter
from .core.sse import (
    UNAVAILABLE,
)
from .law.corpus import Corpus
from .law.router import browse_router

BACKEND_DIR = Path(__file__).resolve().parents[2]
FIXTURE = BACKEND_DIR / "fixtures" / "sample_provisions.json"


class Database(LawConversationQueries, CoreDatabase):
    """The features' tables and queries as one object, built the same way as ever:
    `Database(url)` or `Database.from_env()`.

    Core owns the engine, the users table and the queries tied to no feature
    (`core.database`). Law conversations add their tables and queries as a mixin in their own
    package. Composing them here, in the composition root, keeps core free of any feature
    import.
    """


def fixture_provisions() -> list[Provision]:
    return [Provision(**p) for p in json.loads(FIXTURE.read_text())]


def default_corpus() -> Corpus:
    """Persistent local store, seeded from the fixture Corpus when empty.

    With REQUIRE_CORPUS=1 an empty store is an error instead: a deployment that lost
    its built Corpus must not quietly answer from a handful of sample Provisions.
    """
    path = os.environ.get("CHROMA_PATH", str(BACKEND_DIR / "data" / "chroma"))
    corpus = Corpus(path, VoyageEmbedder())
    if corpus.count() == 0:
        if os.environ.get("REQUIRE_CORPUS") == "1":
            raise RuntimeError(
                f"REQUIRE_CORPUS is set but the Corpus at {path} is empty; "
                "build it with `python -m legallens.build_corpus`"
            )
        corpus.add(fixture_provisions())
    return corpus


def is_fixture_corpus(corpus: Corpus) -> bool:
    """Whether the store holds only the sample fixture. The fixture is persisted when
    first seeded, so this looks at what is stored, not at what this process did."""
    sample = fixture_provisions()
    return corpus.count() == len(sample) and all(
        corpus.get(p.act, p.number) for p in sample
    )


class RouteContext:
    """What every router shares, built once by `create_app`: the lazily built Corpus, LLM,
    Fallback and answerer, and the checks that run before a route's work (sign-in, rate limit,
    database, ids). Nothing is built until first used."""

    def __init__(
        self,
        *,
        corpus: Corpus | None,
        llm: LLM | None,
        fallback: WebFallback | None,
        crag: bool,
        rate_limiter: RateLimiter | None,
        verifier: TokenVerifier | None,
        cache: AnswerCache | None,
        overlap: bool,
        database: Database | None,
    ) -> None:
        self.database = database
        self._corpus = corpus
        self._llm = llm
        self._fallback = fallback
        self._crag = crag
        self._cache = cache
        self._overlap = overlap
        self._verifier = verifier
        self._rate_limiter = rate_limiter
        # Built on first use, and again after a failed build.
        self.current_user = (
            self._current_user
        )  # FastAPI dependency: the signed-in user id

        def limit(user: str = Depends(self.current_user)) -> None:
            self._limit(user)

        self.limit = limit  # FastAPI dependency: the per-minute rate limit
        self.deps = lru_cache(maxsize=1)(self._build_deps)
        self.answerer = lru_cache(maxsize=1)(self._build_answerer)

    def _build_deps(self) -> tuple[Corpus, LLM, WebFallback]:
        return (
            self._corpus or default_corpus(),
            self._llm or GeminiLLM(),
            self._fallback or default_fallback(),
        )

    def _build_answerer(self) -> Answerer:
        c, l, f = self.deps()
        return Answerer(
            corpus=c,
            llm=l,
            fallback=f,
            crag=self._crag,
            cache=self._cache,
            overlap=self._overlap,
        )

    async def _current_user(self, request: Request) -> str:
        """The Clerk user id behind the bearer token; 401 before any work starts. The first
        request from a user also creates their users row."""
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        token = token.strip()
        unauthorized = HTTPException(
            401,
            "Sign in to use LegalLens.",
            headers={"WWW-Authenticate": "Bearer"},
        )
        if scheme.lower() != "bearer" or not token or self._verifier is None:
            raise unauthorized
        try:
            # Verifying may fetch the JWKS over the network, so it stays off the event loop.
            user = await asyncio.to_thread(self._verifier.verify, token)
        except InvalidToken as exc:
            # The reason (expired, wrong issuer, JWKS unreachable) helps whoever runs the
            # service; the token itself is never logged.
            logging.getLogger(__name__).warning("token refused: %s", exc)
            raise unauthorized from exc
        if self.database is not None:
            try:
                await self.database.ensure_user(user)
            except Exception:
                # /ask does not need the row, so a database outage must not stop it. The
                # routes that do need the database find out for themselves.
                logging.getLogger(__name__).exception("could not record the user")
        return user

    def _limit(self, user: str) -> None:
        """Rejects with 429 before any work starts, so a streamed answer never begins."""
        if self._rate_limiter is None:
            return
        wait = self._rate_limiter.check(user)
        if wait is not None:
            raise HTTPException(
                429,
                "Too many requests. Please wait a moment and try again.",
                headers={"Retry-After": str(wait)},
            )

    def browse_corpus(self) -> Corpus:
        try:
            return self.deps()[0]
        except Exception as exc:
            logging.getLogger(__name__).exception("dependencies unavailable")
            raise HTTPException(503, UNAVAILABLE) from exc

    def get_answerer(self) -> Answerer:
        try:
            return self.answerer()
        except Exception as exc:
            logging.getLogger(__name__).exception("dependencies unavailable")
            raise HTTPException(503, UNAVAILABLE) from exc

    def require_database(self) -> Database:
        if self.database is None:
            raise HTTPException(503, UNAVAILABLE)
        return self.database

    @staticmethod
    def require_uuids(missing: str, *ids: str) -> None:
        """404 for an id that is not a UUID: it names nothing."""
        try:
            for i in ids:
                uuid.UUID(i)
        except ValueError:
            raise HTTPException(404, missing) from None

    @staticmethod
    @asynccontextmanager
    async def reaching_database():
        """503 when the database cannot be reached."""
        try:
            yield
        except (SQLAlchemyError, OSError) as exc:
            # Type only: a database error quotes what was being written.
            logging.getLogger(__name__).error(
                "database unavailable: %s", type(exc).__name__
            )
            raise HTTPException(503, UNAVAILABLE) from exc


def create_app(
    *,
    corpus: Corpus | None = None,
    llm: LLM | None = None,
    fallback: WebFallback | None = None,
    crag: bool = True,
    rate_limiter: RateLimiter | None = None,
    verifier: TokenVerifier | None = None,
    cache: AnswerCache | None = None,
    overlap: bool = True,
    database: Database | None = None,
    webhook_secret: str | None = None,
) -> FastAPI:
    """Dependencies not supplied are built lazily on the first question.

    crag=False serves the plain-RAG baseline (no Grader, no Fallback) for evaluation.
    verifier turns a Clerk bearer token into a user id; /ask and /ask/stream require one, and
    with None they refuse every request.
    rate_limiter limits /ask and /ask/stream per signed-in user; None means no limit.
    cache remembers answers to repeated Queries; None means every Query is answered afresh.
    overlap makes the model calls of one answer at the same time where it can, which is quicker
    and uses some more of the quota; False makes them one after another.
    database holds users and their Law conversations; None means no database, and /ask needs
    none.
    webhook_secret is Clerk's Svix signing secret for /webhooks/clerk; None disables that route.
    /ask/stream and /ask/conversations need a database and answer 503 without one.
    """

    ctx = RouteContext(
        corpus=corpus,
        llm=llm,
        fallback=fallback,
        crag=crag,
        rate_limiter=rate_limiter,
        verifier=verifier,
        cache=cache,
        overlap=overlap,
        database=database,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # WARM_START=1 loads the Corpus and makes one embedding request now, so the first
        # question does not pay for it and a bad Voyage key shows at once. A failure is
        # logged and shows in /ready.
        if os.environ.get("WARM_START") == "1":

            def warm() -> None:
                c, model, _ = ctx.deps()
                if isinstance(model, GeminiLLM):
                    # Loading the model's library takes a while, and reading the law does not
                    # need it, so the server starts without waiting for it.
                    threading.Thread(target=model.warm_up, daemon=True).start()
                c.search("warm-up", 1)  # the first search calls the embedding service

            try:
                await asyncio.to_thread(warm)
            except Exception:
                logging.getLogger(__name__).exception("warm start failed")
        yield
        if database is not None:
            await database.dispose()

    app = FastAPI(title="LegalLens", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(
            ","
        ),
        allow_methods=["*"],
        allow_headers=["*"],
        # Without this a page on another origin cannot read when a 429 resets.
        expose_headers=["Retry-After"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        """Liveness: the process is up. See /ready for whether it can answer."""
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str | int | bool]:
        """Readiness: the Corpus loads, and whether it is only the sample fixture."""
        try:
            c, _, _ = ctx.deps()
            return {
                "status": "ready",
                "provisions": c.count(),
                "fixture": is_fixture_corpus(c),
            }
        except Exception as exc:
            logging.getLogger(__name__).exception("dependencies unavailable")
            raise HTTPException(503, "The service is not ready.") from exc

    @app.post("/webhooks/clerk")
    async def clerk_webhook(request: Request) -> dict[str, str]:
        """Clerk's webhook. Authenticated by its Svix signature, not a bearer token.
        `user.deleted` deletes the user's row and, by cascade, all their data."""
        if not webhook_secret or database is None:
            raise HTTPException(503, "Webhooks are not configured.")
        body = await request.body()
        try:
            Webhook(webhook_secret).verify(body, dict(request.headers))
            event = json.loads(body)
        except (WebhookVerificationError, ValueError) as exc:
            raise HTTPException(400, "Invalid webhook signature.") from exc
        if event.get("type") == "user.deleted":
            user_id = (event.get("data") or {}).get("id")
            if isinstance(user_id, str) and user_id:
                await database.delete_user(user_id)
        return {"status": "ok"}

    app.include_router(browse_router(ctx))
    app.include_router(ask_router(ctx))

    return app


app = create_app(
    rate_limiter=RateLimiter.from_env(),
    verifier=ClerkVerifier.from_env(),
    cache=AnswerCache.from_env(),
    overlap=os.environ.get("OVERLAP_CALLS", "1") != "0",
    database=Database.from_env(),
    webhook_secret=os.environ.get("CLERK_WEBHOOK_SECRET") or None,
)
