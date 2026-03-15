# Adaptive Learning API

A production-grade personalized adaptive learning system that generates aptitude MCQ quizzes tailored to each student's performance. The system maintains student confidence and consistency by dynamically adjusting question difficulty based on individual learning patterns.

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                         FastAPI Application                       │
│  ┌──────────┐  ┌──────────┐  ┌────────────┐  ┌──────────────┐  │
│  │  Users    │  │  Quiz    │  │ Assessment │  │    Admin     │  │
│  │  Endpoint │  │  Endpoint│  │  Endpoint  │  │   Endpoint   │  │
│  └────┬─────┘  └────┬─────┘  └─────┬──────┘  └──────┬───────┘  │
│       │              │              │                 │          │
│  ┌────▼──────────────▼──────────────▼─────────────────▼───────┐ │
│  │                    Service Layer                             │ │
│  │  QuizService · ScoringService · ContextService              │ │
│  │  PersonalizationService · SimilarityService · LLMService    │ │
│  └────────────────────────┬───────────────────────────────────┘ │
│                           │                                      │
│  ┌────────────────────────▼───────────────────────────────────┐ │
│  │              LLM / Agentic Layer (LangGraph)                │ │
│  │  Primary LLM → Fallback LLM → Rule Engine → Cache → Default│ │
│  └────────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬───────────────────────────────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
    ┌─────▼─────┐     ┌───────▼──────┐     ┌───────▼──────┐
    │ PostgreSQL │     │    Redis     │     │   Celery     │
    │ + pgvector │     │  (cache)     │     │  (workers)   │
    └───────────┘     └──────────────┘     └──────────────┘
```

## Core Concepts

- **Question Bank** — Rigid dataset of aptitude questions with default difficulty levels. Updated only through manual PRs.
- **Personalized Question Bank** — Per-user difficulty mapping that overrides default levels. Auto-updated every 3 quizzes.
- **Context Dataset** — Tracks per-user, per-topic performance history used by the LLM to make decisions.
- **Adaptive Engine** — LLM-powered (with 5-level fallback chain) that decides quiz composition targeting the Zone of Proximal Development (60–70% success rate).

## Tech Stack

| Component | Technology |
|-----------|-----------|
| API Framework | FastAPI (async) |
| Database | PostgreSQL 16 + pgvector |
| ORM | SQLAlchemy 2.0 (async) |
| Migrations | Alembic |
| Cache | Redis |
| Task Queue | Celery |
| LLM | Anthropic Claude via LangChain |
| Embeddings | Local numerical vectors (no API needed) |
| Similarity | pgvector cosine distance |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Anthropic API key

### 1. Clone & Configure

```bash
git clone <repo-url>
cd AdaptiveLearningAPI
cp .env.example .env
# Edit .env with your API keys
```

### 2. Start Infrastructure

```bash
docker-compose up -d db redis
```

### 3. Install & Run

```bash
pip install -e ".[dev]"
alembic upgrade head
python -m scripts.seed_question_bank
uvicorn app.main:app --reload
```

### 4. Or Run Everything with Docker

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000`.
Interactive docs at `http://localhost:8000/docs`.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/users/` | Register a new user |
| `GET` | `/api/v1/users/{id}` | Get user details |
| `GET` | `/api/v1/users/{id}/profile` | Full profile with topic strengths |
| `GET` | `/api/v1/users/{id}/history` | Quiz attempt history |
| `POST` | `/api/v1/assessment/start` | Start pre-assessment (new users) |
| `POST` | `/api/v1/assessment/submit` | Submit pre-assessment answers |
| `POST` | `/api/v1/quiz/generate` | Generate a personalized quiz |
| `POST` | `/api/v1/quiz/submit` | Submit quiz answers |
| `POST` | `/api/v1/admin/topics` | Create a topic |
| `GET` | `/api/v1/admin/topics` | List all topics |
| `POST` | `/api/v1/admin/questions` | Add a question |
| `GET` | `/api/v1/admin/questions` | List questions (filterable) |
| `GET` | `/api/v1/health` | Health check |

## User Flow

### New User Onboarding

1. `POST /users/` — Register
2. `POST /assessment/start` — Get pre-assessment quiz (×3)
3. `POST /assessment/submit` — Submit answers (×3)
4. After 3rd submission: IQ computed → embedding generated → cosine similarity finds closest existing user → personalized bank cloned → user onboarded

### Regular Quiz Cycle

1. `POST /quiz/generate` — LLM analyzes user context and decides question composition
2. `POST /quiz/submit` — Answers graded, context updated, personalization refreshed every 3 quizzes

## Fallback Chain

The system never fails to deliver a quiz, even if the LLM is down:

1. **Primary LLM** (GPT-4o) — Full agentic reasoning
2. **Fallback LLM** (GPT-4o-mini) — Simpler, faster
3. **Rule-based engine** — Deterministic algorithm based on performance data
4. **Cached composition** — Last successful quiz template for this user
5. **Default balanced** — Equal easy/medium/hard distribution

## Running Tests

```bash
pytest -v
pytest --cov=app --cov-report=html
```

## Project Structure

```
├── app/
│   ├── api/v1/          # FastAPI route handlers
│   ├── models/          # SQLAlchemy ORM models
│   ├── schemas/         # Pydantic request/response models
│   ├── services/        # Business logic layer
│   ├── agents/          # LLM agentic layer (LangGraph)
│   ├── tasks/           # Celery async tasks
│   └── utils/           # Helpers (embeddings, fallbacks, difficulty)
├── alembic/             # Database migrations
├── tests/               # Unit + integration tests
├── scripts/             # Seed scripts
├── .github/workflows/   # CI/CD pipelines
└── docker-compose.yml   # Full infrastructure
```

## Environment Variables

See `.env.example` for all configuration options. Key variables:

- `DATABASE_URL` — PostgreSQL connection string
- `REDIS_URL` — Redis connection string
- `ANTHROPIC_API_KEY` — Required for LLM-powered quiz generation
- `PERSONALIZATION_UPDATE_INTERVAL` — How often to refresh personalized levels (default: 3 quizzes)

## License

MIT
