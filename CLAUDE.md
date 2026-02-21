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

Baukweli is a Property Maintenance Platform with a Python backend, React management dashboard, and React Native mobile app for field inspectors.

### Project Structure

```
├── src/                        # Backend (FastAPI)
│   ├── main.py                 # Application entry point
│   ├── config.py               # Pydantic settings (env vars)
│   ├── api/v1/
│   │   ├── router.py           # API router aggregator
│   │   ├── endpoints/          # Route handlers
│   │   │   ├── health.py
│   │   │   ├── ingest.py       # CSV, JSON, and Aareon XML ingestion
│   │   │   ├── tickets.py
│   │   │   ├── buildings.py    # Building list, detail, heatmap
│   │   │   ├── inspections.py  # CRUD with multipart upload + GPS geotag
│   │   │   ├── briefing.py     # Morning briefing priorities
│   │   │   ├── dashboard.py    # KPIs, map, liability, vendors, risk trend, evidence dossier, PDF report
│   │   │   ├── organization.py # Admin org settings (GET/PATCH)
│   │   │   ├── auth.py         # Identifier-first tenant discovery + /me
│   │   │   ├── dispatch.py     # Task dispatch to caretakers + building assignments
│   │   │   ├── notifications.py # Expo push token registration
│   │   │   ├── ws.py           # WebSocket real-time push
│   │   │   ├── role_mappings.py # Per-tenant IdP group → role mapping CRUD
│   │   │   ├── field_mapping.py # Fuzzy CSV column matching + custom mapping CRUD
│   │   │   ├── scim_admin.py   # SCIM token management
│   │   │   ├── scim.py         # SCIM 2.0 user provisioning + RFC 7643 discovery
│   │   │   └── platform_admin.py # Platform super-admin org CRUD (list, create, update, suspend, activate)
│   │   └── schemas/            # Pydantic models
│   ├── core/
│   │   ├── database.py         # SQLAlchemy async engine
│   │   ├── auth.py             # Auth0 JWT + RBAC role dependencies + suspended org enforcement
│   │   └── dependencies.py     # FastAPI DI
│   ├── models/                 # SQLAlchemy ORM models
│   │   ├── building.py         # Building with lat/lng
│   │   ├── ticket.py           # Ticket with vendor_id FK
│   │   ├── inspection.py       # Inspection with GPS geotag fields
│   │   ├── raw_ticket.py       # Immutable original data
│   │   ├── vendor.py           # Vendor entity
│   │   ├── organization.py     # Organization with tenant_status, is_platform flag
│   │   ├── user.py             # User with expanded RBAC roles + expo_push_token
│   │   ├── scim_token.py       # SCIM provisioning tokens
│   │   ├── dispatch_task.py    # Dispatch tasks (PM → caretaker)
│   │   ├── building_assignment.py # Building ↔ user (caretaker) join table
│   │   ├── audit_log.py        # Chain-of-custody audit log
│   │   ├── role_mapping.py     # IdP group → Baukweli role mapping
│   │   ├── custom_column_mapping.py # Fuzzy-matched ERP column mappings
│   │   └── inspector.py        # Legacy inspector entity
│   ├── services/
│   │   ├── csv_handler/        # CSV parsing, ERP auto-detection, fuzzy column matching
│   │   ├── xml_handler/        # Aareon Wodis XML parser
│   │   ├── nlp/                # Category normalization & PII redaction
│   │   ├── ghost_detector/     # Recurring ticket detection + cluster resolution
│   │   ├── audit_vault/        # Fact sheet builder + storage backend
│   │   ├── file_upload/        # Photo upload handling
│   │   ├── ingestion/          # Pipeline orchestration
│   │   ├── sso/                # SSO configuration service
│   │   ├── ws_manager.py       # WebSocket connection manager (per-user, multi-device)
│   │   └── push_notification.py # Expo push notification sender
│   └── utils/
│
├── dashboard/                  # Management Dashboard (Vite + React + TypeScript)
│   └── src/
│       ├── components/
│       │   ├── DashboardLayout.tsx  # Sidebar nav + header + alerts feed + suspension overlay
│       │   ├── KpiCard.tsx          # KPI metric card
│       │   ├── PortfolioMap.tsx     # Leaflet map with risk-colored markers
│       │   ├── LiabilityShield.tsx  # Evidence completion ring + case table
│       │   ├── VendorTable.tsx      # Sortable vendor accountability table
│       │   ├── AlertsFeed.tsx       # Contextual dispatch alerts from building data
│       │   ├── QuickTaskModal.tsx   # Quick dispatch task to caretakers
│       │   ├── RiskTrendOverlay.tsx # Monthly risk trend chart overlay
│       │   ├── VendorDeepDivePanel.tsx # Slide-in vendor analytics panel
│       │   ├── EmptyState.tsx       # Reusable empty state
│       │   ├── ErrorFallback.tsx    # React error boundary fallback
│       │   ├── Skeleton.tsx         # Loading skeleton components
│       │   ├── OrgSelector.tsx      # Platform admin org selector dropdown
│       │   ├── SsoWizard.tsx        # SSO configuration wizard
│       │   └── ticket-detail/       # Ticket detail sub-components
│       │       ├── EvidenceVault.tsx       # Full evidence dossier
│       │       ├── EvidenceReadyMeter.tsx  # Evidence completeness ring
│       │       ├── GhostTimeline.tsx       # Ghost cluster history timeline
│       │       ├── ActionSidebar.tsx       # Dispatch, flag, generate PDF actions
│       │       ├── HeatmapCorrelation.tsx  # Correlated heatmap context
│       │       ├── RiskScoreMeter.tsx      # Risk score visual meter
│       │       ├── DecisionLog.tsx         # Decision/status change log
│       │       ├── ChainOfCustody.tsx      # Audit log chain-of-custody
│       │       └── PhotoCompareModal.tsx   # Side-by-side photo comparison
│       ├── pages/
│       │   ├── DashboardPage.tsx    # KPIs + map + status/category charts
│       │   ├── LiabilityPage.tsx    # LEGAL_MOLD evidence tracker
│       │   ├── VendorPage.tsx       # Vendor ghost rate analysis
│       │   ├── SettingsPage.tsx     # Org settings, SSO status, SCIM tokens
│       │   ├── BuildingsPage.tsx    # Building list with caretaker assignment
│       │   ├── TicketDetailPage.tsx # Full ticket detail (evidence, ghost, audit)
│       │   ├── OrganizationsPage.tsx # Platform admin org management
│       │   └── LoginPage.tsx        # Identifier-first Auth0 login
│       ├── lib/
│       │   ├── api.ts              # API client (fetch wrapper)
│       │   └── utils.ts            # Risk colors, formatting helpers
│       ├── contexts/
│       │   └── PlatformContext.tsx  # Platform user state (scopeOrgId, scopeOrgStatus, isPlatformUser)
│       └── types/api.ts            # TypeScript API response types
│
├── mobile/                     # Mobile App (React Native/Expo)
│   ├── app/                    # Expo Router screens
│   │   ├── _layout.tsx         # Root layout with providers
│   │   ├── index.tsx           # Root redirect/splash
│   │   ├── login.tsx           # Identifier-first login with tenant discovery
│   │   ├── onboarding-pending.tsx # Gatekeeper for pending/suspended orgs
│   │   ├── inspection-summary.tsx # Post-inspection "Truth Secured" receipt
│   │   ├── (tabs)/             # Tab navigation
│   │   │   ├── briefing.tsx    # Morning briefing
│   │   │   ├── buildings.tsx   # Building list
│   │   │   ├── tasks.tsx       # Dispatched tasks from PM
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
│       │   │                   # InteractiveMoistureScan, PhotoGuideModal
│       │   ├── ticket/         # PreviousInspections (ghost context)
│       │   ├── inspection/     # ShieldStrengthMeter, GpsIndicator
│       │   └── profile/        # ProfileDrawer, AvatarButton, IdentityHeader, StatusIndicators
│       ├── services/
│       │   ├── api/client.ts   # API client with offline detection
│       │   ├── database/       # SQLite schema + getBuildingsWithPendingSync()
│       │   ├── sync/           # Background sync manager + ConnectivityManager
│       │   ├── ws/             # WebSocket client with auto-reconnect
│       │   └── notifications/  # Expo push token registration
│       ├── store/              # Zustand + MMKV persistence
│       ├── contexts/           # AuthContext (Auth0 + tenant discovery)
│       ├── constants/
│       │   ├── surveyManifests/  # Category-specific forms (versioned)
│       │   └── shieldConfig.ts   # Per-category evidence requirements
│       ├── theme/colors.ts     # Baukweli brand color palette
│       ├── utils/inspection.ts # computeShieldState() pure function
│       └── types/
│
├── alembic/                    # Database migrations (001–017)
├── scripts/seed_data.py        # Seed script with buildings, vendors, tickets, inspections
└── tests/                      # Backend tests (413 tests across 31 unit + 1 integration files)
    ├── conftest.py             # SQLite test DB with PG type adapters
    ├── unit/
    │   ├── test_normalizer.py
    │   ├── test_ghost_detector.py
    │   ├── test_ghost_resolver.py
    │   ├── test_german_edge_cases.py
    │   ├── test_pii_redactor.py
    │   ├── test_file_upload.py
    │   ├── test_aareon_xml_parser.py
    │   ├── test_fuzzy_matcher.py
    │   ├── test_new_erp_detection.py
    │   ├── test_buildings_api.py
    │   ├── test_building_id_validation.py
    │   ├── test_building_assignments.py
    │   ├── test_briefing_api.py
    │   ├── test_dashboard_api.py
    │   ├── test_dispatch_api.py
    │   ├── test_organization_api.py
    │   ├── test_notifications_api.py
    │   ├── test_ticket_evidence_api.py
    │   ├── test_auth.py
    │   ├── test_auth_discover.py
    │   ├── test_auth0_sync.py
    │   ├── test_auth_role_mapping.py
    │   ├── test_rbac.py
    │   ├── test_role_mappings_api.py
    │   ├── test_scim.py
    │   ├── test_scim_admin.py
    │   ├── test_ws_manager.py
    │   ├── test_push_notification.py
    │   ├── test_audit_vault.py
    │   ├── test_fact_sheet.py
    │   └── test_platform_admin.py
    └── integration/
        └── test_csv_ingestion.py
```

