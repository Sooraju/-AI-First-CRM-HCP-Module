"""LangGraph orchestration for conversational HCP interaction logging."""
from datetime import date, datetime, time
import re
from typing import Annotated, TypedDict
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from sqlalchemy import select
from .config import settings
from .database import SessionLocal
from .models import Interaction


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


@tool
def log_interaction(
    hcp_name: str,
    topics: str,
    interaction_type: str = "Meeting",
    interaction_date: str = "",
    interaction_time: str = "",
    attendees: str = "",
    sentiment: str = "Neutral",
    outcomes: str = "",
    follow_up: str = "",
    materials: str = "",
    samples: str = "",
) -> str:
    """Log an HCP interaction and populate every detail that the user provides.
    interaction_date must be YYYY-MM-DD and interaction_time must be HH:MM when known.
    Use the current date only when the user did not specify a date."""
    parsed_date = date.fromisoformat(interaction_date) if interaction_date else date.today()
    parsed_time = time.fromisoformat(interaction_time) if interaction_time else None
    with SessionLocal() as db:
        interaction = Interaction(
            hcp_name=hcp_name, interaction_type=interaction_type, interaction_date=parsed_date,
            interaction_time=parsed_time, attendees=attendees, topics=topics, sentiment=sentiment,
            outcomes=outcomes, follow_up=follow_up, materials=materials, samples=samples,
        )
        db.add(interaction); db.commit(); db.refresh(interaction)
        return f"Interaction #{interaction.id} logged for {hcp_name}."


@tool
def edit_interaction(interaction_id: int, field: str, value: str) -> str:
    """Edit any field on an existing interaction.
    Use these exact field names: hcp_name, interaction_type, interaction_date, interaction_time,
    attendees, topics, materials, samples, sentiment, outcomes, follow_up.
    Dates must be YYYY-MM-DD; times must be HH:MM."""
    allowed = {"hcp_name", "interaction_type", "interaction_date", "interaction_time", "attendees", "topics", "sentiment", "outcomes", "follow_up", "materials", "samples"}
    if field not in allowed:
        return f"Field must be one of: {', '.join(sorted(allowed))}."
    with SessionLocal() as db:
        record = db.get(Interaction, interaction_id)
        if not record: return "Interaction not found."
        if field == "interaction_date":
            value = date.fromisoformat(value)
        elif field == "interaction_time":
            value = time.fromisoformat(value)
        setattr(record, field, value); db.commit()
        return f"Interaction #{interaction_id} updated: {field}."


@tool
def search_hcp(query: str) -> str:
    """Search previously logged HCPs by a part of their name."""
    with SessionLocal() as db:
        names = db.scalars(select(Interaction.hcp_name).where(Interaction.hcp_name.ilike(f"%{query}%")).distinct()).all()
        return ", ".join(names) if names else "No matching HCPs found."


@tool
def recommend_materials(topic: str) -> str:
    """Recommend approved educational materials that match a medical discussion topic."""
    library = {"efficacy": "Product efficacy evidence dossier", "safety": "Safety profile and prescribing-information guide", "access": "Patient access and reimbursement guide"}
    term = next((key for key in library if key in topic.lower()), None)
    return library.get(term, "Core product brochure and clinical evidence summary")


@tool
def schedule_follow_up(interaction_id: int, action: str, due_date: str) -> str:
    """Add a dated sales follow-up action to an interaction. due_date must be YYYY-MM-DD."""
    with SessionLocal() as db:
        record = db.get(Interaction, interaction_id)
        if not record: return "Interaction not found."
        record.follow_up = f"{action} (due {due_date})"; db.commit()
        return f"Follow-up scheduled for interaction #{interaction_id}: {record.follow_up}"


@tool
def suggest_follow_ups(
    hcp_name: str = "",
    interaction_type: str = "",
    topics: str = "",
    materials: str = "",
    samples: str = "",
    sentiment: str = "",
    outcomes: str = "",
    follow_up: str = "",
) -> str:
    """Suggest three concise, compliant next actions tailored to the current HCP interaction.
    Use when the rep asks what to do next or requests follow-up recommendations.
    Pass every interaction detail that is known. It returns stable defaults when no details exist."""
    mode, suggestions = generate_follow_up_suggestions({
        "hcp_name": hcp_name, "interaction_type": interaction_type, "topics": topics,
        "materials": materials, "samples": samples, "sentiment": sentiment,
        "outcomes": outcomes, "follow_up": follow_up,
    })
    label = "Tailored suggestions" if mode == "analyzed" else "Default suggestions"
    return f"{label}: " + " | ".join(suggestions)


