"""main.py — LegalMitra AI (GROQ variant) — FastAPI Production Server"""
import os, logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("main")
logging.getLogger("chromadb").setLevel(logging.WARNING)
logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)

_BACKEND_DIR  = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
os.environ.setdefault("CHROMA_DB_PATH",  os.path.join(_PROJECT_ROOT,"data","chroma_db"))
os.environ.setdefault("LAW_PDF_FOLDER",  os.path.join(_PROJECT_ROOT,"data","laws"))
os.environ.setdefault("DOC_OUTPUT_DIR",  os.path.join(_PROJECT_ROOT,"data","generated_docs"))

from rag_pipeline import RAGPipeline
from agent import LegalMitraAgent
from doc_generator import DocumentGenerator

rag     = RAGPipeline()
agent: Optional[LegalMitraAgent] = None
doc_gen = DocumentGenerator()

@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent
    log.info("Starting LegalMitra AI — GROQ variant...")
    try:
        agent = LegalMitraAgent(rag)
        log.info("Agent initialized successfully.")
    except (EnvironmentError, ImportError) as e:
        log.error("Agent init failed:\n%s", e)
        agent = None
    if rag.is_ready():
        s = rag.status()
        log.info("Knowledge base: READY — %d chunks", s.get("chunks",0))
    else:
        log.warning("Knowledge base: NOT BUILT — run: python rag_pipeline.py --build")
    yield
    log.info("Server shutting down.")

app = FastAPI(
    title="LegalMitra AI — GROQ",
    description="India Legal Rights Assistant (GROQ variant)",
    version="1.0.0",
    lifespan=lifespan
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], allow_credentials=True)

@app.exception_handler(Exception)
async def global_error(request: Request, exc: Exception):
    log.error("Error on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(status_code=500, content={"detail": str(exc), "type": type(exc).__name__})

class ChatRequest(BaseModel):
    message: str; language: str = "english"; session_id: str = "default"

class ChatResponse(BaseModel):
    reply: str; category: str; laws_applied: list[str]
    action_steps: list[str]; document_type: Optional[str] = None
    your_rights: Optional[str] = None; punishment: Optional[str] = None
    emergency_contact: Optional[str] = None

class DocumentRequest(BaseModel):
    doc_type: str; user_name: str; user_address: str
    issue_description: str; authority_name: str = ""; respondent_name: str = ""

@app.get("/")
def root():
    return {"app":"LegalMitra AI","variant":"GROQ","docs":"/docs","health":"/health"}

@app.get("/health")
def health():
    kb     = rag.status()
    issues = []
    if not rag.is_ready():   issues.append("Knowledge base not built — run: python rag_pipeline.py --build")
    if agent is None:        issues.append("Agent not initialized — check API key / provider setup in .env")
    return {"status":"ok" if not issues else "degraded","variant":"GROQ",
            "agent_ready":agent is not None,"kb_ready":rag.is_ready(),
            "kb_chunks":kb.get("chunks",0),"issues":issues}

@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if agent is None:
        raise HTTPException(503, "Agent not ready. Check .env configuration and restart server.")
    try:
        result = await agent.process_query(req.message, req.language)
        allowed = set(ChatResponse.model_fields.keys())
        return ChatResponse(**{k:v for k,v in result.items() if k in allowed})
    except ValueError  as e: raise HTTPException(400, str(e))
    except RuntimeError as e: raise HTTPException(503, str(e))

@app.post("/generate-document")
async def generate_document(req: DocumentRequest):
    if agent is None:
        raise HTTPException(503, "Agent not ready. Check .env configuration and restart server.")
    try:
        # Step 1: Tell the LLM to draft the raw issue into a professional statement
        drafted_text = await agent.draft_document_body(req.issue_description, req.doc_type)

        # Step 2: Inject the beautifully drafted text into the MS Word Template
        path = doc_gen.generate(req.doc_type, req.user_name, req.user_address,
                                drafted_text, req.authority_name, req.respondent_name)
        return FileResponse(path, filename=f"LegalMitra_{req.doc_type.upper()}.docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    except Exception as e: raise HTTPException(500, str(e))

@app.post("/build-knowledge-base")
async def build_kb(pdf_folder: str = "data/laws"):
    try:    return {"status":"success","chunks_indexed":rag.build(pdf_folder)}
    except (FileNotFoundError,ValueError) as e: raise HTTPException(400, str(e))
    except Exception as e: raise HTTPException(500, str(e))

@app.get("/categories")
def categories():
    return {"categories":[
        {"id":"criminal","label":"Criminal / FIR","icon":"⚖️","examples":["assault","theft","domestic violence"]},
        {"id":"cyber",   "label":"Cyber Crime",   "icon":"💻","examples":["online fraud","hacking","OTP scam"]},
        {"id":"consumer","label":"Consumer Rights","icon":"🛒","examples":["defective product","refund denied"]},
        {"id":"civil",   "label":"Civil / RTI",   "icon":"🏘️","examples":["bad roads","RTI filing","eviction"]},
        {"id":"labour",  "label":"Labour Rights", "icon":"👷","examples":["unpaid salary","harassment","fired"]}]}

@app.get("/emergency-contacts")
def emergency():
    return {"contacts":[
        {"name":"Police Emergency",    "number":"100"},
        {"name":"Women Helpline",      "number":"1091"},
        {"name":"Cyber Crime",         "number":"1930"},
        {"name":"Child Helpline",      "number":"1098"},
        {"name":"National Legal Aid",  "number":"15100"},
        {"name":"Consumer Helpline",   "number":"1800-11-4000"},
        {"name":"Senior Citizen",      "number":"14567"},
        {"name":"Ambulance",           "number":"108"}]}

@app.get("/demo-scenarios")
def demos():
    return {"scenarios":[
        {"id":1,"icon":"🛣️","title":"Bad Roads",             "category":"civil",    "query":"Roads in my area are broken for 6 months, nobody is fixing them"},
        {"id":2,"icon":"👩","title":"Workplace Harassment",  "category":"labour",   "query":"My boss is sexually harassing me at office and creating hostile work environment"},
        {"id":3,"icon":"💻","title":"Online Fraud",          "category":"cyber",    "query":"Someone scammed me Rs 15,000 online through a fake e-commerce website"},
        {"id":4,"icon":"🏠","title":"Illegal Eviction",      "category":"civil",    "query":"My landlord locked my house without notice and threw my belongings outside"}]}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=os.getenv("HOST","0.0.0.0"), port=int(os.getenv("PORT",8000)), reload=True)