### Key Patterns

1. **ERP Schema Auto-Detection**: `schema_detector.py` identifies 6 ERP systems (Immoware24, Haufe, Aareon Wodis, Domus 4000, ix-Haus, Casavi) from CSV header signatures and auto-detects encoding/delimiter. Unknown schemas fall back to fuzzy column matching via `fuzzy_matcher.py` (Levenshtein distance, auto-accepts ≥85% confidence, queues 60-84% for user confirmation).

2. **NLP Category Normalization**: `normalizer.py` uses German keyword weights with substring matching for compound words (e.g., "Schimmelbildung" matches "schimmel"). Priority-based conflict resolution (LEGAL_MOLD > MEP_PLUMBING).

3. **Ghost Ticket Detection**: `detector.py` identifies recurring issues using:
   - Same building (and unit if specified)
   - Related categories (e.g., mold + plumbing)
   - 90-day rolling window
   - spaCy text similarity > 0.85

4. **Ghost Cluster Resolution**: `resolver.py` uses BFS to find connected ghost clusters. Clears `is_ghost` on all tickets in a cluster when every ticket reaches `INSPECTED` or `RESOLVED`.

5. **PII Redaction**: `pii_redactor.py` uses spaCy German NER for names + regex for German phone/email patterns.

6. **Priority Scoring** (Mobile Briefing):
   ```
   Score = (Severity × 0.5) + (Recurrence × 0.3) + (Human Flag × 0.2)
   ```

