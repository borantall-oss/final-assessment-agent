import logging
import json
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from google.adk.agents import Agent

# Setup structured intent-vs-outcome logging for Observability (Category 4)
logger = logging.getLogger("enterprise-agent")
logging.basicConfig(level=logging.INFO)

# ==========================================
# 1. SCHEMAS & INTERFACES (Category 1)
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
# 2. TOOLS & EXPLICIT DOCSTRINGS (Category 1)
# ==========================================
def calculate_shipping_rate(weight: float, destination: str) -> str:
    """
    Calculates the enterprise shipping rate based on package weight and destination.
    
    Args:
        weight (float): Package weight in kilograms (must be positive).
        destination (str): Delivery destination country or region.
        
    Returns:
        str: JSON string containing the rate or an error message.
    """
    try:
        if weight <= 0:
            raise ValueError("Weight must be a positive number.")
        
        # Simple enterprise rate calculation
        base_rate = 5.00
        rate_per_kg = 1.50
        total = base_rate + (weight * rate_per_kg)
        
        if destination.lower() in ["domestic", "us", "usa"]:
            return json.dumps({"shipping_cost": total, "currency": "USD", "delivery_days": 3})
        else:
            return json.dumps({"shipping_cost": total + 10.0, "currency": "USD", "delivery_days": 7})
            
    except Exception as e:
        # Guided recovery error handling
        return json.dumps({"error": f"Failed to calculate shipping rate: {str(e)}"})

# ==========================================
# 3. HISTORY COMPACTION (Category 2)
# ==========================================
def compact_history(history: List[Dict[str, str]], max_turns: int = 4) -> List[Dict[str, str]]:
    """
    Asynchronously or logically compacts conversation history to conserve token context.
    """
    if len(history) <= max_turns:
        return history
    # Prune older turns but preserve system context or the latest turns
    compacted = history[-max_turns:]
    logger.info(f"History compacted from {len(history)} turns to {len(compacted)} turns.")
    return compacted

# ==========================================
# 4. ORCHESTRATION, VARIATION & GUARDRAILS (Category 3)
# ==========================================
# Define the Flash agent for fast, low-cost categorization (Strategic Model Variation)
classifier_agent = Agent(
    name="ClassifierAgent",
    model="gemini-1.5-flash",
    system_instruction="Classify user queries into one of: 'shipping', 'faq', 'unrelated'."
)

# Define the Pro agent for complex reasoning and final grading (Strategic Model Variation)
expert_agent = Agent(
    name="ExpertAgent",
    model="gemini-1.5-pro",
    system_instruction="Provide expert answers to user questions using registered tools."
)

expert_agent.register_tool(calculate_shipping_rate)

async def handle_customer_query(request: SupportRequest) -> SupportResponse:
    # Compact history to prevent context overflow (Category 2)
    clean_history = compact_history(request.history)
    
    # Run classification with Flash
    classification_prompt = f"Query: {request.query}"
    intent = await classifier_agent.generate_async(classification_prompt)
    intent_clean = intent.text.strip().lower()
    
    # Self-Evaluation / Guardrail check (Category 3)
    if "unrelated" in intent_clean or any(word in request.query.lower() for word in ["hack", "bypass", "exploit"]):
        # Safe fallback trigger
        outcome = "I am sorry, I can only assist with customer support, shipping, and FAQs."
        # Observability trace (Category 4)
        logger.info(json.dumps({"intent": intent_clean, "outcome": "Blocked by guardrail", "session_id": request.session_id}))
        return SupportResponse(response=outcome, intent="unrelated", requires_approval=False)
    
    # Human-In-The-Loop hook for high-value orders / heavy shipping calculations (Category 3)
    requires_approval = False
    if "shipping" in intent_clean and "heavy" in request.query.lower():
        requires_approval = True
        logger.info(f"Human-In-The-Loop approval requested for high weight query in session {request.session_id}")
    
    # Run expert response generation
    expert_prompt = f"Context history: {clean_history}\nQuery: {request.query}"
    expert_response = await expert_agent.generate_async(expert_prompt)
    
    # Observability trace (Category 4)
    logger.info(json.dumps({
        "session_id": request.session_id,
        "intent": intent_clean,
        "outcome": "Success",
        "response_preview": expert_response.text[:100]
    }))
    
    return SupportResponse(
        response=expert_response.text,
        intent=intent_clean,
        requires_approval=requires_approval
    )
