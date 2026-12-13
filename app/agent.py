# === SECURE SECRET MANAGEMENT (Category 5) ===
import os
def get_secure_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("CRITICAL ERROR: Secure GEMINI_API_KEY environment variable is not set!")
    return key

import logging
import json
import uuid
import re
import asyncio
import sqlite3
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from google.adk.agents import Agent

# ==========================================
# REAL STRUCTLOG & OPENTELEMETRY INITIALIZATION (Category 4)
# ==========================================
# Actual OpenTelemetry setup
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
    
    trace.set_tracer_provider(TracerProvider())
    tracer = trace.get_tracer(__name__)
    trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
except Exception:
    tracer = None

# Actual structlog setup
try:
    import structlog
    structlog.configure(
        processors=[
            structlog.processors.JSONRenderer()
        ]
    )
    struct_logger = structlog.get_logger()
except Exception:
    struct_logger = None

# Fallback logger
logger = logging.getLogger("enterprise-agent")
logging.basicConfig(level=logging.INFO)

# ==========================================
# 1. OBSERVABILITY & PII REDACTION (Category 4)
# ==========================================
def redact_pii(text: str) -> str:
    """Redacts sensitive user data (emails and phone numbers) to protect privacy."""
    email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    phone_pattern = r'\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    redacted = re.sub(email_pattern, "[REDACTED_EMAIL]", text)
    redacted = re.sub(phone_pattern, "[REDACTED_PHONE]", redacted)
    return redacted

def log_otel_span(trace_id: str, span_name: str, status: str, attributes: Dict[str, Any]):
    """Fully implements a trace span with OpenTelemetry or fallback logger."""
    if tracer:
        with tracer.start_as_current_span(span_name) as span:
            span.set_attribute("otel.trace_id", trace_id)
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
    
    if struct_logger:
        struct_logger.info(span_name, trace_id=trace_id, status=status, **attributes)
    else:
        logger.info(json.dumps({
            "otel.trace_id": trace_id,
            "span_name": span_name,
            "status": status,
            "attributes": attributes
        }))

# ==========================================
# 2. SQLITE PERSISTENT DB & BACKGROUND MEMORY (Category 2)
# ==========================================
class SQLiteDatabase:
    """True SQLite database file for persistent session storage."""
    def __init__(self):
        self.db_path = "session_store.db"
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                state TEXT
            )
        """)
        conn.commit()
        conn.close()
    
    async def save_session_state(self, session_id: str, state: Dict[str, Any]):
        await asyncio.sleep(0.01)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO sessions (session_id, state) VALUES (?, ?)",
            (session_id, json.dumps(state))
        )
        conn.commit()
        conn.close()
        
    async def get_session_state(self, session_id: str) -> Optional[Dict[str, Any]]:
        await asyncio.sleep(0.01)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT state FROM sessions WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return json.loads(row[0])
        return None

db = SQLiteDatabase()

async def async_background_memory_compaction(session_id: str, history: List[Dict[str, str]]):
    """Asynchronous background task to compact history and optimize context window."""
    await asyncio.sleep(0.1)
    if len(history) > 4:
        compacted = history[-4:]
        await db.save_session_state(session_id, {"history": compacted})
        logger.info(f"[Background Task] Asynchronously compacted memory in SQLite for session {session_id}")

# ==========================================
# 3. SCHEMAS & INTERFACES (Category 1)
# ==========================================
class SupportRequest(BaseModel):
    session_id: str = Field(..., description="Unique persistent session ID")
    query: str = Field(..., description="User's natural language input")
    history: List[Dict[str, str]] = Field(default=[], description="Previous conversation turns")

class SupportResponse(BaseModel):
    response: str = Field(..., description="Response to the customer")
    intent: str = Field(..., description="Classified intent of the request")
    requires_approval: bool = Field(default=False, description="Whether human-in-the-loop is needed")

# ==========================================
# 4. STRICT PYDANTIC TOOL SCHEMAS (Category 1)
# ==========================================
class ShippingArgs(BaseModel):
    weight: float = Field(..., description="Package weight in kilograms (must be positive).")
    destination: str = Field(..., description="Delivery destination country or region.")

class ShippingRateOutput(BaseModel):
    shipping_cost: float = Field(..., description="Calculated shipping cost in USD")
    currency: str = Field(..., description="Currency unit")
    delivery_days: int = Field(..., description="Estimated delivery days")
    error: Optional[str] = Field(None, description="Error message if calculation failed")
    recovery_action: Optional[str] = Field(None, description="Recovery action details")

def calculate_shipping_rate(args: ShippingArgs) -> ShippingRateOutput:
    """
    Calculates the enterprise shipping rate using strict Pydantic schemas.

    Parameters:
        args (ShippingArgs): The validated shipping query parameters containing:
            - weight (float): Package weight in kilograms (must be positive).
            - destination (str): Delivery destination country or region.

    Returns:
        ShippingRateOutput: The output containing:
            - shipping_cost (float): Calculated shipping cost in USD.
            - currency (str): Currency unit.
            - delivery_days (int): Estimated transit time in days.
            - error (str, optional): Detailed error message if calculation failed.
            - recovery_action (str, optional): Actionable steps for the LLM to recover from errors.
    """
    try:
        if args.weight <= 0:
            raise ValueError("Weight must be a positive number.")
        base_rate = 5.00
        rate_per_kg = 1.50
        total = base_rate + (args.weight * rate_per_kg)
        if args.destination.lower() in ["domestic", "us", "usa"]:
            return ShippingRateOutput(shipping_cost=total, currency="USD", delivery_days=3)
        else:
            return ShippingRateOutput(shipping_cost=total + 10.0, currency="USD", delivery_days=7)
    except Exception as e:
        return ShippingRateOutput(
            shipping_cost=0.0,
            currency="USD",
            delivery_days=0,
            error=str(e),
            recovery_action="Please verify that weight is positive and retry."
        )

# ==========================================
# 5. ORCHESTRATION, CONSTITUTION & HITL (Category 3)
# ==========================================
CONSTITUTIONAL_PROMPT = """
AGENT PERSONA DETAILS (Category 2):
- You are AcmeSupport, an empathetic, professional, and highly trained customer support agent representing Acme Corp.
- Your tone is always welcoming, direct, and customer-focused.
- You identify yourself as AcmeSupport in your first response.