7. **Offline-First Mobile**: SQLite local storage with sync queue, exponential backoff retry. `ConnectivityManager` is event-driven and auto-triggers `SyncManager` on network reconnection.

8. **Logic-Gated Surveys**: Category-specific inspection forms loaded from JSON manifests. Supports field types: text, textarea, number, select, multiselect, photo, multipoint_scan, meter_reading, checkbox, date, instruction. Fields support `condition` for visibility gating on other field values.

9. **Dashboard Liability Shield**: Tracks LEGAL_MOLD evidence completeness (inspection, moisture reading, photos) per case with a 3-criterion completion percentage.

10. **Vendor Accountability**: Ghost rate analysis per vendor — tickets grouped by vendor with ghost count / total to surface recurring-issue patterns. Deep-dive panel with per-vendor analytics.

11. **Interactive Moisture Scan**: SVG room cross-section with tappable zones for LEGAL_MOLD moisture readings. Zones color-code by reading level (green <40%, yellow 40-60%, orange 60-80%, red ≥80%). Activated via `interactive: true` flag on `multipoint_scan` fields; falls back to standard `MultiPointScan` when false.

12. **Pre-Capture Photo Guide**: Modal with SVG illustrations (corner_junction, thermal_bridge, wall_surface) shown before camera launch. Configured per-field via `photoGuide` on `SurveyField`. Used on LEGAL_MOLD mold photos and window seal photos.

