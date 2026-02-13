# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Development Commands

```bash
# Install dependencies
pip install -e ".[dev]"

# Download spaCy German model (required)
python -m spacy download de_core_news_sm

# Start PostgreSQL database
docker-compose up -d db

# Run database migrations
alembic upgrade head

# Start development server
uvicorn src.main:app --reload --port 8000

# Or use docker-compose for full stack
docker-compose up -d

# Run all tests
pytest tests/ -v

# Run unit tests only
pytest tests/unit/ -v

# Run integration tests only
pytest tests/integration/ -v

# Run tests with coverage
pytest tests/ -v --cov=src --cov-report=html
```

## Architecture

HMI System is a Property Maintenance Interface backend that processes German ERP exports (Immoware24, Haufe) for property management.

### Project Structure
```
src/
├── main.py                 # FastAPI application entry point
├── config.py               # Pydantic settings (env vars)
├── api/v1/                 # REST API layer
│   ├── router.py           # API router aggregator
│   ├── endpoints/          # Route handlers (ingest, tickets, health)
│   └── schemas/            # Pydantic request/response models
├── core/
│   ├── database.py         # SQLAlchemy async engine & session
│   └── dependencies.py     # FastAPI DI (DbSession type alias)
├── models/                 # SQLAlchemy ORM models
│   ├── building.py         # Property/building entity
│   ├── ticket.py           # Maintenance ticket entity
│   ├── raw_ticket.py       # Immutable raw data storage
│   └── inspection.py       # Follow-up inspection entity
├── services/               # Business logic layer
│   ├── csv_handler/        # CSV parsing with ERP auto-detection
│   ├── nlp/                # Category normalization & PII redaction
│   ├── ghost_detector/     # Recurring ticket detection
│   └── ingestion/          # Pipeline orchestration
└── utils/                  # Helpers (hashing, date parsing)
```

### Key Patterns

1. **ERP Schema Auto-Detection**: `schema_detector.py` identifies Immoware24 vs Haufe from CSV header signatures and auto-detects encoding/delimiter.

2. **NLP Category Normalization**: `normalizer.py` uses German keyword weights with substring matching for compound words (e.g., "Schimmelbildung" matches "schimmel"). Priority-based conflict resolution (LEGAL_MOLD > MEP_PLUMBING).

3. **Ghost Ticket Detection**: `detector.py` identifies recurring issues using:
   - Same building (and unit if specified)
   - Related categories (e.g., mold + plumbing)
   - 90-day rolling window
   - spaCy text similarity > 0.85

4. **PII Redaction**: `pii_redactor.py` uses spaCy German NER for names + regex for German phone/email patterns.

### Database Schema

- **buildings**: Property registry with erp_id (unique)
- **tickets**: Normalized maintenance tickets with ghost detection flags
- **raw_tickets**: Immutable original data for audit trail
- **inspections**: Follow-up inspection data (JSONB metadata)

### API Endpoints

- `POST /api/v1/ingest/csv` - Upload CSV file
- `POST /api/v1/ingest/api` - JSON ticket submission
- `GET /api/v1/tickets` - Query tickets with filters
- `GET /api/v1/tickets/{id}` - Get ticket details
- `GET /api/v1/health` - Health check
