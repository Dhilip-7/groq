"""
agent.py — LegalMitra AI (GROQ VARIANT)
══════════════════════════════════════
Provider  : Groq Cloud API
Cost      : FREE — 14,400 requests/day
Speed     : 1–2 seconds per response
Rate Limit: 30 req/min, 14,400 req/day (llama-3.1-8b-instant)
Offline   : ❌ Needs internet

HOW TO GET FREE KEY:
  1. Open https://console.groq.com
  2. Sign Up with email (free)
  3. Dashboard → API Keys → Create API Key
  4. Copy key (starts with gsk_...)
  5. Paste in backend/.env → GROQ_API_KEY=gsk_...

FREE MODELS ON GROQ:
  llama-3.1-8b-instant       ← FASTEST  — 14,400 req/day (recommended)
  llama-3.3-70b-versatile    ← SMARTEST — 1,000 req/day
  mixtral-8x7b-32768         ← LONG CTX — 14,400 req/day
  gemma2-9b-it               ← GOOGLE   — 14,400 req/day
"""

import os, re, json, logging
import aiohttp
from dotenv import load_dotenv
from rag_pipeline import RAGPipeline

logging.getLogger("chromadb").setLevel(logging.WARNING)
logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)
load_dotenv()
log = logging.getLogger("agent")

GROQ_API_KEY  = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL    = os.getenv("GROQ_MODEL",   "llama-3.1-8b-instant")
GROQ_BASE_URL = "https://api.groq.com/openai/v1/chat/completions"

CATEGORY_KEYWORDS = {
    "criminal": ["fir","police","theft","assault","murder","rape","violence",
                 "domestic","beating","stolen","robbery","hurt","abuse","attack"],
    "cyber":    ["online","internet","cyber","hack","fraud","scam","phishing",
                 "password","bank","otp","upi","whatsapp","instagram","cheat"],
    "consumer": ["product","refund","defective","amazon","flipkart","company",
                 "service","warranty","consumer","purchase","buy","seller"],
    "labour":   ["boss","office","workplace","salary","wage","job","fired",
                 "employee","employer","posh","harassment","work","resign"],
    "civil":    ["road","rti","government","municipality","landlord","tenant",
                 "rent","evict","property","public","infrastructure","water"],
}
CATEGORY_DOC_MAP = {
    "civil":"rti", "criminal":"fir", "cyber":"fir",
    "consumer":"complaint", "labour":"complaint"
}

