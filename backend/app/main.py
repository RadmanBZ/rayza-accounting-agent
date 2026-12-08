from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import agent, books, core
from app.config import get_settings
from app.services.errors import DomainError

settings = get_settings()
settings.validate_for_prod()

app = FastAPI(title="RAYZA Accounting Agent", version="0.1.0",
              description="Agentic accounting: double-entry ledger, GCC VAT, payroll, IFRS reports and a tool-calling agent.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(DomainError)
def domain_error(_: Request, exc: DomainError):
    return JSONResponse(status_code=422, content={"detail": str(exc), "code": exc.code})


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@app.get("/health")
def health():
    from app.agent.llm import get_provider

    return {"status": "ok", "provider": get_provider().name}


for r in (core.router, books.router, agent.router):
    app.include_router(r, prefix="/api")
