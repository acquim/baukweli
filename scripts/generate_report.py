#!/usr/bin/env python3
"""Generate a detailed PDF feature report for the Baukweli platform."""

import sys
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fpdf import FPDF


class ReportPDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, "BAUKWELI  |  Feature Implementation Report", align="R")
        self.ln(12)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

    def section_title(self, title: str):
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(30, 30, 60)
        self.ln(4)
        self.cell(0, 10, title)
        self.ln(8)
        self.set_draw_color(79, 140, 255)
        self.set_line_width(0.6)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def sub_title(self, title: str):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(60, 60, 90)
        self.ln(2)
        self.cell(0, 8, title)
        self.ln(7)

    def body_text(self, text: str):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(40, 40, 40)
        self.multi_cell(0, 5.2, text)
        self.ln(1)

    def bullet(self, text: str, indent: int = 10):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(40, 40, 40)
        left = self.l_margin
        self.set_left_margin(left + indent + 4)
        self.set_x(left + indent)
        self.cell(4, 5.2, "-")
        self.multi_cell(0, 5.2, text)
        self.set_left_margin(left)

    def endpoint_row(self, method: str, path: str, desc: str):
        self.set_font("Courier", "B", 8)
        self.set_text_color(79, 140, 255)
        w_method = 12
        self.cell(w_method, 5, method)
        self.set_font("Courier", "", 8)
        self.set_text_color(40, 40, 40)
        self.cell(75, 5, path)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(80, 80, 80)
        self.cell(0, 5, desc)
        self.ln(5.5)

    def table_row(self, cols: list[str], widths: list[int], bold: bool = False):
        style = "B" if bold else ""
        self.set_font("Helvetica", style, 8.5)
        self.set_text_color(40, 40, 40)
        for i, col in enumerate(cols):
            self.cell(widths[i], 6, col, border=0)
        self.ln(6)


