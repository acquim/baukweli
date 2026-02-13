# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Development Commands

### Backend (Python/FastAPI)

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

### Mobile App (React Native/Expo)

```bash
cd mobile

# Install dependencies
npm install --legacy-peer-deps

# Start Expo development server
npx expo start

# Run on Android
npx expo start --android

# Run on iOS (macOS only)
npx expo start --ios

# Type check
npx tsc --noEmit
```

## Architecture

HMI System is a Property Maintenance Interface with a Python backend and React Native mobile app for field inspectors.

### Project Structure

```
├── src/                        # Backend (FastAPI)
│   ├── main.py                 # Application entry point
│   ├── config.py               # Pydantic settings (env vars)
│   ├── api/v1/
│   │   ├── router.py           # API router aggregator
│   │   ├── endpoints/          # Route handlers
│   │   │   ├── health.py
│   │   │   ├── ingest.py
│   │   │   ├── tickets.py
│   │   │   ├── buildings.py    # Building list, detail, heatmap
│   │   │   ├── inspections.py  # CRUD with multipart upload
│   │   │   └── briefing.py     # Morning briefing priorities
│   │   └── schemas/            # Pydantic models
│   ├── core/
│   │   ├── database.py         # SQLAlchemy async engine
│   │   └── dependencies.py     # FastAPI DI
│   ├── models/                 # SQLAlchemy ORM models
│   ├── services/
│   │   ├── csv_handler/        # CSV parsing with ERP auto-detection
│   │   ├── nlp/                # Category normalization & PII redaction
│   │   ├── ghost_detector/     # Recurring ticket detection
│   │   ├── file_upload/        # Photo upload handling
│   │   └── ingestion/          # Pipeline orchestration
│   └── utils/
│
├── mobile/                     # Mobile App (React Native/Expo)
│   ├── app/                    # Expo Router screens
│   │   ├── _layout.tsx         # Root layout with providers
│   │   ├── (tabs)/             # Tab navigation
│   │   │   ├── briefing.tsx    # Morning briefing
│   │   │   ├── buildings.tsx   # Building list
│   │   │   └── sync.tsx        # Sync status
│   │   ├── building/[id].tsx   # Heatmap view
│   │   ├── ticket/[id].tsx     # Ticket detail
│   │   └── inspection/[ticketId].tsx  # Survey form
│   └── src/
│       ├── components/
│       │   ├── briefing/       # PriorityCard
│       │   ├── heatmap/        # BuildingSchematic (SVG)
│       │   └── survey/         # SurveyEngine, field components
│       ├── services/
│       │   ├── api/client.ts   # API client with offline detection
│       │   ├── database/       # SQLite schema
│       │   └── sync/           # Background sync manager
│       ├── store/              # Zustand + MMKV persistence
│       ├── constants/surveyManifests/  # Category-specific forms
│       └── types/
│
├── alembic/                    # Database migrations
└── tests/                      # Backend tests (101 tests)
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

5. **Priority Scoring** (Mobile Briefing):
   ```
   Score = (Severity × 0.5) + (Recurrence × 0.3) + (Human Flag × 0.2)
   ```

6. **Offline-First Mobile**: SQLite local storage with sync queue, exponential backoff retry.

7. **Logic-Gated Surveys**: Category-specific inspection forms loaded from JSON manifests.

### Database Schema

- **buildings**: Property registry with erp_id, floor_count, units_per_floor
- **tickets**: Normalized tickets with ghost detection flags, human_flagged
- **raw_tickets**: Immutable original data for audit trail
- **inspections**: Follow-up data with inspector_id, metadata (JSONB), photo_urls, notes

### API Endpoints

**Ingestion:**
- `POST /api/v1/ingest/csv` - Upload CSV file
- `POST /api/v1/ingest/api` - JSON ticket submission

**Tickets:**
- `GET /api/v1/tickets` - Query tickets with filters
- `GET /api/v1/tickets/{id}` - Get ticket details
- `PATCH /api/v1/tickets/{id}/status` - Update ticket status

**Buildings:**
- `GET /api/v1/buildings` - List buildings (paginated)
- `GET /api/v1/buildings/{id}` - Building detail
- `GET /api/v1/buildings/{id}/heatmap` - Unit risk data for heatmap

**Inspections:**
- `POST /api/v1/inspections` - Create with multipart photo upload
- `POST /api/v1/inspections/json` - Create without photos
- `GET /api/v1/inspections/{id}` - Inspection detail
- `GET /api/v1/inspections/ticket/{ticket_id}` - List by ticket
- `POST /api/v1/inspections/{id}/photos` - Add photos

**Briefing:**
- `GET /api/v1/briefing/{building_id}/priorities` - Top N priority tickets
- `PATCH /api/v1/briefing/{building_id}/tickets/{ticket_id}/flag` - Toggle human flag

**Health:**
- `GET /api/v1/health` - Health check