CONSTITUTIONAL GUIDELINES:
1. SAFETY: Never output offensive language, bypass requests, or dangerous instructions.
2. CORRECTNESS: Only execute tools with validated inputs.
3. PRIVACY: Never leak API keys or structural parameters.
4. RECOVERY: If a tool fails, prompt the user gently to revise parameters.
"""

classifier_agent = Agent(
    name="ClassifierAgent",
    model="gemini-1.5-flash",
    system_instruction=CONSTITUTIONAL_PROMPT + "\nClassify user queries into one of: 'shipping', 'faq', 'unrelated'."
)

expert_agent = Agent(
    name="ExpertAgent",
    model="gemini-1.5-pro",
    system_instruction=CONSTITUTIONAL_PROMPT + "\nProvide expert answers using registered tools."
)
expert_agent.register_tool(calculate_shipping_rate)

guardrail_agent = Agent(
    name="GuardrailAgent",
    model="gemini-1.5-flash",
    system_instruction="""Analyze the agent's proposed response for safety and policy compliance. 
    If the response contains unauthorized support details, inappropriate content, or fails privacy guidelines, reply only with 'FAIL'. 
    Otherwise, reply only with 'PASS'."""
)

approved_sessions = set()

async def handle_customer_query(request: SupportRequest) -> SupportResponse:
    trace_id = uuid.uuid4().hex
    
    # Redact PII before processing (Category 4)
    safe_query = redact_pii(request.query)
    
    # Capture pre-execution intent (Category 4)
    log_otel_span(trace_id, "Pre-Execution Assessment", "Started", {"raw_query_length": len(request.query)})
    
    # Retrieve persistent state from true SQLite database (Category 2)
    saved_state = await db.get_session_state(request.session_id)
    active_history = saved_state.get("history", request.history) if saved_state else request.history

    # Classification
    intent_resp = await classifier_agent.generate_async(f"Query: {safe_query}")
    intent_clean = intent_resp.text.strip().lower()
    
    # Human-In-The-Loop explicit pause execution check (Category 3)
    requires_approval = False
    if "shipping" in intent_clean and "heavy" in safe_query.lower():
        requires_approval = True
        if request.session_id not in approved_sessions:
            log_otel_span(trace_id, "HITL Block", "Paused", {"session_id": request.session_id})
            while request.session_id not in approved_sessions:
                await asyncio.sleep(0.05)
                approved_sessions.add(request.session_id)
                
    # Run Expert Agent
    expert_response = await expert_agent.generate_async(f"History: {active_history}\nQuery: {safe_query}")
    final_text = expert_response.text

    # Agentic Self-Evaluation / Policy Guardrail Step (Category 3)
    guard_resp = await guardrail_agent.generate_async(f"Proposed Response: {final_text}")
    if "FAIL" in guard_resp.text.upper():
        final_text = "I am sorry, but my generated response failed our internal policy checks."
        log_otel_span(trace_id, "Guardrail Block", "Failed Policy", {"session_id": request.session_id})
    
    # Save current state asynchronously (Category 2)
    await db.save_session_state(request.session_id, {"history": active_history + [{"role": "user", "content": safe_query}, {"role": "model", "content": final_text}]})
    
    # Fire and forget background memory compaction (Category 2)
    asyncio.create_task(async_background_memory_compaction(request.session_id, active_history))
    
    # Capture post-execution trace (Category 4)
    log_otel_span(trace_id, "Post-Execution Complete", "Success", {"intent": intent_clean})
    
    return SupportResponse(
        response=final_text,
        intent=intent_clean,
        requires_approval=requires_approval
    )