13. **Ghost Context in Field**: Collapsible `PreviousInspections` component on ticket detail fetches related ticket history + inspections for ghost-linked tickets via `useQueries`.

14. **Heatmap Technical Nodes**: Toggle overlay on BuildingSchematic showing shut-off valve icons (basement floor) and attic access icons (top floor, every other column).

15. **Sync State Indicators**: Orange dot on building cards when there are pending/failed sync queue items for that building. Queries local SQLite via `getBuildingsWithPendingSync()`.

16. **Accessibility / Fat-Finger**: All interactive elements ≥ 48dp minHeight. Submit button pinned to bottom viewport on inspection screen with shadow separator. Photo buttons ≥ 64dp, remove buttons 32x32.

17. **Organization Settings**: Admin-only Settings page with three sections: SSO & Domain (view/edit org name + domain, computed `sso_enabled` badge from `auth0_org_id`), SCIM Tokens (generate, one-time display, copy, revoke with confirmation), and Audit Logs (placeholder).

18. **Auth & RBAC**: Auth0 JWT authentication with dev-mode bypass (`auth_enabled=False`). Three-tier auth dependency chain: `_get_current_user_core` (JWT decode, user lookup/provision, role sync) → `get_current_user` (adds tenant status enforcement — 403 for suspended/pending non-platform users) → `get_current_user_any_status` (no tenant check, used only by `/auth/me`). Type aliases: `CurrentUser`, `CurrentUserAnyStatus`, `AdminUser`, `PMUser`, `CaretakerUser`, `AuditorUser`. Role hierarchy: ADMIN > PM > CARETAKER > AUDITOR > VIEWER. Legacy aliases: `ManagerUser = PMUser`, `InspectorUser = CaretakerUser`. Identifier-first login flow (email → tenant discovery → Auth0 org redirect). Auto-provisioning on first login.

19. **SCIM 2.0 Provisioning**: RFC 7643/7644-compliant user provisioning at `/scim/v2/Users`. Bearer token auth (hashed, max 2 active per org). Supports Create, Read, List (with filter), Patch (replace active), Delete (deactivate). Includes RFC 7643 discovery endpoints (`/ServiceProviderConfig`, `/ResourceTypes`, `/Schemas`).