@tool
def get_interactions_for_date(interaction_date: str) -> str:
    """Retrieve all HCP interactions logged on a particular date.
    Use YYYY-MM-DD, or DD-MM-YYYY / DD/MM/YYYY. Returns HCP names and factual short summaries."""
    formats = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y")
    try:
        target_date = next(datetime.strptime(interaction_date, fmt).date() for fmt in formats if _matches_date(interaction_date, fmt))
    except StopIteration:
        return "Please provide the date as YYYY-MM-DD or DD-MM-YYYY."
    with SessionLocal() as db:
        records = db.scalars(select(Interaction).where(Interaction.interaction_date == target_date).order_by(Interaction.interaction_time)).all()
        if not records:
            return f"No interactions were logged on {target_date.isoformat()}."
        entries = []
        for record in records:
            details = [record.interaction_type]
            if record.topics: details.append(f"discussed {record.topics}")
            if record.sentiment: details.append(f"sentiment: {record.sentiment}")
            entries.append(f"HCP: {record.hcp_name} | Summary: {'; '.join(details)}")
        return "\n".join(entries)


def _matches_date(value: str, fmt: str) -> bool:
    try:
        datetime.strptime(value, fmt)
        return True
    except ValueError:
        return False


TOOLS = [log_interaction, edit_interaction, search_hcp, recommend_materials, suggest_follow_ups, schedule_follow_up, get_interactions_for_date]
SYSTEM = """You are an AI assistant for a compliant life-sciences CRM. Help reps log HCP interactions.
When a user gives interaction details or asks to fill the form, call log_interaction immediately and include every detail supplied. Convert dates to YYYY-MM-DD and times to 24-hour HH:MM. If a detail is absent, leave it blank; do not invent clinical facts.
Always treat a user message as a NEW interaction when they say new, another, separate, add a transaction, log a transaction, or describe a different meeting. Call log_interaction for a new interaction, never edit_interaction, even if a current form ID is supplied.
Call edit_interaction only when the user explicitly says to edit, update, change, modify, correct, or replace an existing interaction. You may edit hcp_name, interaction_type, interaction_date, interaction_time, attendees, topics, materials, samples, sentiment, outcomes, or follow_up. Use the current form interaction ID supplied in the message; never claim a field cannot be edited.
When the user asks which HCPs or transactions they had on a date, what happened on a date, or asks for a date-wise report, call get_interactions_for_date and present each HCP name with its short summary. Use suggest_follow_ups when the user asks for recommended next steps; include every known interaction detail. Use tools when the user asks to save, edit, search, recommend material, schedule a follow-up, or query interactions. Be concise."""


def build_agent():
    if not settings.groq_api_key:
        return None
    from langchain_groq import ChatGroq
    llm = ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key, temperature=0).bind_tools(TOOLS)
    def call_model(state: AgentState):
        return {"messages": [llm.invoke([SystemMessage(content=SYSTEM), *state["messages"]])]}
    graph = StateGraph(AgentState)
    graph.add_node("assistant", call_model)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "assistant")
    graph.add_conditional_edges("assistant", tools_condition, {"tools": "tools", END: END})
    graph.add_edge("tools", "assistant")
    return graph.compile()


def chat(message: str, interaction_id: int | None = None) -> tuple[str, int | None]:
    agent = build_agent()
    if not agent:
        return "Add GROQ_API_KEY in backend/.env to enable the LangGraph AI assistant.", None
    explicit_edit = bool(re.search(r"\b(edit|update|change|modify|correct|replace)\b", message, re.IGNORECASE))
    new_interaction = bool(re.search(r"\b(new|another|separate|log|create)\b", message, re.IGNORECASE))
    if interaction_id and explicit_edit and not new_interaction:
        context = f"\nCurrent form interaction ID: {interaction_id}."
    elif new_interaction:
        context = "\nThis is a new interaction. Create a new record; do not edit an existing one."
    else:
        context = ""
    result = agent.invoke({"messages": [HumanMessage(content=message + context)]})
    interaction_id = None
    for item in result["messages"]:
        match = re.search(r"Interaction #(\d+)", str(item.content))
        if match:
            interaction_id = int(match.group(1))
    return result["messages"][-1].content, interaction_id


