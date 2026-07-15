from datetime import date, time
from pydantic import BaseModel, Field


class InteractionInput(BaseModel):
    hcp_name: str = Field(min_length=2)
    interaction_type: str = "Meeting"
    interaction_date: date
    interaction_time: time | None = None
    attendees: str = ""
    topics: str = ""
    materials: str = ""
    samples: str = ""
    sentiment: str = "Neutral"
    outcomes: str = ""
    follow_up: str = ""


class InteractionOut(InteractionInput):
    id: int
    class Config:
        from_attributes = True


class ChatRequest(BaseModel):
    message: str = Field(min_length=2)
    interaction_id: int | None = None


class SummaryRequest(BaseModel):
    topics: str = Field(min_length=2)


class FollowUpRequest(BaseModel):
    hcp_name: str = ""
    interaction_type: str = ""
    interaction_date: date | None = None
    interaction_time: time | None = None
    attendees: str = ""
    topics: str = ""
    materials: str = ""
    samples: str = ""
    sentiment: str = ""
    outcomes: str = ""
    follow_up: str = ""
    interaction_id: int | None = None


class FollowUpResponse(BaseModel):
    mode: str
    suggestions: list[str]


class OutcomeRequest(BaseModel):
    hcp_name: str = ""
    interaction_type: str = ""
    topics: str = ""
    materials: str = ""
    samples: str = ""
    sentiment: str = ""
    follow_up: str = ""


class OutcomeResponse(BaseModel):
    outcome: str
