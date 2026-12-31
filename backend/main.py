"""Run from repository root with uvicorn backend.main:app (one worker)."""
from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import accounts, cases, companion
from .db import ROOT, Store
from .processing import Jobs
from .security import LoginThrottle, claim_runtime, production


def create_app():
    prod = production()
    api = FastAPI(title="脉图 / ArteryLab", redoc_url=None,
                  docs_url=None if prod else "/docs", openapi_url=None if prod else "/openapi.json")
    api.include_router(accounts.router)
    api.include_router(cases.router)
    api.include_router(companion.router)

    @api.get("/healthz", include_in_schema=False)
    def ready(request: Request):
        # No account, case or deployment details in this response.
        try:
            with request.app.state.store.engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1")
        except Exception:
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return {"status": "ok"}

    @api.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        field = str(exc.errors()[0]["loc"][-1]) if exc.errors()[0]["loc"] else "参数"
        return JSONResponse({"detail": f"{field} 格式或长度无效"}, status_code=422)

    @api.exception_handler(HTTPException)
    async def http_error(request, exc):
        return JSONResponse({"detail": str(exc.detail)}, status_code=exc.status_code, headers=exc.headers)

    @api.exception_handler(Exception)
    async def unexpected(request, exc):
        return JSONResponse({"detail": "服务内部错误，请检查服务日志"}, status_code=500)

    @api.middleware("http")
    async def private(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @asynccontextmanager
    async def lifespan(app):
        store = api.state.store = Store()
        jobs = api.state.jobs = Jobs(store)
        lease = None
        try:
            if prod:
                lease = claim_runtime(store.images.parent)
                api.state.login_throttle = LoginThrottle()
                api.state.upload_lock = asyncio.Lock()
            jobs.bootstrap()
            yield
        finally:
            jobs.pool.shutdown(wait=True)
            store.engine.dispose()
            if lease is not None:
                lease.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/api", api)
    dist = ROOT / "web" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


app = create_app()
