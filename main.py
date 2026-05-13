from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api import router
from app.store import bootstrap_storage


bootstrap_storage()

app = FastAPI(
    title="Portfolio Health Agent",
    version="0.1.0",
    description="Agentic loan portfolio monitoring prototype for Mifos-style microfinance operations.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/", include_in_schema=False)
def root() -> FileResponse:
    return FileResponse("index.html")


@app.get("/app.js", include_in_schema=False)
def frontend_js() -> FileResponse:
    return FileResponse("app.js", media_type="application/javascript")


@app.get("/styles.css", include_in_schema=False)
def frontend_css() -> FileResponse:
    return FileResponse("styles.css", media_type="text/css")