def summarize_topics(topics: str) -> str:
    """Create a concise, compliant meeting-note summary from the rep's voice-note transcript."""
    if not settings.groq_api_key:
        return "Add GROQ_API_KEY in backend/.env to generate an AI summary."
    from langchain_groq import ChatGroq
    llm = ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key, temperature=0)
    response = llm.invoke([
        SystemMessage(content="Summarize these HCP interaction notes in 2–4 concise bullet points. Preserve only stated facts; do not invent clinical claims or recommendations."),
        HumanMessage(content=topics),
    ])
    return response.content


def generate_follow_up_suggestions(context: dict[str, object]) -> tuple[str, list[str]]:
    """Generate follow-up suggestions from the current interaction context."""
    default_suggestions = [
        "Schedule a follow-up meeting in 2 weeks",
        "Send a post-meeting summary or recap",
        "Capture the next action for the HCP before closing the record",
    ]
    if not settings.groq_api_key:
        return "default", default_suggestions

    fields = [
        str(context.get("hcp_name") or "").strip(),
        str(context.get("interaction_type") or "").strip(),
        str(context.get("topics") or "").strip(),
        str(context.get("materials") or "").strip(),
        str(context.get("samples") or "").strip(),
        str(context.get("sentiment") or "").strip(),
        str(context.get("outcomes") or "").strip(),
        str(context.get("follow_up") or "").strip(),
    ]
    has_details = any(fields)
    if not has_details:
        return "default", default_suggestions

    from langchain_groq import ChatGroq

    llm = ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key, temperature=0)
    prompt = f"""You are helping a sales rep plan the next step for an HCP interaction.
Use only the facts in this interaction context.
Return exactly 3 short follow-up suggestions as plain lines with no numbering and no extra commentary.
Keep each suggestion under 12 words.
Prefer practical next steps based on the discussion, sentiment, materials, and outcomes.

Interaction context:
HCP name: {context.get("hcp_name") or ""}
Interaction type: {context.get("interaction_type") or ""}
Date: {context.get("interaction_date") or ""}
Time: {context.get("interaction_time") or ""}
Attendees: {context.get("attendees") or ""}
Topics: {context.get("topics") or ""}
Materials: {context.get("materials") or ""}
Samples: {context.get("samples") or ""}
Sentiment: {context.get("sentiment") or ""}
Outcomes: {context.get("outcomes") or ""}
Existing follow-up: {context.get("follow_up") or ""}
"""
    response = llm.invoke([SystemMessage(content=prompt)])
    lines = [line.strip(" -*\t") for line in response.content.splitlines() if line.strip()]
    suggestions = [line for line in lines if line][:3]
    return "analyzed", suggestions or default_suggestions


def generate_outcome_draft(context: dict[str, object]) -> str:
    """Draft an outcome solely from entered interaction facts; never invent an agreement."""
    factual_fields = ("topics", "materials", "samples", "sentiment", "follow_up")
    if not any(str(context.get(field) or "").strip() for field in factual_fields):
        return ""
    if not settings.groq_api_key:
        return ""

    from langchain_groq import ChatGroq

    try:
        llm = ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key, temperature=0)
        response = llm.invoke([
            SystemMessage(content="""Draft a clear, human-readable CRM outcome paragraph from the supplied HCP interaction facts.
Use only stated facts. Never imply an agreement, commitment, clinical claim, or HCP decision that is not explicitly given.
If no concrete outcome is stated, describe the completed interaction factually (for example, what was discussed or shared).
Return one short paragraph of one or two sentences. Do not show analysis, reasoning, word counts, labels, markdown, or <think> tags."""),
            HumanMessage(content=f"""HCP: {context.get('hcp_name') or ''}
Interaction type: {context.get('interaction_type') or ''}
Topics: {context.get('topics') or ''}
Materials: {context.get('materials') or ''}
Samples: {context.get('samples') or ''}
Sentiment: {context.get('sentiment') or ''}
Follow-up: {context.get('follow_up') or ''}"""),
        ])
        # Some reasoning-capable models may still emit an internal think block.
        # It must never be shown in a customer-facing CRM field.
        outcome = re.sub(r"<think>.*?</think>", "", response.content, flags=re.IGNORECASE | re.DOTALL)
        outcome = re.sub(r"</?think>", "", outcome, flags=re.IGNORECASE)
        return outcome.strip().strip('"')
    except Exception:
        return ""
