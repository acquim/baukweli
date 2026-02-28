"""Seed the database with mock property data assigned to the Akilitech org.

The Baukweli platform org is created by migration 005 and marked as
is_platform=True by migration 017.  This script:
  1. Wipes all tenant data and users (keeps platform org)
  2. Creates the Akilitech tenant org
  3. Seeds buildings, vendors, tickets, and inspections under Akilitech
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta

from sqlalchemy import text

from src.core.database import AsyncSessionLocal
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.organization import Organization
from src.models.vendor import Vendor

# Akilitech org
AKILITECH_ORG_ID = uuid.UUID("00000000-0000-4000-a000-000000000090")

# Fixed vendor UUIDs
VENDOR_ROHRFREI = uuid.UUID("c3d4e5f6-a7b8-9012-cdef-123456789012")
VENDOR_ELEKTRO = uuid.UUID("d4e5f6a7-b8c9-0123-def0-234567890123")
VENDOR_BAUWERKE = uuid.UUID("e5f6a7b8-c9d0-1234-ef01-345678901234")
VENDOR_SCHIMMELEX = uuid.UUID("f6a7b8c9-d0e1-2345-f012-456789012345")

# Inspector placeholders
INSPECTOR_1 = uuid.UUID("a1b2c3d4-e5f6-7890-abcd-ef1234567890")
INSPECTOR_2 = uuid.UUID("b2c3d4e5-f6a7-8901-bcde-f12345678901")

NOW = datetime.utcnow()


def days_ago(n: int) -> datetime:
    return NOW - timedelta(days=n)


BUILDINGS = [
    {
        "erp_id": "IW24-1001",
        "address": "Schillerstraße 12, 10625 Berlin",
        "risk_score": 72.5,
        "floor_count": 5,
        "units_per_floor": 4,
        "latitude": 52.5075,
        "longitude": 13.3211,
    },
    {
        "erp_id": "IW24-1002",
        "address": "Goethestraße 45, 10625 Berlin",
        "risk_score": 35.0,
        "floor_count": 4,
        "units_per_floor": 3,
        "latitude": 52.5120,
        "longitude": 13.3300,
    },
    {
        "erp_id": "IW24-1003",
        "address": "Mozartweg 8, 12047 Berlin",
        "risk_score": 88.0,
        "floor_count": 6,
        "units_per_floor": 4,
        "latitude": 52.4870,
        "longitude": 13.4230,
    },
    {
        "erp_id": "HF-2001",
        "address": "Bachstraße 22, 10555 Berlin",
        "risk_score": 15.0,
        "floor_count": 3,
        "units_per_floor": 2,
        "latitude": 52.5230,
        "longitude": 13.3390,
    },
    {
        "erp_id": "HF-2002",
        "address": "Kantstraße 99, 10627 Berlin",
        "risk_score": 55.0,
        "floor_count": 5,
        "units_per_floor": 3,
        "latitude": 52.5060,
        "longitude": 13.3150,
    },
]

VENDORS = [
    {
        "id": VENDOR_ROHRFREI,
        "name": "Rohrfrei GmbH",
        "contact_email": "service@rohrfrei-berlin.de",
        "phone": "+49 30 5551234",
        "specializations": ["MEP_PLUMBING", "MEP_HEATING"],
    },
    {
        "id": VENDOR_ELEKTRO,
        "name": "Elektro-Schmidt AG",
        "contact_email": "info@elektro-schmidt.de",
        "phone": "+49 30 5555678",
        "specializations": ["MEP_ELECTRIC", "SAFETY_FIRE"],
    },
    {
        "id": VENDOR_BAUWERKE,
        "name": "Bauwerke Fassade & Dach",
        "contact_email": "kontakt@bauwerke-fd.de",
        "phone": "+49 30 5559012",
        "specializations": ["STRUCTURAL_FACADE", "STRUCTURAL_ROOF"],
    },
    {
        "id": VENDOR_SCHIMMELEX,
        "name": "SchimmelEx Sanierung",
        "contact_email": "einsatz@schimmelex.de",
        "phone": "+49 30 5553456",
        "specializations": ["LEGAL_MOLD"],
    },
]

# Tickets per building index:
# (raw_text, description_clean, category_raw, category, unit_id, status, is_ghost, ghost_related_ids, human_flagged, days_ago, vendor_id)
from src.models.ticket import TicketStatus

TICKETS = {
    0: [  # Schillerstraße - high risk building
        (
            "Starke Schimmelbildung im Bad, Wand komplett schwarz. Mieter droht mit Mietminderung.",
            "Starke Schimmelbildung im Bad, Wand schwarz. Mieter droht mit Mietminderung.",
            "Schimmel", "LEGAL_MOLD", "301", TicketStatus.ASSIGNED, True, None, True, 5, VENDOR_SCHIMMELEX,
        ),
        (
            "Schimmelflecken an der Decke im Schlafzimmer, ca. 30x30cm.",
            "Schimmelflecken an der Decke im Schlafzimmer.",
            "Schimmel", "LEGAL_MOLD", "301", TicketStatus.DETECTED, True, None, False, 45, VENDOR_SCHIMMELEX,
        ),
        (
            "Wasserschaden durch undichten Heizkörper in Küche. Wasser tropft auf Parkett.",
            "Wasserschaden durch undichten Heizkörper in Küche. Wasser tropft auf Parkett.",
            "Heizung", "MEP_HEATING", "204", TicketStatus.INSPECTED, False, None, False, 12, VENDOR_ROHRFREI,
        ),
        (
            "Aufzug bleibt regelmäßig im 3. OG stecken. Bereits dritter Vorfall diesen Monat.",
            "Aufzug bleibt regelmäßig im 3. OG stecken. Dritter Vorfall diesen Monat.",
            "Aufzug", "MEP_ELEVATOR", None, TicketStatus.ASSIGNED, True, None, True, 3, None,
        ),
        (
            "Steckdose in Flur funkelt beim Einstecken. Brandgefahr!",
            "Steckdose in Flur funkelt beim Einstecken. Brandgefahr.",
            "Elektro", "SAFETY_FIRE", "102", TicketStatus.DETECTED, False, None, True, 1, VENDOR_ELEKTRO,
        ),
        (
            "Toilettenspülung läuft permanent. Wasserverschwendung.",
            "Toilettenspülung läuft permanent.",
            "Sanitär", "MEP_PLUMBING", "405", TicketStatus.RESOLVED, False, None, False, 30, VENDOR_ROHRFREI,
        ),
    ],
    1: [  # Goethestraße - low-medium risk
        (
            "Fassadenriss an der Nordseite, ca. 2m lang. Sichtbar vom Hof.",
            "Fassadenriss an der Nordseite, ca. 2m lang.",
            "Fassade", "STRUCTURAL_FACADE", None, TicketStatus.ASSIGNED, False, None, False, 20, VENDOR_BAUWERKE,
        ),
        (
            "Heizung in Wohnzimmer wird nicht warm. Entlüften hat nicht geholfen.",
            "Heizung in Wohnzimmer wird nicht warm. Entlüften hilft nicht.",
            "Heizung", "MEP_HEATING", "203", TicketStatus.DETECTED, False, None, False, 8, VENDOR_ROHRFREI,
        ),
    ],
    2: [  # Mozartweg - highest risk
        (
            "Massiver Wassereintritt durch Dach in Dachgeschosswohnung. Eimer stehen überall.",
            "Massiver Wassereintritt durch Dach in DG-Wohnung.",
            "Dach", "STRUCTURAL_ROOF", "601", TicketStatus.ASSIGNED, False, None, True, 2, VENDOR_BAUWERKE,
        ),
        (
            "Schimmel hinter Einbauschrank entdeckt. Großflächiger Befall ca. 2qm. Gesundheitsgefahr.",
            "Schimmel hinter Einbauschrank. Großflächiger Befall ca. 2qm. Gesundheitsgefahr.",
            "Schimmel", "LEGAL_MOLD", "304", TicketStatus.DETECTED, True, None, True, 7, VENDOR_SCHIMMELEX,
        ),
        (
            "Schimmel im Keller Lagerraum. Feuchtigkeitsschaden an der Wand.",
            "Schimmel im Keller Lagerraum. Feuchtigkeitsschaden.",
            "Schimmel", "LEGAL_MOLD", "B1-01", TicketStatus.DETECTED, True, None, False, 60, VENDOR_SCHIMMELEX,
        ),
        (
            "Brandmelder in Treppenhaus piept seit 3 Tagen. Batterie leer?",
            "Brandmelder in Treppenhaus piept seit 3 Tagen.",
            "Brandschutz", "SAFETY_FIRE", None, TicketStatus.RESOLVED, False, None, False, 15, VENDOR_ELEKTRO,
        ),
        (
            "Rohrbruch im Badezimmer. Wasser läuft in darunterliegende Wohnung.",
            "Rohrbruch im Badezimmer. Wasser läuft in Wohnung darunter.",
            "Sanitär", "MEP_PLUMBING", "502", TicketStatus.ASSIGNED, False, None, True, 1, VENDOR_ROHRFREI,
        ),
        (
            "Elektrischer Durchlauferhitzer defekt. Kein Warmwasser seit gestern.",
            "Durchlauferhitzer defekt. Kein Warmwasser.",
            "Elektro", "MEP_ELECTRIC", "203", TicketStatus.DETECTED, False, None, False, 4, VENDOR_ELEKTRO,
        ),
        (
            "Feuchtigkeit an Kellerwand breitet sich aus. Zusammenhang mit Schimmelbefall möglich.",
            "Feuchtigkeit an Kellerwand. Zusammenhang mit Schimmelbefall möglich.",
            "Schimmel", "LEGAL_MOLD", "B1-02", TicketStatus.ASSIGNED, True, None, False, 30, VENDOR_SCHIMMELEX,
        ),
    ],
    3: [  # Bachstraße - low risk
        (
            "Klingelanlage am Haupteingang defekt. Kein Summer.",
            "Klingelanlage am Haupteingang defekt.",
            "Elektro", "MEP_ELECTRIC", None, TicketStatus.RESOLVED, False, None, False, 40, VENDOR_ELEKTRO,
        ),
    ],
    4: [  # Kantstraße - medium risk
        (
            "Aufzug defekt seit Montag. Ältere Bewohner im 4. OG betroffen.",
            "Aufzug defekt seit Montag. Ältere Bewohner betroffen.",
            "Aufzug", "MEP_ELEVATOR", None, TicketStatus.ASSIGNED, False, None, True, 6, None,
        ),
        (
            "Heizungsanlage macht laute Klopfgeräusche. Mehrere Mieter beschweren sich.",
            "Heizungsanlage macht laute Klopfgeräusche. Mehrere Beschwerden.",
            "Heizung", "MEP_HEATING", None, TicketStatus.DETECTED, True, None, False, 10, VENDOR_ROHRFREI,
        ),
        (
            "Wasserfleck an Decke in Wohnzimmer. Kommt von oben.",
            "Wasserfleck an Decke in Wohnzimmer.",
            "Sanitär", "MEP_PLUMBING", "302", TicketStatus.INSPECTED, False, None, False, 18, VENDOR_ROHRFREI,
        ),
    ],
}

# Inspections: (ticket_building_idx, ticket_idx, inspector, notes, metadata, days_ago)
INSPECTIONS = [
    (0, 0, INSPECTOR_1,
     "Schimmelbefall bestätigt. Feuchtigkeitsmessung durchgeführt. Wand muss getrocknet und saniert werden.",
     {"severity": "high", "moisture_level": "critical", "area_sqm": 1.5, "mold_type": "black_mold"}, 3),
    (0, 2, INSPECTOR_1,
     "Heizkörperventil undicht. Parkett auf ca. 1qm beschädigt. Ventiltausch und Parkettausbesserung nötig.",
     {"severity": "medium", "moisture_level": "high", "estimated_cost": 850}, 10),
    (0, 5, INSPECTOR_2,
     "Spülkasten-Dichtung erneuert. Problem behoben.",
     {"severity": "low", "repair_completed": True}, 25),
    (2, 3, INSPECTOR_1,
     "Batterie im Brandmelder gewechselt. Alle Melder im Treppenhaus geprüft.",
     {"severity": "low", "repair_completed": True, "devices_checked": 6}, 13),
    (4, 2, INSPECTOR_2,
     "Decke geöffnet. Ursache: undichte Silikonfuge in Bad darüber. Silikon erneuert, Decke muss neu verputzt werden.",
     {"severity": "medium", "moisture_level": "moderate", "follow_up_needed": True}, 14),
]


async def seed():
    async with AsyncSessionLocal() as session:
        # ------------------------------------------------------------------
        # 1. Wipe all tenant data (keep platform org)
        # ------------------------------------------------------------------
        print("Clearing all data...")
        await session.execute(text("DELETE FROM audit_log"))
        await session.execute(text("DELETE FROM dispatch_tasks"))
        await session.execute(text("DELETE FROM building_assignments"))
        await session.execute(text("DELETE FROM inspections"))
        await session.execute(text("DELETE FROM tickets"))
        await session.execute(text("DELETE FROM raw_tickets"))
        await session.execute(text("DELETE FROM vendors"))
        await session.execute(text("DELETE FROM buildings"))
        await session.execute(text("DELETE FROM role_mappings"))
        await session.execute(text("DELETE FROM scim_tokens"))
        await session.execute(text("DELETE FROM custom_column_mappings"))
        # Preserve Akilitech users — they are auto-provisioned via Auth0 login
        # and the org is recreated with the same UUID, so FKs stay valid.
        await session.execute(
            text("DELETE FROM users WHERE org_id != :keep_org"),
            {"keep_org": str(AKILITECH_ORG_ID)},
        )
        await session.execute(
            text("DELETE FROM organizations WHERE is_platform = false")
        )
        await session.commit()

        # Verify platform org
        result = await session.execute(
            text("SELECT name, slug, is_platform FROM organizations WHERE slug = 'baukweli'")
        )
        row = result.first()
        if row:
            print(f"Platform org: {row[0]} (slug={row[1]}, is_platform={row[2]})")
        else:
            print("WARNING: No platform org found. Run migrations first (alembic upgrade head).")
            return

        # ------------------------------------------------------------------
        # 2. Create the Akilitech tenant org
        # ------------------------------------------------------------------
        org = Organization(
            id=AKILITECH_ORG_ID,
            name="Akilitech",
            slug="akilitech",
            auth0_org_id="org_W4TBMWPfzApCnu0k",
            domain="akilitech.com",
            tenant_status="active",
        )
        session.add(org)
        await session.flush()
        print(f"Created tenant org: {org.name} (slug={org.slug}, domain={org.domain})")

        # Set Auth0 org ID on the Baukweli platform org
        await session.execute(
            text("UPDATE organizations SET auth0_org_id = :auth0_id WHERE slug = 'baukweli' AND auth0_org_id IS NULL"),
            {"auth0_id": "org_ZbKv7fqB8RX8CGBv"},
        )
        await session.flush()

        org_id = AKILITECH_ORG_ID

        # ------------------------------------------------------------------
        # 3. Create vendors
        # ------------------------------------------------------------------
        vendor_objs = []
        for v in VENDORS:
            vendor = Vendor(**v, org_id=org_id)
            session.add(vendor)
            vendor_objs.append(vendor)
        await session.flush()
        print(f"Created {len(vendor_objs)} vendors")

        # ------------------------------------------------------------------
        # 4. Create buildings
        # ------------------------------------------------------------------
        building_objs = []
        for b in BUILDINGS:
            building = Building(**b, org_id=org_id)
            session.add(building)
            building_objs.append(building)
        await session.flush()
        print(f"Created {len(building_objs)} buildings")

        # ------------------------------------------------------------------
        # 5. Create tickets (raw SQL for enum casting)
        # ------------------------------------------------------------------
        ticket_objs = {}  # (building_idx, ticket_idx) -> ticket_id
        total_tickets = 0
        for building_idx, tickets in TICKETS.items():
            for ticket_idx, t in enumerate(tickets):
                (raw_text, desc, cat_raw, category, unit_id, status,
                 is_ghost, ghost_ids, human_flagged, age, vendor_id) = t

                ticket_id = uuid.uuid4()

                # Link ghost tickets to earlier ones in same building
                ghost_related = None
                if is_ghost and ticket_idx > 0:
                    prev_key = (building_idx, 0)
                    if prev_key in ticket_objs:
                        ghost_related = [str(ticket_objs[prev_key])]

                await session.execute(
                    text("""
                        INSERT INTO tickets (id, building_id, raw_text, description_clean,
                            category_raw, category, unit_id, status, is_ghost,
                            ghost_related_ids, human_flagged, vendor_id, org_id,
                            ticket_created_at, created_at, updated_at)
                        VALUES (:id, :building_id, :raw_text, :desc,
                            :cat_raw, :category, :unit_id,
                            CAST(:status AS ticketstatus), :is_ghost,
                            CAST(:ghost_related AS jsonb), :human_flagged, :vendor_id,
                            :org_id, :ticket_created_at, :created_at, :updated_at)
                    """),
                    {
                        "id": ticket_id,
                        "building_id": building_objs[building_idx].id,
                        "raw_text": raw_text,
                        "desc": desc,
                        "cat_raw": cat_raw,
                        "category": category,
                        "unit_id": unit_id,
                        "status": status.value,
                        "is_ghost": is_ghost,
                        "ghost_related": json.dumps(ghost_related) if ghost_related else None,
                        "human_flagged": human_flagged,
                        "vendor_id": vendor_id,
                        "org_id": org_id,
                        "ticket_created_at": days_ago(age),
                        "created_at": NOW,
                        "updated_at": NOW,
                    },
                )
                ticket_objs[(building_idx, ticket_idx)] = ticket_id
                total_tickets += 1

        print(f"Created {total_tickets} tickets")

        # ------------------------------------------------------------------
        # 6. Create inspections
        # ------------------------------------------------------------------
        total_inspections = 0
        for (b_idx, t_idx, inspector, notes, metadata, age) in INSPECTIONS:
            ticket_id = ticket_objs[(b_idx, t_idx)]
            inspection = Inspection(
                ticket_id=ticket_id,
                inspector_id=inspector,
                notes=notes,
                metadata_=metadata,
                created_at=days_ago(age),
                org_id=org_id,
            )
            session.add(inspection)
            total_inspections += 1

        await session.commit()
        print(f"Created {total_inspections} inspections")

        # ------------------------------------------------------------------
        # Summary
        # ------------------------------------------------------------------
        print("\nAkilitech users preserved (auto-provisioned via Auth0 login).")
        print("\n--- Buildings (Akilitech) ---")
        for i, b in enumerate(building_objs):
            ticket_count = len(TICKETS.get(i, []))
            ghost_count = sum(1 for t in TICKETS.get(i, []) if t[6])
            print(f"  {b.erp_id} | {b.address} | {ticket_count} tickets ({ghost_count} ghost) | risk: {b.risk_score}")

        print("\n--- Vendors (Akilitech) ---")
        for v in VENDORS:
            vendor_ticket_count = sum(
                1 for tickets in TICKETS.values()
                for t in tickets if t[10] == v["id"]
            )
            ghost_count = sum(
                1 for tickets in TICKETS.values()
                for t in tickets if t[10] == v["id"] and t[6]
            )
            print(f"  {v['name']} | {vendor_ticket_count} tickets ({ghost_count} ghost)")

        print("\nTip: run 'python -m src.sync' to pull Auth0 users (or wait for background sync).")
        print("\nSeed complete!")


if __name__ == "__main__":
    asyncio.run(seed())