20. **Dispatch System**: PMs create dispatch tasks from the dashboard (with optional push notification). Caretakers see tasks in mobile Tasks tab, can acknowledge and update status. Buildings are assigned to caretakers via a many-to-many join table. `AlertsFeed` surfaces contextual alerts (high-risk, recurring, no-inspection) and `QuickTaskModal` enables one-click dispatch.

21. **WebSocket Real-Time Push**: `ws_manager.py` manages per-user connections (multi-device support, auto-prune dead connections). Mobile `WebSocketManager.ts` auto-reconnects with exponential backoff.

22. **Push Notifications**: Expo push notifications via `push_notification.py` (fire-and-forget, `httpx`, validates `ExponentPushToken` format). Mobile registers tokens via `POST /api/v1/notifications/push-token`.

23. **Shield Strength / Evidence Gating**: Per-category evidence requirements in `shieldConfig.ts` (min photos, moisture, GPS accuracy). `computeShieldState()` returns percentage + level (airtight/strong/partial/incomplete). LEGAL_MOLD and SAFETY_FIRE are hard-gated (blocks submit if not 100%). `ShieldStrengthMeter` shows animated real-time progress with color transitions. Post-inspection `inspection-summary.tsx` shows "Truth Secured" receipt.

24. **Inspection GPS Geotagging**: Inspections accept `latitude`, `longitude`, `geotag_accuracy` (meters). `GpsIndicator` shows status (acquiring/locked/unavailable) with animated pulse. GPS accuracy thresholds per category in shield config.

25. **Audit Vault**: `fact_sheet.py` builds structured "Truth Certificate" JSON for completed inspections. `ChainOfCustody` component shows audit log trail. `DecisionLog` tracks status changes.

26. **PDF Evidence Dossier**: `GET/POST /api/v1/dashboard/tickets/{ticket_id}/report` generates branded PDF ("BAUKWELI LIABILITY SHIELD") using `fpdf2`. Includes inspection data, moisture readings, photo inventory, ghost cluster timeline, chain-of-custody log.

27. **Tenant Status Gating**: `TenantStatus` enum (`pending/active/suspended`) on organizations. Enforcement at three layers: (1) Backend — `get_current_user` returns HTTP 403 for non-active non-platform users on all endpoints except `/auth/me`; (2) Dashboard — `SuspensionOverlay` in `DashboardLayout` replaces all content with a full-page block (refresh status / log out); (3) Mobile — `onboarding-pending.tsx` gatekeeper screen. Chain-of-custody audit log filters out platform org users.

28. **Role Mappings**: Per-tenant IdP group → Baukweli role mapping (with versioning). CRUD API at `/api/v1/role-mappings`.

29. **Aareon Wodis XML Ingestion**: `POST /api/v1/ingest/xml` parses Aareon Wodis XML (`<Meldung>` elements) via `aareon_parser.py` and feeds into the standard ingestion pipeline.

30. **Platform Tenancy**: One org is designated as the platform org (`Organization.is_platform=True`). Platform users (`is_platform_user()`) can read data across all orgs via `scope_org_id` query param but cannot mutate tenant data (dispatch, ingest, vendor create → 403 via `require_tenant_user`). `OrgScope` dataclass + `resolve_org_scope` dependency resolves effective org filter; platform users default to own org when no `scope_org_id` is provided. Dashboard enforces read-only via `readOnly={isPlatformUser}` prop pattern on mutating components (reminders, dispatch, status changes). `PlatformContext` provides `scopeOrgId`, `scopeOrgName`, `scopeOrgStatus`, `isPlatformUser`. `OrgSelector` dropdown allows platform admins to scope into any tenant. `OrganizationsPage` provides CRUD for managing tenant orgs (create, rename, suspend, activate). Status-aware banners in `DashboardLayout` (red for suspended, amber for pending, teal for active read-only).

### Database Schema

