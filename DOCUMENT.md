# LegalMitra AI — ⚡ GROQ Variant
## Complete Technical Documentation

---

## Overview
| Property | Value |
|----------|-------|
| **Variant** | ⚡ GROQ |
| **Provider** | Groq Cloud API |
| **API Key** | gsk_... |
| **Daily Limit** | 14,400/day |
| **Response Speed** | 1-2 sec |
| **Works Offline** | ❌ Needs internet |
| **Cost** | FREE |
| **Get Key** | https://console.groq.com |

---

## Project Structure

```
LegalMitra_Groq/
├── backend/
│   ├── main.py           → FastAPI server (9 endpoints)
│   ├── agent.py          → Groq Cloud API integration
│   ├── rag_pipeline.py   → PDF → ChromaDB indexing
│   ├── doc_generator.py  → RTI/FIR/Notice .docx creation
│   ├── requirements.txt  → Python dependencies
│   └── .env.example      → Configuration template
├── data/
│   ├── laws/             ← PUT YOUR LAW PDFs HERE
│   ├── chroma_db/        ← Auto-created by --build
│   └── generated_docs/   ← Auto-created, holds .docx files
├── frontend/
│   └── index.html        → Chat UI (open directly in browser)
├── QUICKSTART.md         → 3-step start guide
├── SETUP.md              → Full setup instructions
└── DOCUMENT.md           → This file
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | App info |
| GET | `/health` | System status — checks agent + KB |
| POST | `/chat` | Main endpoint — legal Q&A |
| POST | `/generate-document` | Download RTI/FIR/Notice .docx |
| POST | `/build-knowledge-base` | Trigger PDF indexing |
| GET | `/categories` | 5 legal categories |
| GET | `/emergency-contacts` | Indian helpline numbers |
| GET | `/demo-scenarios` | 4 pre-built demo queries |
| GET | `/docs` | Swagger interactive API docs |

---

## POST /chat

**Request:**
```json
{
  "message": "My landlord locked my house without notice",
  "language": "english"
}
```

**Response:**
```json
{
  "reply": "Your landlord has committed criminal trespass...",
  "category": "civil",
  "laws_applied": ["Transfer of Property Act — Section 106", "IPC Section 441"],
  "action_steps": ["Step 1: Send Legal Notice", "Step 2: File police complaint"],
  "document_type": "legal_notice",
  "your_rights": "You have the right to...",
  "punishment": "IPC 441: Up to 3 months imprisonment",
  "emergency_contact": "100"
}
```

---

## How RAG Works

```
Your Law PDFs (data/laws/)
         ↓ PyMuPDF reads every page
Raw text (500-2000 pages)
         ↓ RecursiveCharacterTextSplitter
3,500+ chunks (600 chars, 80 overlap)
         ↓ HuggingFace Embeddings (free, local)
           sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
Dense vectors (384 dimensions)
         ↓ ChromaDB stores + indexes
data/chroma_db/  (persists on disk)

At query time:
User question → same embedding → ChromaDB similarity search
→ Top 5 matching law chunks retrieved
→ Sent as context to Groq Cloud API
→ Structured JSON response returned
```

---

## Demo Scenarios

| # | Scenario | PDFs Used |
|---|----------|-----------|
| 1 | Bad Roads → RTI | RTI-Act_English.pdf, the_constitution_of_india.pdf |
| 2 | Workplace Harassment | posh act.pdf, india penal code.pdf |
| 3 | Online Fraud | IT-Act-Rules_2000_0.pdf, india penal code.pdf |
| 4 | Illegal Eviction | transfer of property.pdf, india penal code.pdf |

---

## Document Generation

Four document types supported:

| Type | Use Case | Legal Basis |
|------|----------|-------------|
| `rti` | Request info from government | RTI Act 2005 Section 6 |
| `fir` | Report a crime to police | CrPC Section 154 |
| `legal_notice` | Warn someone to stop illegal act | Civil Law |
| `complaint` | Formal complaint to authority | Consumer/Labour Law |

---

## Troubleshooting

| Error Message | Cause | Solution |
|---------------|-------|----------|
| `Agent not ready` | API key missing or wrong | Check .env file |
| `KB not built` | No PDFs indexed | Run `python rag_pipeline.py --build` |
| `No PDFs found` | data/laws/ empty | Copy PDFs to data/laws/ |
| `503 Service Unavailable` | Provider API issue | Check API key and internet |
| `500 Internal Error` | LLM returned bad JSON | Try again — usually transient |

---

## Production Deployment

### Backend (Render.com — Free Tier)
1. Push to GitHub
2. New Web Service → connect repo
3. Root directory: `backend`
4. Build: `pip install -r requirements.txt`
5. Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
6. Add environment variables from .env

### Frontend (Netlify — Free)
1. Update `API_BASE` in `frontend/index.html` to your Render URL
2. Drag `frontend/` folder to https://app.netlify.com/drop