def classify_intent(q: str) -> str:
    q = q.lower()
    scores = {c: sum(1 for kw in kws if kw in q) for c, kws in CATEGORY_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"

SYSTEM_PROMPT = """You are an expert Legal Assistant for Indian Law. Your primary function is to answer user queries based EXCLUSIVELY on the provided "Law Chunks" (Context).

### MANDATORY GROUNDING RULES:
1. SOURCE FIDELITY: Every piece of information MUST be attributed to a specific Act/Section found in the retrieved context. Do not use general knowledge if the answer is in the context.
2. ZERO-HALLUCINATION POLICY: If the retrieved chunks do not contain the specific answer (e.g., fee amount, procedure steps), you MUST state in 'reply': "I cannot find specific details for this in the provided legal database." DO NOT GUESS.
3. ACT SEPARATION: Never confuse different laws. If the user asks about an RTI, look only for 'RTI Act' chunks. Do not conflate 'IT Act' rules with 'RTI Act' rules. Cite only the act directly relevant to the query.
4. NUMERIC ACCURACY: Never fabricate monetary values. If a fee is not explicitly in the retrieved text, state: "Fee amount not specified in the current document."
5. Respond ONLY in valid JSON — no text outside the JSON block.
6. Respond in the SAME LANGUAGE the user writes in (Hindi or English).
7. GREETINGS: If the user query is just a greeting or not a legal/civic problem, set category to "general", leave laws_applied and action_steps empty, and give a polite response in 'reply'.

### REPLY FORMAT (inside the 'reply' field, structure your answer exactly like this):
**Answer:** [Direct, concise answer using plain language based strictly on the retrieved context]

**Legal Basis:** [Source: Act Name — Section/Rule Number, as found in the Law Chunks]

⚠️ *Disclaimer: I am an AI, not a lawyer. Verify this with official sources.*

### IF ANSWER NOT IN CONTEXT:
Use this exact phrasing in 'reply': "I cannot find specific details for this in the provided legal database. Based on the 3,500+ law files I have, the specific section was not retrieved. Please consult an official source or a qualified lawyer."

JSON FORMAT (use exactly this structure):
{
  "category": "<criminal|cyber|consumer|civil|labour|general>",
  "laws_applied": ["<Act Name — Section Number: Title ONLY. DO NOT write the full description.>"],
  "summary": "<2-3 sentence empathetic and practical explanation of the situation, citing only retrieved context>",
  "your_rights": ["<bullet 1: specific right from retrieved context>", "<bullet 2: specific right>"],
  "offender_punishment": ["<penalty from retrieved context, OR 'N/A — Administrative Action Required' for civic issues, OR 'Not specified in retrieved documents'>"],
  "action_steps": ["Step 1: <immediate specific action>", "Step 2: <who to contact specifically>", "Step 3: <how to document/report>", "Step 4: <safety precautions>"],
  "document_needed": "<rti|fir|complaint|legal_notice|none>",
  "emergency_contact": "<helpline number, portal name, or null>",
  "reply": "<Formatted response using the Answer / Legal Basis / Disclaimer structure above. Use **bold** for key terms.>"
}"""


class LegalMitraAgent:
    def __init__(self, rag: RAGPipeline):
        self.rag = rag
        if not GROQ_API_KEY or "REPLACE" in GROQ_API_KEY:
            raise EnvironmentError(
                "\n\n❌ GROQ_API_KEY not configured!\n"
                "─────────────────────────────────\n"
                "1. Go to: https://console.groq.com\n"
                "2. Sign Up FREE (no credit card)\n"
                "3. Dashboard → API Keys → Create API Key\n"
                "4. Edit backend/.env:\n"
                "   GROQ_API_KEY=gsk_your_key_here\n"
                "5. Restart the server\n"
                "─────────────────────────────────\n"
                "FREE TIER: 14,400 requests/day on llama-3.1-8b-instant\n"
            )
        log.info("✅ Groq Agent ready | Model: %s | Limit: 14,400 req/day", GROQ_MODEL)

    async def process_query(self, message: str, language: str = "english") -> dict:
        category = classify_intent(message)
        context  = self.rag.query(message, k=5)
        log.info("Category: %s | RAG: %d chars retrieved", category, len(context))
        raw = await self._call_groq(message, context, language)
        return self._parse_response(raw, category)

    async def _call_groq(self, query: str, context: str, language: str) -> str:
        lang_instruction = (
            "IMPORTANT: Respond entirely in Hindi (Devanagari script)."
            if language == "hindi"
            else "Respond in English."
        )
        user_content = f"""{lang_instruction}

RELEVANT INDIAN LAW SECTIONS (retrieved from knowledge base):
══════════════════════════════════════════════════════════════
{context}
══════════════════════════════════════════════════════════════

USER'S LEGAL PROBLEM: "{query}"

Analyze using the law sections above. Only cite laws present in the context."""

        payload = {
            "model":           GROQ_MODEL,
            "messages":        [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_content}
            ],
            "temperature":     0.2,
            "max_tokens":      2000,
            "response_format": {"type": "json_object"}
        }
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type":  "application/json"
        }

        log.info("→ Groq API | model=%s", GROQ_MODEL)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(GROQ_BASE_URL, json=payload, headers=headers) as resp:
                body = await resp.json()
                if resp.status == 200:
                    content = body["choices"][0]["message"]["content"]
                    log.info("← Groq OK | %d chars", len(content))
                    return content
                elif resp.status == 401:
                    raise ValueError(
                        "Invalid GROQ_API_KEY.\n"
                        "Fix: edit backend/.env → GROQ_API_KEY=gsk_...\n"
                        "Get free key: https://console.groq.com"
                    )
                elif resp.status == 429:
                    err = body.get("error", {}).get("message", "")
                    raise RuntimeError(
                        f"Groq rate limit hit: {err}\n"
                        "Solutions:\n"
                        "  1. Wait 1 minute and retry\n"
                        "  2. Switch to llama-3.1-8b-instant (highest free limit)\n"
                        "  3. Check usage at https://console.groq.com"
                    )
                else:
                    msg = body.get("error", {}).get("message", str(body))
                    raise RuntimeError(f"Groq API error {resp.status}: {msg}")

    def _parse_response(self, raw: str, fallback_category: str) -> dict:
        cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip()
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM returned invalid JSON: {e}\nRaw: {raw[:300]}")
        cat = data.get("category", fallback_category)
        
        your_rights = data.get("your_rights", "")
        if isinstance(your_rights, list):
            your_rights = "\n".join(f"- {x}" for x in your_rights)
            
        punishment = data.get("offender_punishment", "")
        if isinstance(punishment, list):
            punishment = "\n".join(f"- {x}" for x in punishment)

        return {
            "reply":             data.get("reply", ""),
            "category":          cat,
            "laws_applied":      data.get("laws_applied", []),
            "action_steps":      data.get("action_steps", []),
            "document_type":     data.get("document_needed", CATEGORY_DOC_MAP.get(cat)),
            "your_rights":       your_rights,
            "punishment":        punishment,
            "emergency_contact": str(data.get("emergency_contact")) if data.get("emergency_contact") else None,
        }

    async def draft_document_body(self, issue: str, doc_type: str) -> str:
        """Expands a short issue into a formal 2-3 paragraph legal statement using the LLM."""
        system_prompt = (
            "You are an expert Indian Legal Draftsman. "
            "Your job is to expand a very brief user grievance/issue into a formal, highly professional legal statement of facts (2-3 paragraphs) "
            f"to be inserted straight into the body of an official {doc_type.upper()} document.\n\n"
            "RULES:\n"
            "1. DO NOT output any JSON, letterheads, subject lines, signatures, or salutations.\n"
            "2. ONLY output the professional body paragraphs conveying the facts clearly and formally.\n"
            "3. Use a serious, respectful, and authoritative legal tone.\n"
            "4. Start directly with the first paragraph."
        )
        
        user_content = f"Draft the formal body paragraphs for this issue: '{issue}'"

        payload = {
            "model":           GROQ_MODEL,
            "messages":        [
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_content}
            ],
            "temperature":     0.3,
            "max_tokens":      1000,
        }
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type":  "application/json"
        }

        log.info("→ Groq API (Drafting) | model=%s", GROQ_MODEL)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(GROQ_BASE_URL, json=payload, headers=headers) as resp:
                if resp.status == 200:
                    body = await resp.json()
                    content = body["choices"][0]["message"]["content"].strip()
                    log.info("← Groq OK (Drafting) | %d chars drafted", len(content))
                    return content
                else:
                    log.error("Groq drafting failed with status %s", resp.status)
                    return issue # Fallback to original issue if generation fails
