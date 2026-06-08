import logging
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from state.store import init_application, get_application, get_lock
from agent.loop import stream_agent
from tools.extractor import extract_document_fields
from tools.handlers import execute_tool

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_MESSAGE_LENGTH = 2000
ALLOWED_MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf"}

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_application(
        application_id="APP-001",
        applicant_name="Nancy Tyagi",
        unit_id="UNIT-4B",
        monthly_rent=2500,
    )
    yield


app = FastAPI(title="Rental Verification Agent", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.mount("/static", StaticFiles(directory="static"), name="static")


class ChatRequest(BaseModel):
    application_id: str
    message: str = Field(..., max_length=MAX_MESSAGE_LENGTH)


@app.post("/chat")
@limiter.limit("30/minute")
async def chat(request: Request, body: ChatRequest):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY is not set")

    if not get_application(body.application_id):
        raise HTTPException(status_code=404, detail="Application not found")

    logger.info("chat request for application %s", body.application_id)

    return StreamingResponse(
        stream_agent(
            application_id=body.application_id,
            user_message=body.message,
            api_key=api_key,
        ),
        media_type="text/event-stream",
    )


@app.post("/upload")
@limiter.limit("10/minute")
async def upload(
    request: Request,
    application_id: str = Form(...),
    doc_type: str = Form(...),
    file: UploadFile = File(...),
):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY is not set")

    if not get_application(application_id):
        raise HTTPException(status_code=404, detail="Application not found")

    media_type = file.content_type
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {media_type}")

    file_bytes = await file.read()
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large. Maximum size is 10 MB.")

    logger.info("upload: application=%s doc_type=%s size=%d", application_id, doc_type, len(file_bytes))

    try:
        fields = await extract_document_fields(doc_type, file_bytes, media_type, api_key)
    except Exception as e:
        logger.error("extraction failed for application %s: %s", application_id, e)
        raise HTTPException(status_code=422, detail=f"Could not extract fields from document: {e}")

    fields["application_id"] = application_id
    fields["doc_type"] = doc_type

    # acquire lock so upload and concurrent chat requests don't race on shared state
    async with get_lock(application_id):
        result, terminal = execute_tool("submit_document", fields, application_id)

    logger.info("submit_document result for application %s: %s", application_id, result)

    return {"result": result, "terminal": terminal, "extracted": fields}


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/health")
def health():
    return {"status": "ok"}