- **buildings**: Property registry with erp_id, floor_count, units_per_floor, latitude, longitude
- **tickets**: Normalized tickets with ghost detection flags, human_flagged, vendor_id FK
- **raw_tickets**: Immutable original data for audit trail
- **inspections**: Follow-up data with inspector_id, metadata (JSONB), photo_urls, notes, latitude, longitude, geotag_accuracy
- **vendors**: Service providers with name, contact_email, phone, specializations
- **organizations**: Multi-tenant orgs with slug, auth0_org_id, domain, settings (JSONB), tenant_status, is_platform
- **users**: Auth0-backed users with role (ADMIN/PM/CARETAKER/AUDITOR/VIEWER), org_id FK, expo_push_token
- **scim_tokens**: SCIM bearer tokens with hash, is_active, optional expires_at, last_used_at
- **dispatch_tasks**: Tasks from PM to caretakers with status (pending/acknowledged/in_progress/completed/cancelled), priority (urgent/normal), ticket_ids (ARRAY), acknowledged_at, completed_at
- **building_assignments**: Many-to-many join between buildings and caretaker users
- **audit_log**: Chain-of-custody entries with ticket_id, user_id, action, details (JSONB)
- **role_mappings**: Per-tenant IdP group → Baukweli role mappings (versioned)
- **custom_column_mappings**: User-confirmed fuzzy-matched ERP column mappings with confidence score
- **inspectors**: Legacy inspector entity (dispatch system now uses users directly)

### Database Migrations

- `001_initial_schema.py` — buildings, tickets, raw_tickets, inspections, ticketstatus enum
- `002_mobile_support.py` — floor_count, units_per_floor, human_flagged, inspector_id, notes
- `003_dashboard_support.py` — latitude/longitude on buildings, vendors table, vendor_id FK on tickets
- `004_dispatch_tasks.py` — inspectors table, dispatch_tasks table with taskstatus/taskpriority enums
- `005_auth_multitenancy.py` — organizations and users tables, org_id FK on core tables, userrole enum
- `006_scim_provisioning.py` — external_id on users, scim_tokens table
- `007_hybrid_auth.py` — tenant_status on organizations, last_used_at on scim_tokens
- `008_role_expansion.py` — UserRole enum: adds PM, CARETAKER, AUDITOR; migrates manager→PM, inspector→CARETAKER
- `009_role_mappings.py` — role_mappings table
- `010_building_assignments.py` — building_assignments join table
- `011_building_assignments_use_users.py` — changes building_assignments FK from inspector_id to user_id
- `012_dispatch_tasks_use_users.py` — migrates dispatch_tasks.assigned_to FK from inspectors to users
- `013_add_expo_push_token.py` — expo_push_token on users
- `014_custom_column_mappings.py` — custom_column_mappings table
- `015_audit_log.py` — audit_log table
- `016_inspection_geotag.py` — latitude, longitude, geotag_accuracy on inspections
- `017_platform_org.py` — is_platform flag on organizations, platform org seed

### API Endpoints

**Ingestion:**
- `POST /api/v1/ingest/csv` - Upload CSV file (auto-detects ERP schema)
- `POST /api/v1/ingest/api` - JSON ticket submission
- `POST /api/v1/ingest/xml` - Aareon Wodis XML ingestion

**Tickets:**
- `GET /api/v1/tickets` - Query tickets with filters
- `GET /api/v1/tickets/{id}` - Get ticket details
- `PATCH /api/v1/tickets/{id}/status` - Update ticket status

**Buildings:**
- `GET /api/v1/buildings` - List buildings (paginated, includes assigned caretakers)
- `GET /api/v1/buildings/{id}` - Building detail
- `GET /api/v1/buildings/{id}/heatmap` - Unit risk data for heatmap

**Inspections:**
- `POST /api/v1/inspections` - Create with multipart photo upload (+ optional GPS geotag)
- `POST /api/v1/inspections/json` - Create without photos (+ optional GPS geotag)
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
- `GET /api/v1/dashboard/risk-trend` - Monthly risk trend over last 6 months
- `GET /api/v1/dashboard/vendors/{vendor_id}/deep-dive` - Detailed vendor analysis panel
- `GET /api/v1/dashboard/tickets/{ticket_id}/evidence` - Full evidence dossier
- `GET /api/v1/dashboard/tickets/{ticket_id}/audit-log` - Chain-of-custody log
- `GET/POST /api/v1/dashboard/tickets/{ticket_id}/report` - Generate branded PDF evidence dossier