def build_report():
    pdf = ReportPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # ── COVER ──
    pdf.ln(30)
    pdf.set_font("Helvetica", "B", 32)
    pdf.set_text_color(30, 30, 60)
    pdf.cell(0, 15, "BAUKWELI", align="C")
    pdf.ln(14)
    pdf.set_font("Helvetica", "", 16)
    pdf.set_text_color(80, 80, 100)
    pdf.cell(0, 10, "Property Maintenance Platform", align="C")
    pdf.ln(10)
    pdf.cell(0, 10, "Feature Implementation Report", align="C")
    pdf.ln(20)
    pdf.set_draw_color(79, 140, 255)
    pdf.set_line_width(1)
    pdf.line(60, pdf.get_y(), 150, pdf.get_y())
    pdf.ln(15)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 8, f"Generated: {date.today().isoformat()}", align="C")
    pdf.ln(8)
    pdf.cell(0, 8, "Stack: FastAPI + React + React Native/Expo + PostgreSQL", align="C")
    pdf.ln(8)
    pdf.cell(0, 8, "361 tests passing  |  14 database migrations  |  6 ERP integrations", align="C")

    # ── 1. ARCHITECTURE ──
    pdf.add_page()
    pdf.section_title("1. Architecture Overview")
    pdf.body_text(
        "Baukweli is a multi-tenant property maintenance platform for German property management "
        "companies. It ingests maintenance tickets from 6 ERP systems, applies NLP-driven "
        "categorization and ghost (recurring issue) detection, and provides a mobile app for "
        "field inspectors and a management dashboard for portfolio-level analytics."
    )
    pdf.ln(2)
    pdf.sub_title("Technology Stack")
    pdf.bullet("Backend: Python 3.10+ / FastAPI / SQLAlchemy async / PostgreSQL / Alembic")
    pdf.bullet("Mobile: React Native / Expo / TypeScript / Zustand / SQLite (offline-first)")
    pdf.bullet("Dashboard: React / Vite / TypeScript / Tailwind CSS / Leaflet")
    pdf.bullet("Auth: Auth0 JWT (RS256 JWKS) with SCIM 2.0 provisioning")
    pdf.bullet("NLP: spaCy (de_core_news_sm) for PII redaction & text similarity")
    pdf.bullet("Testing: pytest + pytest-asyncio (backend), Vitest (dashboard)")

    pdf.ln(2)
    pdf.sub_title("Multi-Tenancy Model")
    pdf.body_text(
        "All data is scoped by org_id foreign keys. Organizations are provisioned via SCIM 2.0 "
        "or manual creation. Users are auto-provisioned on first Auth0 login with role resolution "
        "from IdP groups, DB role mappings, or direct claims. Role hierarchy: "
        "ADMIN > PM > CARETAKER > AUDITOR > VIEWER."
    )

    # ── 2. DATA INGESTION ──
    pdf.add_page()
    pdf.section_title("2. Data Ingestion Pipeline")
    pdf.body_text(
        "The ingestion pipeline accepts CSV files from 6 German ERP systems and Aareon XML exports. "
        "It auto-detects encoding (UTF-8, CP1252, Latin-1), delimiter (semicolon, comma, tab), "
        "and ERP schema via header signature matching."
    )

    pdf.sub_title("Supported ERP Systems")
    pdf.bullet("Immoware24 - Signature: Belegnummer, Vorgangsnummer, Gewerk, Objektnr")
    pdf.bullet("Haufe - Signature: Ticket-ID, Erstellt am, Kategorie, Objekt-Nr")
    pdf.bullet("Aareon Wodis Sigma - Signature: Wirtschaftseinheit, Meldungsnr, Verwaltungseinheit")
    pdf.bullet("Domus 4000 - Signature: Auftragsnummer, Hausnummer, Auftragstext, Handwerkerleistung")
    pdf.bullet("iX-Haus - Signature: Liegenschaft, Flaeche, Fachbereich, Ticketnr")
    pdf.bullet("Casavi - Signature: Vorgang-Nr, Nachricht, Absender, Thema")

    pdf.ln(2)
    pdf.sub_title("Pipeline Steps")
    pdf.bullet("1. Audit vault archival - Original file stored for compliance (local FS or S3)")
    pdf.bullet("2. Schema detection - Auto-detect ERP system from CSV headers")
    pdf.bullet("3. Building ID validation - Reject if >10% rows missing building_id")
    pdf.bullet("4. Column mapping - Map ERP-specific columns to 12 canonical fields")
    pdf.bullet("5. Building create/lookup - Auto-create buildings from ERP IDs")
    pdf.bullet("6. Content hash dedup - SHA-based duplicate detection")
    pdf.bullet("7. Category normalization - German keyword matching with priority conflict resolution")
    pdf.bullet("8. PII redaction - spaCy German NER for names + regex for phone/email")
    pdf.bullet("9. Ghost detection - spaCy similarity >0.85 within 90-day window, same building")
    pdf.bullet("10. Persist - Ticket + RawTicket (immutable audit) to database")

    pdf.ln(2)
    pdf.sub_title("Fuzzy Column Matcher")
    pdf.body_text(
        "For unknown CSV schemas, the fuzzy matcher (thefuzz/Levenshtein) scores each header "
        "against a corpus of all known ERP column names. Results are split into auto-mapped "
        "(>=85% confidence), needs-confirmation (60-84%), and unmatched. Confirmed mappings are "
        "stored per-organization in the custom_column_mappings table for reuse."
    )

    pdf.sub_title("Aareon XML Parser")
    pdf.body_text(
        "Parses Aareon Wodis XML exports using stdlib xml.etree.ElementTree. Handles namespace "
        "prefixes, extracts <Meldung> elements, validates required fields (description, building_id), "
        "and feeds parsed rows into the standard ingestion pipeline."
    )

    # ── 3. NLP ──
    pdf.add_page()
    pdf.section_title("3. NLP & Ghost Detection")

    pdf.sub_title("Category Normalization")
    pdf.body_text(
        "German maintenance descriptions are normalized to 9 categories using weighted keyword "
        "matching with substring support for compound words (e.g. 'Schimmelbildung' matches "
        "'schimmel'). Priority-based conflict resolution ensures LEGAL_MOLD > MEP_PLUMBING."
    )
    pdf.ln(1)
    pdf.bullet("LEGAL_MOLD (priority 100) - Schimmel, Mietminderung, Feuchtigkeit + legal terms")
    pdf.bullet("SAFETY_FIRE (90) - Brandschutz, Rauchmelder, Feuerlöscher")
    pdf.bullet("MEP_PLUMBING (70) - Abwasser, Rohrburch, Wasserhahn, Toilette")
    pdf.bullet("MEP_HEATING (65) - Heizung, Thermostat, Heizkörper")
    pdf.bullet("MEP_ELECTRIC (60) - Steckdose, Sicherung, Elektro")
    pdf.bullet("MEP_ELEVATOR (55) - Aufzug, Fahrstuhl, Lift")
    pdf.bullet("STRUCTURAL_ROOF (50) - Dach, Dachrinne, Ziegel")
    pdf.bullet("STRUCTURAL_FACADE (45) - Fassade, Putz, Riss")
    pdf.bullet("GENERAL (0) - Fallback category")

    pdf.ln(2)
    pdf.sub_title("Ghost Ticket Detection")
    pdf.body_text(
        "Identifies recurring maintenance issues using multi-criteria matching: same building "
        "(and unit if specified), related category (via taxonomy), within 90-day rolling window, "
        "and spaCy text similarity >0.85. Ghost tickets are flagged with related_ticket_ids for "
        "chain-of-issue tracking."
    )

    pdf.sub_title("PII Redaction")
    pdf.body_text(
        "Uses spaCy German NER (de_core_news_sm) for name detection and regex patterns for "
        "German phone numbers (+49, 0xxx) and email addresses. Applied to all ticket descriptions "
        "before storage in description_clean."
    )

    # ── 4. API ENDPOINTS ──
    pdf.add_page()
    pdf.section_title("4. Backend API Endpoints")

    pdf.sub_title("Ingestion (3 endpoints)")
    pdf.endpoint_row("POST", "/api/v1/ingest/csv", "CSV upload with auto-detection (6 ERP systems)")
    pdf.endpoint_row("POST", "/api/v1/ingest/xml", "Aareon Wodis XML upload")
    pdf.endpoint_row("POST", "/api/v1/ingest/api", "Single ticket JSON ingestion")

    pdf.sub_title("Field Mapping (4 endpoints)")
    pdf.endpoint_row("POST", "/api/v1/field-mapping/analyze", "Fuzzy column matching suggestions")
    pdf.endpoint_row("POST", "/api/v1/field-mapping/confirm", "Save confirmed mappings")
    pdf.endpoint_row("GET", "/api/v1/field-mapping/custom", "List org custom mappings")
    pdf.endpoint_row("DEL", "/api/v1/field-mapping/custom/{id}", "Delete custom mapping")

    pdf.sub_title("Tickets (4 endpoints)")
    pdf.endpoint_row("GET", "/api/v1/tickets", "List with filters (building, category, ghost, status)")
    pdf.endpoint_row("GET", "/api/v1/tickets/{id}", "Ticket detail with building info")
    pdf.endpoint_row("GET", "/api/v1/tickets/building/{id}", "All tickets for building")
    pdf.endpoint_row("PATCH", "/api/v1/tickets/{id}/status", "Update ticket status")

    pdf.sub_title("Buildings (3 endpoints)")
    pdf.endpoint_row("GET", "/api/v1/buildings", "List (caretakers see only assigned)")
    pdf.endpoint_row("GET", "/api/v1/buildings/{id}", "Detail with caretakers")
    pdf.endpoint_row("GET", "/api/v1/buildings/{id}/heatmap", "Unit-level risk heatmap")

    pdf.sub_title("Inspections (5 endpoints)")
    pdf.endpoint_row("POST", "/api/v1/inspections", "Create with multipart photo upload")
    pdf.endpoint_row("POST", "/api/v1/inspections/json", "Create without photos")
    pdf.endpoint_row("GET", "/api/v1/inspections", "List with filters")
    pdf.endpoint_row("GET", "/api/v1/inspections/{id}", "Detail with ticket & building")
    pdf.endpoint_row("POST", "/api/v1/inspections/{id}/photos", "Add photos to existing")

    pdf.sub_title("Briefing (2 endpoints)")
    pdf.endpoint_row("GET", "/api/v1/briefing/{id}/priorities", "Morning priorities (scored)")
    pdf.endpoint_row("PATCH", "/api/v1/briefing/{id}/tickets/{tid}/flag", "Toggle human flag")

    pdf.add_page()
    pdf.sub_title("Dashboard Analytics (9 endpoints)")
    pdf.endpoint_row("GET", "/api/v1/dashboard/summary", "Portfolio KPIs")
    pdf.endpoint_row("GET", "/api/v1/dashboard/map", "Buildings with lat/lng + risk for Leaflet")
    pdf.endpoint_row("GET", "/api/v1/dashboard/risk-trend", "6-month risk trend")
    pdf.endpoint_row("GET", "/api/v1/dashboard/liability-shield", "LEGAL_MOLD evidence completeness")
    pdf.endpoint_row("GET", "/api/v1/dashboard/vendor-accountability", "Vendor ghost rates")
    pdf.endpoint_row("GET", "/api/v1/dashboard/vendors", "List vendors")
    pdf.endpoint_row("POST", "/api/v1/dashboard/vendors", "Create vendor")
    pdf.endpoint_row("GET", "/api/v1/dashboard/vendors/{id}/deep-dive", "Vendor analysis")
    pdf.endpoint_row("POST", "/api/v1/dashboard/tickets/{id}/report", "Generate PDF report")

    pdf.sub_title("Dispatch & Tasks (8 endpoints)")
    pdf.endpoint_row("GET", "/api/v1/dispatch/inspectors", "List inspectors")
    pdf.endpoint_row("POST", "/api/v1/dispatch/inspectors", "Create inspector")
    pdf.endpoint_row("GET", "/api/v1/dispatch/caretakers", "List caretaker users")
    pdf.endpoint_row("PUT", "/api/v1/dispatch/buildings/{id}/caretakers", "Assign caretakers")
    pdf.endpoint_row("POST", "/api/v1/dispatch/tasks", "Create task (+ push notification)")
    pdf.endpoint_row("GET", "/api/v1/dispatch/tasks", "List tasks with filters")
    pdf.endpoint_row("PATCH", "/api/v1/dispatch/tasks/{id}/acknowledge", "Acknowledge task")
    pdf.endpoint_row("PATCH", "/api/v1/dispatch/tasks/{id}/status", "Update task status")

    pdf.sub_title("Auth & Organization (7 endpoints)")
    pdf.endpoint_row("POST", "/api/v1/auth/discover", "SSO discovery by email domain")
    pdf.endpoint_row("GET", "/api/v1/auth/me", "Current user profile")
    pdf.endpoint_row("GET", "/api/v1/organization", "Get org details (admin)")
    pdf.endpoint_row("PATCH", "/api/v1/organization", "Update org name/domain")
    pdf.endpoint_row("POST", "/api/v1/scim-admin/tokens", "Generate SCIM token")
    pdf.endpoint_row("GET", "/api/v1/scim-admin/tokens", "List SCIM tokens")
    pdf.endpoint_row("DEL", "/api/v1/scim-admin/tokens/{id}", "Revoke SCIM token")

    pdf.sub_title("SCIM 2.0 Provisioning (6 endpoints)")
    pdf.endpoint_row("GET", "/scim/v2/ServiceProviderConfig", "Service provider metadata")
    pdf.endpoint_row("POST", "/scim/v2/Users", "Create user (RFC 7644)")
    pdf.endpoint_row("GET", "/scim/v2/Users", "List users with filter")
    pdf.endpoint_row("GET", "/scim/v2/Users/{id}", "Get user")
    pdf.endpoint_row("PATCH", "/scim/v2/Users/{id}", "Patch user (active status)")
    pdf.endpoint_row("DEL", "/scim/v2/Users/{id}", "Deactivate user")

    # ── 5. MOBILE ──
    pdf.add_page()
    pdf.section_title("5. Mobile App (React Native / Expo)")

    pdf.sub_title("Screens")
    pdf.bullet("Login - Auth0/SSO login flow with org discovery")
    pdf.bullet("Morning Briefing - Top priority tickets with filter buttons (Open/Recurring/Flagged)")
    pdf.bullet("Buildings List - Assigned buildings with open ticket counts, sync indicators")
    pdf.bullet("Building Heatmap - SVG floor layout with risk-colored units, technical node overlay")
    pdf.bullet("Ticket Detail - Full ticket info with ghost context (previous inspections)")
    pdf.bullet("Inspection Form - Dynamic survey engine with category-specific manifests")
    pdf.bullet("Tasks - Dispatch task list with acknowledge/complete workflow")
    pdf.bullet("Sync Status - Data sync queue with offline/online detection")
    pdf.bullet("Onboarding - Pending tenant activation state")

    pdf.ln(2)
    pdf.sub_title("Survey Engine & Field Types")
    pdf.body_text(
        "Logic-gated inspection forms loaded from JSON manifests per category. Fields support "
        "conditional visibility based on other field values."
    )
    pdf.bullet("text, textarea, number, select, multiselect, date, checkbox")
    pdf.bullet("photo - Camera capture with optional pre-capture SVG guide modal")
    pdf.bullet("multipoint_scan - Standard point list or interactive SVG wall schematic")
    pdf.bullet("meter_reading - Water meter static test (instruction =>before/after readings)")
    pdf.bullet("instruction - Read-only info block with icon for pre-step guidance")

    pdf.ln(2)
    pdf.sub_title("Category-Specific Manifests")
    pdf.bullet("LEGAL_MOLD (v1.0.0) - Interactive moisture scan, photo guides, tenant interview")
    pdf.bullet("MEP_PLUMBING (v1.1.0) - Water meter static test, fixture inspection, actions")
    pdf.bullet("SAFETY_FIRE - Standard fire safety inspection")
    pdf.bullet("MEP_HEATING - Heating system inspection")
    pdf.bullet("MEP_ELECTRIC - Electrical inspection")
    pdf.bullet("General - Standard form for uncategorized tickets")

    pdf.ln(2)
    pdf.sub_title("Offline-First Architecture")
    pdf.body_text(
        "SQLite local storage with sync queue. Inspections, photos, and form data are cached "
        "locally and synced when connectivity is restored. Exponential backoff retry for failed "
        "uploads. Orange sync indicators on building cards when items are pending."
    )

    # ── 6. DASHBOARD ──
    pdf.add_page()
    pdf.section_title("6. Management Dashboard (React / Vite)")

    pdf.sub_title("Pages")
    pdf.bullet("Dashboard - KPI cards, risk trend chart (6-month), portfolio map, category breakdown")
    pdf.bullet("Buildings - Searchable list with risk heatmap coloring")
    pdf.bullet("Liability Shield - LEGAL_MOLD evidence tracker (inspection, moisture, photos, statement)")
    pdf.bullet("Vendors - Ghost rate accountability table with deep-dive modal per vendor")
    pdf.bullet("Ticket Detail - Full evidence view with ghost timeline, inspection history, PDF export")
    pdf.bullet("Settings - Org name/domain, SSO status badge, SCIM token management (generate/revoke)")
    pdf.bullet("Login - Auth0 redirect login")

    pdf.ln(2)
    pdf.sub_title("Key Components")
    pdf.bullet("KpiCard - Metric display with trend indicator")
    pdf.bullet("PortfolioMap - Leaflet map with risk-colored markers per building")
    pdf.bullet("RiskTrendOverlay - 6-month chart of new/ghost/avg-risk monthly")
    pdf.bullet("LiabilityShield - Evidence completion ring + LEGAL_MOLD case table")
    pdf.bullet("VendorTable - Sortable vendor accountability (ghost rate %)")
    pdf.bullet("VendorDeepDivePanel - Recurrence gap, ghost cost, alternatives analysis")
    pdf.bullet("QuickTaskModal - Dispatch task to caretaker from dashboard")
    pdf.bullet("DashboardLayout - Sidebar navigation + header + content area")

    # ── 7. DATABASE ──
    pdf.add_page()
    pdf.section_title("7. Database Schema")
    pdf.body_text("PostgreSQL with 14 Alembic migrations. 16 ORM models.")
    pdf.ln(2)

    widths = [45, 145]
    pdf.table_row(["Table", "Key Columns"], widths, bold=True)
    pdf.set_draw_color(200, 200, 200)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(2)
    tables = [
        ("buildings", "id, erp_id, address, risk_score, floor_count, lat/lng, org_id"),
        ("tickets", "id, building_id, description_clean, category, is_ghost, status, vendor_id, org_id"),
        ("raw_tickets", "id, source_system, raw_data (JSONB), content_hash, org_id"),
        ("inspections", "id, ticket_id, inspector_id, metadata_ (JSONB), photo_urls, notes"),
        ("organizations", "id, name, slug, auth0_org_id, domain, settings (JSONB), tenant_status"),
        ("users", "id, auth0_sub, email, role (enum), org_id, expo_push_token"),
        ("vendors", "id, name, contact_email, phone, specializations"),
        ("scim_tokens", "id, org_id, token_hash, is_active, expires_at"),
        ("dispatch_tasks", "id, building_id, assigned_to, title, priority, status, ticket_ids"),
        ("building_assignments", "id, user_id, building_id, org_id"),
        ("inspectors", "id, name, phone, email, org_id (legacy)"),
        ("role_mappings", "id, external_group, role, org_id, version"),
        ("custom_column_mappings", "id, org_id, source_column, canonical_field, confidence"),
    ]
    for name, cols in tables:
        pdf.table_row([name, cols], widths)

    pdf.ln(4)
    pdf.sub_title("Migrations (14)")
    migrations = [
        ("001", "Initial schema (buildings, tickets, raw_tickets, inspections)"),
        ("002", "Mobile support (floor_count, units_per_floor, human_flagged)"),
        ("003", "Dashboard support (lat/lng, vendors table, vendor_id FK)"),
        ("004", "Dispatch tasks (tasks table, TaskStatus/TaskPriority enums)"),
        ("005", "Auth & multi-tenancy (organizations, users, org_id FKs)"),
        ("006", "SCIM provisioning (scim_tokens table)"),
        ("007", "Hybrid auth (CARETAKER, AUDITOR, VIEWER roles)"),
        ("008", "Role expansion (MANAGER/INSPECTOR backward compat)"),
        ("009", "Role mappings (external_group =>role mapping table)"),
        ("010", "Building assignments (inspector-based)"),
        ("011", "Building assignments refactor (user-based)"),
        ("012", "Dispatch tasks refactor (user FK)"),
        ("013", "Expo push token on users"),
        ("014", "Custom column mappings for fuzzy CSV matching"),
    ]
    widths2 = [15, 175]
    for num, desc in migrations:
        pdf.table_row([num, desc], widths2)

    # ── 8. AUTH ──
    pdf.add_page()
    pdf.section_title("8. Authentication & Authorization")

    pdf.sub_title("Auth0 JWT Flow")
    pdf.bullet("RS256 token verification via JWKS endpoint (1-hour key cache)")
    pdf.bullet("Auto-provisioning: user created on first login")
    pdf.bullet("Org resolution: Auth0 org claim =>email domain match =>default org")
    pdf.bullet("Dev-mode bypass (auth_enabled=False) for local development")

    pdf.ln(2)
    pdf.sub_title("Role Resolution (Priority Order)")
    pdf.bullet("1. IdP group names matched directly as role values (e.g. 'admin' =>ADMIN)")
    pdf.bullet("2. DB role_mappings lookup (e.g. 'AD_Managers' =>PM)")
    pdf.bullet("3. Direct role claim fallback from JWT")
    pdf.bullet("4. Default: VIEWER")

    pdf.ln(2)
    pdf.sub_title("RBAC Enforcement")
    pdf.body_text(
        "Type-safe dependency injection at endpoint layer. AdminUser, PMUser, CaretakerUser, "
        "AuditorUser type aliases enforce minimum role level. Caretakers see only assigned buildings."
    )

    pdf.ln(2)
    pdf.sub_title("SCIM 2.0 Provisioning")
    pdf.bullet("RFC 7643/7644 compliant user provisioning at /scim/v2/Users")
    pdf.bullet("Bearer token auth (salted SHA-256 hash, max 2 active per org)")
    pdf.bullet("Supports Create, Read, List (with filter), Patch (active), Delete (deactivate)")
    pdf.bullet("Optional token expiration for zero-downtime rotation")

    # ── 9. COMPLIANCE ──
    pdf.add_page()
    pdf.section_title("9. Compliance & Audit Trail")

    pdf.sub_title("Audit Vault")
    pdf.body_text(
        "Original uploaded files are archived to a cold vault at ingestion time. "
        "Supports local filesystem (aiofiles) and S3 (aioboto3) backends. "
        "Files stored at {vault_dir}/{org_id}/{date}/{uuid}_{filename}. "
        "Configurable retention period with cron-compatible cleanup script."
    )

    pdf.ln(2)
    pdf.sub_title("Immutable Raw Tickets")
    pdf.body_text(
        "Every ingested ticket creates a RawTicket record with the original unmodified data "
        "(JSONB), source system, content hash, and raw text. This provides a complete audit "
        "trail from ERP export to normalized ticket."
    )

    pdf.ln(2)
    pdf.sub_title("Liability Shield")
    pdf.body_text(
        "LEGAL_MOLD cases are tracked with evidence completeness scoring across 4 criteria: "
        "inspection completed, moisture reading taken, photos captured, and tenant statement "
        "recorded. The dashboard displays a completion ring and case-by-case breakdown to "
        "ensure legal defensibility."
    )

    # ── 10. TESTING ──
    pdf.section_title("10. Test Coverage")
    pdf.body_text("361 tests passing across 28 test files. SQLite in-memory for unit tests.")
    pdf.ln(2)

    test_categories = [
        ("ERP Detection & Mapping", "15 tests - Signature detection for all 6 ERP systems, column mapping"),
        ("Fuzzy Column Matcher", "8 tests - Exact/close/unrecognized matching, threshold behavior"),
        ("Aareon XML Parser", "6 tests - Valid, namespaced, empty, malformed XML handling"),
        ("Building ID Validation", "7 tests - Coverage threshold, boundary cases"),
        ("Audit Vault", "7 tests - Store/retrieve roundtrip, cleanup, key format"),
        ("Auth & RBAC", "~40 tests - JWT, role resolution, auto-provisioning, role mappings"),
        ("SCIM 2.0", "~37 tests - CRUD, token auth, filtering, RFC compliance"),
        ("Briefing API", "~12 tests - Priority scoring, category weights, flag toggle"),
        ("Dashboard API", "18 tests - KPIs, map, liability, vendor endpoints"),
        ("Buildings API", "~15 tests - List, detail, heatmap, assignments"),
        ("Dispatch API", "~20 tests - Tasks, inspectors, caretakers, acknowledgment"),
        ("NLP & Ghost", "~30 tests - Normalizer, ghost detector, German edge cases, PII"),
        ("CSV Ingestion", "~20 tests - End-to-end pipeline, encoding, delimiter detection"),
        ("Inspections & File Upload", "~15 tests - CRUD, multipart, photo upload"),
        ("Organization & Settings", "6 tests - Org settings CRUD, permissions"),
    ]
    for name, desc in test_categories:
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(40, 40, 40)
        pdf.cell(55, 5.5, name)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(80, 80, 80)
        pdf.cell(0, 5.5, desc)
        pdf.ln(6)

    # ── OUTPUT ──
    output_path = Path(__file__).resolve().parent.parent / "baukweli_feature_report.pdf"
    pdf.output(str(output_path))
    print(f"Report written to: {output_path}")
    return output_path


if __name__ == "__main__":
    build_report()
