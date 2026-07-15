# HCP Interaction CRM

An AI-assisted CRM for life-science field representatives to capture, review, and follow up on healthcare-professional (HCP) interactions. A representative can use the structured form or describe an interaction in the chat assistant; both routes store information in the same PostgreSQL database.

## What the application does

- Logs HCP meetings, calls, and emails with discussion topics, materials, samples, sentiment, outcomes, and next steps.
- Lets a representative update an existing interaction.
- Answers date-based history questions such as “What interactions did I have today?” with the HCP names and a factual summary.
- Drafts an outcome when the representative has recorded interaction facts but has not entered one.
- Provides compliant follow-up suggestions that are tailored to the entered context when AI is configured, with safe defaults otherwise.

## Architecture

```text
┌─────────────────────────────────────────────────────────────────┐
│ React + Vite frontend                                             │
│ Form, chat panel, Redux Toolkit state, outcome and follow-up UI   │
└───────────────────────┬─────────────────────────────────────────┘
                        │ HTTP requests under /api
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│ FastAPI backend                                                   │
│ REST endpoints, request validation, LangGraph integration        │
└───────────┬───────────────────────────┬─────────────────────────┘
            │                           │
            ▼                           ▼
┌────────────────────────────┐   ┌────────────────────────────────┐
│ PostgreSQL                  │   │ LangGraph + Groq LLM           │
│ SQLAlchemy Interaction ORM  │   │ intent selection and AI drafts │
└────────────────────────────┘   └────────────────────────────────┘
```

### Frontend

`frontend/` is a React 18 application built with Vite. Redux Toolkit holds the interaction form state so the form and chat panel can share the currently selected record. The interface calls FastAPI for saving records, chatting with the agent, summarising notes, drafting outcomes, and requesting follow-up suggestions. Vite proxies `/api` requests to the backend during local development.

### Backend

`backend/app/main.py` exposes the REST API. Pydantic schemas validate inbound and outbound data, and SQLAlchemy maps the `Interaction` model to the `interactions` table. The backend also owns the AI integration:

- `agent.py` builds a LangGraph state graph with an assistant node and a `ToolNode`.
- The Groq chat model selects an appropriate tool from the user’s request.
- The selected tool reads or writes through a short-lived SQLAlchemy database session.
- The result returns to the model, which produces the final conversational answer.

If `GROQ_API_KEY` is absent, normal form saving still works. AI outcome drafting and tailored suggestions safely fall back to an empty draft or predefined suggestions, and chat returns setup guidance.

### Data model

Each `Interaction` stores an HCP name, interaction type, date/time, attendees, topics, materials, samples, sentiment, outcomes, follow-up actions, and a creation timestamp. The database schema is created when FastAPI starts.

## The five LangGraph AI tools / workflows

These are the five primary user-facing AI workflows required by the CRM. They are deliberately restricted to the facts entered by the representative, avoiding invented clinical claims, agreements, or HCP decisions.

| # | Tool / workflow | Purpose | Example request or trigger |
| --- | --- | --- | --- |
| 1 | **Add interaction data** (`log_interaction`) | Creates a new HCP interaction from chat-provided details, including HCP name, topics, date/time, sentiment, materials, outcomes, and follow-up. | “Log a meeting with Dr. Rao today; we discussed efficacy and shared a brochure.” |
| 2 | **Edit interaction data** (`edit_interaction`) | Changes a named field on the current existing interaction when the user explicitly asks to edit, update, change, modify, correct, or replace it. | “Update the sentiment for this interaction to Positive.” |
| 3 | **Today’s interactions** (`get_interactions_for_date`) | Retrieves all records for a requested date, including today, and returns every HCP name with a factual short summary. | “What interactions did I have today?” |
| 4 | **Automatic outcome completion** (`generate_outcome_draft`) | Drafts a short, factual outcome when the Outcomes field is blank but there is enough entered context. The representative can edit the draft before saving. | Enter topics, materials, or sentiment without an outcome. |
| 5 | **AI follow-up suggestions** (`suggest_follow_ups` / `generate_follow_up_suggestions`) | Suggests three concise next actions based on the interaction context. The user can add a suggestion to Follow-up Actions. | “What should I do next?” or pausing after entering form details. |

The LangGraph agent also includes supporting capabilities for HCP lookup, approved-material recommendations, and scheduling a dated follow-up. They support the main workflows but are not counted as part of the five required tools above.

## API surface

| Endpoint | Method | Responsibility |
| --- | --- | --- |
| `/api/interactions` | `GET` | List saved interactions, newest first. |
| `/api/interactions` | `POST` | Create an interaction from the form. |
| `/api/interactions/{interaction_id}` | `PATCH` | Replace the supplied fields on an existing interaction. |
| `/api/chat` | `POST` | Send a natural-language request to the LangGraph assistant. |
| `/api/summarize` | `POST` | Create a concise, factual summary of entered notes. |
| `/api/outcome-draft` | `POST` | Produce an AI outcome draft when sufficient context exists. |
| `/api/follow-up-suggestions` | `POST` | Return default or AI-tailored follow-up suggestions. |

## Project layout

```text
.
├── frontend/
│   ├── src/main.jsx       # Form, chat interface, and API calls
│   ├── src/store.js       # Redux interaction state
│   └── src/styles.css     # UI styling
├── backend/
│   ├── app/agent.py       # LangGraph graph, tools, and AI helpers
│   ├── app/main.py        # FastAPI routes
│   ├── app/models.py      # SQLAlchemy Interaction model
│   ├── app/schemas.py     # Pydantic API contracts
│   ├── app/database.py    # Engine and session lifecycle
│   └── app/config.py      # Environment-based settings
├── docker-compose.yml     # Local PostgreSQL service
└── README.md
```

## Run locally

Prerequisites: Python 3.10+, Node.js 18+, Docker, and optionally a Groq API key for AI features.

1. Create `backend/.env` and add your key:

   ```env
   GROQ_API_KEY=your_key_here
   # Optional; this is the default model
   GROQ_MODEL=qwen/qwen3.6-27b
   ```

2. Start PostgreSQL:

   ```bash
   docker compose up -d db
   ```

3. Start the backend:

   ```bash
   cd backend
   python -m venv .venv
   .venv\\Scripts\\activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```

4. In a second terminal, start the frontend:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Open the Vite URL, normally `http://localhost:5173`.

## Privacy and responsible use

Only enter information that your organisation is authorised to record. The AI is designed to use supplied CRM facts only; representatives should review generated outcomes and suggested follow-ups before saving or acting on them.