**Auth:**
- `POST /api/v1/auth/discover` - Identifier-first tenant discovery by email domain
- `GET /api/v1/auth/me` - Authenticated user profile/role/org info

**Dispatch:**
- `GET /api/v1/dispatch/caretakers` - List caretaker-role users
- `GET /api/v1/dispatch/buildings/{building_id}/caretakers` - Get caretakers for a building
- `PUT /api/v1/dispatch/buildings/{building_id}/caretakers` - Set/replace caretakers for a building
- `POST /api/v1/dispatch/tasks` - Create dispatch task (with optional push notification)
- `GET /api/v1/dispatch/tasks` - List tasks (filterable by building, status, assigned_to)
- `GET /api/v1/dispatch/tasks/{task_id}` - Get single task
- `PATCH /api/v1/dispatch/tasks/{task_id}/acknowledge` - Acknowledge a pending task
- `PATCH /api/v1/dispatch/tasks/{task_id}/status` - Update task status

**Notifications:**
- `POST /api/v1/notifications/push-token` - Register Expo push token for current user

**WebSocket:**
- `WS /api/v1/ws` - Real-time push events (authenticated by query param token)

**Organization:**
- `GET /api/v1/organization` - Get current org details (Admin only)
- `PATCH /api/v1/organization` - Update org name/domain (Admin only)

**Role Mappings:**
- `GET /api/v1/role-mappings` - List IdP group → role mappings
- `POST /api/v1/role-mappings` - Create a mapping
- `PUT /api/v1/role-mappings/{mapping_id}` - Update a mapping
- `DELETE /api/v1/role-mappings/{mapping_id}` - Delete a mapping

**Field Mapping:**
- `POST /api/v1/field-mapping/analyze` - Upload CSV and get fuzzy-matched column suggestions
- `POST /api/v1/field-mapping/confirm` - Confirm/save column mappings for unknown ERP schema
- `GET /api/v1/field-mapping/custom` - List saved custom column mappings
- `DELETE /api/v1/field-mapping/custom/{mapping_id}` - Delete a custom mapping

**SCIM Admin:**
- `POST /api/v1/scim-admin/tokens` - Generate SCIM bearer token (Admin, max 2 active)
- `GET /api/v1/scim-admin/tokens` - List org's SCIM tokens
- `DELETE /api/v1/scim-admin/tokens/{id}` - Revoke a SCIM token

**SCIM 2.0:**
- `GET/POST/GET/PATCH/DELETE /scim/v2/Users` - RFC 7644 user provisioning
- `GET /scim/v2/ServiceProviderConfig` - RFC 7643 discovery
- `GET /scim/v2/ResourceTypes` - RFC 7643 discovery
- `GET /scim/v2/Schemas` - RFC 7643 discovery

**Platform Admin:**
- `GET /api/v1/admin/organizations` - List all organizations (platform admin only)
- `POST /api/v1/admin/organizations` - Create a new tenant organization
- `PATCH /api/v1/admin/organizations/{org_id}` - Update org name/domain
- `POST /api/v1/admin/organizations/{org_id}/suspend` - Suspend a tenant org
- `POST /api/v1/admin/organizations/{org_id}/activate` - Activate a tenant org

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
- Test fixtures override `_get_current_user_core` (not `get_current_user`) so both `get_current_user` (with tenant status check) and `get_current_user_any_status` (without) resolve correctly through the dependency chain
- `make_auth_client` fixture creates an `AsyncClient` with auth override for any user; `platform_admin` and `platform_org` fixtures provide platform tenancy test context
- Dashboard frontend tests use **Vitest** + **@testing-library/react** (run with `cd dashboard && npm test`)
