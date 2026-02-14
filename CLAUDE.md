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

# Seed database with test data
python scripts/seed_data.py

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

### Dashboard (React/Vite)

```bash
cd dashboard

# Install dependencies
npm install

# Start dev server (proxies /api to localhost:8000)
npm run dev

# Type check
npx tsc --noEmit

# Run tests
npm test

# Build for production
npm run build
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

HMI System is a Property Maintenance Interface with a Python backend, React management dashboard, and React Native mobile app for field inspectors.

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
│   │   │   ├── briefing.py     # Morning briefing priorities
│   │   │   ├── dashboard.py    # Management dashboard KPIs, map, liability, vendors
│   │   │   └── organization.py # Admin org settings (GET/PATCH)
│   │   └── schemas/            # Pydantic models
│   ├── core/
│   │   ├── database.py         # SQLAlchemy async engine
│   │   └── dependencies.py     # FastAPI DI
│   ├── models/                 # SQLAlchemy ORM models
│   │   ├── building.py         # Building with lat/lng
│   │   ├── ticket.py           # Ticket with vendor_id FK
│   │   ├── inspection.py
│   │   ├── raw_ticket.py
│   │   ├── vendor.py           # Vendor entity
│   │   ├── organization.py     # Organization (multi-tenant)
│   │   ├── user.py             # User with RBAC roles
│   │   └── scim_token.py       # SCIM provisioning tokens
│   ├── services/
│   │   ├── csv_handler/        # CSV parsing with ERP auto-detection
│   │   ├── nlp/                # Category normalization & PII redaction
│   │   ├── ghost_detector/     # Recurring ticket detection
│   │   ├── file_upload/        # Photo upload handling
│   │   └── ingestion/          # Pipeline orchestration
│   └── utils/
│
├── dashboard/                  # Management Dashboard (Vite + React + TypeScript)
│   └── src/
│       ├── components/
│       │   ├── DashboardLayout.tsx  # Sidebar nav + header + content area
│       │   ├── KpiCard.tsx          # KPI metric card
│       │   ├── PortfolioMap.tsx     # Leaflet map with risk-colored markers
│       │   ├── LiabilityShield.tsx  # Evidence completion ring + case table
│       │   └── VendorTable.tsx      # Sortable vendor accountability table
│       ├── pages/
│       │   ├── DashboardPage.tsx    # KPIs + map + status/category charts
│       │   ├── LiabilityPage.tsx    # LEGAL_MOLD evidence tracker
│       │   ├── VendorPage.tsx       # Vendor ghost rate analysis
│       │   └── SettingsPage.tsx     # Org settings, SSO status, SCIM tokens
│       ├── lib/
│       │   ├── api.ts              # API client (fetch wrapper)
│       │   └── utils.ts            # Risk colors, formatting helpers
│       └── types/api.ts            # TypeScript API response types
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
│       │   ├── heatmap/        # BuildingSchematic (SVG + technical node overlay)
│       │   ├── survey/         # SurveyEngine, field components
│       │   │   └── fields/     # PhotoField, MultiPointScan, MeterReading,
│       │   │                   # InteractiveMoistureScan (SVG wall schematic),
│       │   │                   # PhotoGuideModal (pre-capture SVG guide)
│       │   └── ticket/         # PreviousInspections (ghost context)
│       ├── services/
│       │   ├── api/client.ts   # API client with offline detection
│       │   ├── database/       # SQLite schema + getBuildingsWithPendingSync()
│       │   └── sync/           # Background sync manager
│       ├── store/              # Zustand + MMKV persistence
│       ├── constants/surveyManifests/  # Category-specific forms (versioned)
│       └── types/
│
├── alembic/                    # Database migrations (001–003)
├── scripts/seed_data.py        # Seed script with buildings, vendors, tickets, inspections
└── tests/                      # Backend tests (249 tests)
    ├── conftest.py             # SQLite test DB with PG type adapters
    ├── unit/
    │   ├── test_dashboard_api.py   # Dashboard endpoint tests (18 tests)
    │   ├── test_buildings_api.py
    │   ├── test_briefing_api.py
    │   ├── test_normalizer.py
    │   ├── test_ghost_detector.py
    │   ├── test_german_edge_cases.py
    │   ├── test_pii_redactor.py
    │   ├── test_file_upload.py
    │   └── test_organization_api.py # Org settings endpoint tests (6 tests)
    └── integration/
        └── test_csv_ingestion.py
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

7. **Logic-Gated Surveys**: Category-specific inspection forms loaded from JSON manifests. Supports field types: text, textarea, number, select, multiselect, photo, multipoint_scan, meter_reading, checkbox, date, instruction. Fields support `condition` for visibility gating on other field values.

8. **Dashboard Liability Shield**: Tracks LEGAL_MOLD evidence completeness (inspection, moisture reading, photos) per case with a 3-criterion completion percentage.

9. **Vendor Accountability**: Ghost rate analysis per vendor — tickets grouped by vendor with ghost count / total to surface recurring-issue patterns.

10. **Interactive Moisture Scan**: SVG room cross-section with tappable zones for LEGAL_MOLD moisture readings. Zones color-code by reading level (green <40%, yellow 40-60%, orange 60-80%, red ≥80%). Activated via `interactive: true` flag on `multipoint_scan` fields; falls back to standard `MultiPointScan` when false.

11. **Pre-Capture Photo Guide**: Modal with SVG illustrations (corner_junction, thermal_bridge, wall_surface) shown before camera launch. Configured per-field via `photoGuide` on `SurveyField`. Used on LEGAL_MOLD mold photos and window seal photos.

12. **Ghost Context in Field**: Collapsible `PreviousInspections` component on ticket detail fetches related ticket history + inspections for ghost-linked tickets via `useQueries`.

13. **Heatmap Technical Nodes**: Toggle overlay on BuildingSchematic showing shut-off valve icons (basement floor) and attic access icons (top floor, every other column).

14. **Sync State Indicators**: Orange dot on building cards when there are pending/failed sync queue items for that building. Queries local SQLite via `getBuildingsWithPendingSync()`.

15. **Accessibility / Fat-Finger**: All interactive elements ≥ 48dp minHeight. Submit button pinned to bottom viewport on inspection screen with shadow separator. Photo buttons ≥ 64dp, remove buttons 32x32.

16. **Organization Settings**: Admin-only Settings page with three sections: SSO & Domain (view/edit org name + domain, computed `sso_enabled` badge from `auth0_org_id`), SCIM Tokens (generate, one-time display, copy, revoke with confirmation), and Audit Logs (placeholder).

17. **Auth & RBAC**: Auth0 JWT authentication with dev-mode bypass (`auth_enabled=False`). Role hierarchy: ADMIN > MANAGER > INSPECTOR > VIEWER. `AdminUser`, `ManagerUser`, `InspectorUser` type aliases enforce minimum role via `require_role()` dependency. Auto-provisioning on first login.

18. **SCIM 2.0 Provisioning**: RFC 7643/7644-compliant user provisioning at `/scim/v2/Users`. Bearer token auth (hashed, max 2 active per org). Supports Create, Read, List (with filter), Patch (replace active), Delete (deactivate).

### Database Schema

- **buildings**: Property registry with erp_id, floor_count, units_per_floor, latitude, longitude
- **tickets**: Normalized tickets with ghost detection flags, human_flagged, vendor_id FK
- **raw_tickets**: Immutable original data for audit trail
- **inspections**: Follow-up data with inspector_id, metadata (JSONB), photo_urls, notes
- **vendors**: Service providers with name, contact_email, phone, specializations
- **organizations**: Multi-tenant orgs with slug, auth0_org_id, domain, settings (JSONB)
- **users**: Auth0-backed users with role (ADMIN/MANAGER/INSPECTOR/VIEWER), org_id FK
- **scim_tokens**: SCIM bearer tokens with hash, is_active, optional expires_at

### Database Migrations

- `001_initial_schema.py` — buildings, tickets, raw_tickets, inspections, ticketstatus enum
- `002_mobile_support.py` — floor_count, units_per_floor, human_flagged, inspector_id, notes
- `003_dashboard_support.py` — latitude/longitude on buildings, vendors table, vendor_id FK on tickets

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

**Dashboard:**
- `GET /api/v1/dashboard/summary` - Portfolio KPIs (buildings, tickets, risk scores)
- `GET /api/v1/dashboard/map` - Buildings with lat/lng + risk + ticket counts for Leaflet
- `GET /api/v1/dashboard/liability-shield` - LEGAL_MOLD cases with evidence completeness
- `GET /api/v1/dashboard/vendor-accountability` - Vendor ghost rates sorted desc
- `GET /api/v1/dashboard/vendors` - List vendors
- `POST /api/v1/dashboard/vendors` - Create vendor

**Organization:**
- `GET /api/v1/organization` - Get current org details (Admin only)
- `PATCH /api/v1/organization` - Update org name/domain (Admin only)

**SCIM Admin:**
- `POST /api/v1/scim-admin/tokens` - Generate SCIM bearer token (Admin, max 2 active)
- `GET /api/v1/scim-admin/tokens` - List org's SCIM tokens
- `DELETE /api/v1/scim-admin/tokens/{id}` - Revoke a SCIM token

**Health:**
- `GET /api/v1/health` - Health check

### Survey Manifests

Survey manifests in `mobile/src/constants/surveyManifests/` define category-specific inspection forms. Each manifest has a `version` field for tracking protocol changes.

- **LEGAL_MOLD** (`legalMold.ts` v1.0.0): Moisture scan (interactive SVG), visual inspection with photo guides, window seal check, tenant interview
- **MEP_PLUMBING** (`mepPlumbing.ts` v1.1.0): Issue classification, water meter static test (instruction → tap confirmation gate → before reading + photo → 60s wait → after reading + photo → dial movement select → conditional escalation), visual inspection, affected fixtures, immediate actions
- **SAFETY_FIRE**, **MEP_HEATING**, **MEP_ELECTRIC**, **General**: Standard inspection forms

Custom field type additions:
- `instruction` — read-only info block with icon, used for pre-step guidance
- `photoGuide` (optional on `photo` fields) — triggers pre-capture modal with SVG illustration
- `interactive` (optional on `multipoint_scan` fields) — renders SVG wall schematic instead of standard list

### Testing Notes

- Backend tests use **SQLite in-memory** via `tests/conftest.py`
- PostgreSQL-specific types (JSONB, ARRAY) are compiled to SQLite equivalents via `@compiles` adapters in conftest
- ARRAY columns cannot bind Python lists at runtime in SQLite — use `None` for ARRAY fields in test fixtures
- Dashboard frontend tests use **Vitest** + **@testing-library/react** (run with `cd dashboard && npm test`)
