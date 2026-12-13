# ruff: noqa
from __future__ import annotations
from typing import Any, Literal
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.events.event import Event
from google.adk.workflow import Edge
from google.adk.workflow import Workflow
from google.adk.workflow.node import node
from pydantic import BaseModel, Field


# CRITERION 1: Clean tool & structured interface schema
class InquiryCategory(BaseModel):
    category: Literal["support", "unrelated"] = Field(
        description="Determine if the query is a customer support request or unrelated."
    )


# CRITERION 2: Context management node
def save_query(node_input: str):
    """Saves user query in state for downstream nodes."""
    yield Event(data=node_input, state={"user_query": node_input})


categorize_agent = Agent(
    name="categorize",
    model="gemini-1.5-flash",
    instruction="You are an expert classifier. Categorize the user query.",
    output_schema=InquiryCategory,
    output_key="inquiry_category",
)


# CRITERION 3: Orchestration & routing logic
@node
def route_inquiry(ctx: Any, node_input: Any):
    """Routes the workflow based on the classified category."""
    category_data = ctx.state.get("inquiry_category", {})
    category = category_data.get("category", "unrelated")
    query = ctx.state.get("user_query", "")
    yield Event(data=query, route=category)


faq_agent = Agent(
    name="support_faq",
    model="gemini-1.5-flash",
    instruction="""You are an enterprise support representative. Answer based ONLY on the following facts:
    - Business hours: Mon-Fri, 9 AM - 5 PM.
    - Standard response time: Within 24 hours.
    - Contact email: support@toycompany.com
    """,
)


@node
def handle_unrelated(ctx: Any, node_input: Any):
    """Handles unrelated inquiries politely."""
    yield Event(
        data="I can only answer questions related to our business hours, response times, or contact email."
    )


# CRITERION 3: Workflow graph construction
root_agent = Workflow(
    name="customer_support_workflow",
    edges=[
        *Edge.chain("START", save_query, categorize_agent, route_inquiry),
        (route_inquiry, faq_agent, "support"),
        (route_inquiry, handle_unrelated, "unrelated"),
    ],
)

app = App(
    name="final_assessment_agent",
    root_agent=root_agent,
)
