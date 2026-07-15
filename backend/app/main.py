from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .agent import chat, generate_follow_up_suggestions, generate_outcome_draft, summarize_topics
from .database import Base, engine, get_db
from .models import Interaction
from .schemas import ChatRequest, FollowUpRequest, FollowUpResponse, InteractionInput, InteractionOut, OutcomeRequest, OutcomeResponse, SummaryRequest

app = FastAPI(title="HCP Interaction CRM")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def create_tables(): Base.metadata.create_all(bind=engine)

@app.get("/api/interactions", response_model=list[InteractionOut])
def list_interactions(db: Session = Depends(get_db)):
    return db.query(Interaction).order_by(Interaction.created_at.desc()).all()

@app.post("/api/interactions", response_model=InteractionOut, status_code=201)
def create_interaction(payload: InteractionInput, db: Session = Depends(get_db)):
    record = Interaction(**payload.model_dump()); db.add(record); db.commit(); db.refresh(record); return record

@app.patch("/api/interactions/{interaction_id}", response_model=InteractionOut)
def update_interaction(interaction_id: int, payload: InteractionInput, db: Session = Depends(get_db)):
    record = db.get(Interaction, interaction_id)
    if not record: raise HTTPException(404, "Interaction not found")
    for key, value in payload.model_dump().items(): setattr(record, key, value)
    db.commit(); db.refresh(record); return record

@app.post("/api/chat")
def ai_chat(payload: ChatRequest, db: Session = Depends(get_db)):
    reply, changed_interaction_id = chat(payload.message, payload.interaction_id)
    interaction = db.get(Interaction, changed_interaction_id) if changed_interaction_id else None
    return {"reply": reply, "interaction": InteractionOut.model_validate(interaction).model_dump(mode="json") if interaction else None}


@app.post("/api/summarize")
def summarize_voice_note(payload: SummaryRequest):
    return {"summary": summarize_topics(payload.topics)}


@app.post("/api/follow-up-suggestions", response_model=FollowUpResponse)
def follow_up_suggestions(payload: FollowUpRequest):
    """Return default suggestions for a blank form, or AI-tailored next steps."""
    mode, suggestions = generate_follow_up_suggestions(payload.model_dump(mode="json"))
    return FollowUpResponse(mode=mode, suggestions=suggestions)


@app.post("/api/outcome-draft", response_model=OutcomeResponse)
def outcome_draft(payload: OutcomeRequest):
    return OutcomeResponse(outcome=generate_outcome_draft(payload.model_dump()))
