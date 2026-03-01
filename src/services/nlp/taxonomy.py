"""German maintenance category taxonomy with keyword weights."""

from enum import Enum


class MaintenanceCategory(str, Enum):
    """Normalized maintenance categories."""

    MEP_PLUMBING = "MEP_PLUMBING"
    MEP_HEATING = "MEP_HEATING"
    MEP_ELECTRIC = "MEP_ELECTRIC"
    MEP_ELEVATOR = "MEP_ELEVATOR"
    STRUCTURAL_ROOF = "STRUCTURAL_ROOF"
    STRUCTURAL_FACADE = "STRUCTURAL_FACADE"
    SAFETY_FIRE = "SAFETY_FIRE"
    LEGAL_MOLD = "LEGAL_MOLD"
    UNKNOWN = "UNKNOWN"


# Priority order for conflict resolution (higher priority first)
CATEGORY_PRIORITY = {
    MaintenanceCategory.LEGAL_MOLD: 100,  # Legal implications - highest priority
    MaintenanceCategory.SAFETY_FIRE: 90,  # Safety critical
    MaintenanceCategory.MEP_PLUMBING: 70,  # Infrastructure damage potential
    MaintenanceCategory.MEP_HEATING: 60,
    MaintenanceCategory.MEP_ELECTRIC: 60,
    MaintenanceCategory.MEP_ELEVATOR: 50,
    MaintenanceCategory.STRUCTURAL_ROOF: 40,
    MaintenanceCategory.STRUCTURAL_FACADE: 40,
    MaintenanceCategory.UNKNOWN: 0,
}

# German keyword weights by category
# Format: keyword -> base_weight
# Effective weight = base_weight + (len(keyword) * 0.1)
CATEGORY_KEYWORDS: dict[MaintenanceCategory, dict[str, float]] = {
    MaintenanceCategory.LEGAL_MOLD: {
        # Core mold terms
        "schimmel": 10.0,
        "schimmelbildung": 15.0,
        "schimmelpilz": 14.0,
        "schimmelbefall": 15.0,
        "schimmelfleck": 12.0,
        # Legal/financial implications
        "mietminderung": 12.0,
        "gesundheitsgefahr": 14.0,
        "gesundheitsschädlich": 15.0,
        # Moisture-related (often precursor to mold)
        "feucht": 6.0,
        "feuchtigkeit": 8.0,
        "feuchtigkeitsschaden": 10.0,
        "nässe": 6.0,
        "nass": 5.0,
        "stockflecken": 10.0,
        "modergeruch": 10.0,
        # Drying equipment (follow-up to water/mold damage)
        "bautrocknung": 12.0,
        "bautrockner": 12.0,
        "trocknungsgerät": 12.0,
        "trocknung": 8.0,
        # English (Casavi)
        "moisture": 10.0,
        "mold": 10.0,
        "mould": 10.0,
        "damp": 6.0,
        "water damage": 10.0,
    },
    MaintenanceCategory.MEP_PLUMBING: {
        # Drainage issues
        "abwasser": 12.0,
        "abwasserrückstau": 15.0,
        "rückstau": 12.0,
        "verstopfung": 10.0,
        "verstopft": 8.0,
        "abfluss": 8.0,
        "kanalisation": 10.0,
        # Pipe issues
        "rohrbruch": 12.0,
        "rohrleck": 10.0,
        "wasserrohr": 10.0,
        "rohr": 6.0,
        "leitung": 5.0,
        "leck": 6.0,
        "undicht": 6.0,
        "undichtigkeit": 8.0,
        # Water damage
        "wasserschaden": 12.0,
        "wasseraustritt": 10.0,
        # Fixtures
        "toilette": 8.0,
        "wc": 5.0,
        "waschbecken": 8.0,
        "badewanne": 8.0,
        "dusche": 7.0,
        "armatur": 7.0,
        "wasserhahn": 8.0,
        "spülung": 7.0,
        "siphon": 7.0,
        # Grundleitung (main drain line)
        "grundleitung": 12.0,
        # English (Casavi)
        "plumbing": 10.0,
        "pipe": 6.0,
        "drain": 8.0,
        "leak": 8.0,
        "toilet": 8.0,
        "faucet": 8.0,
    },
    MaintenanceCategory.MEP_HEATING: {
        # Heating system
        "heizung": 8.0,
        "heizungsanlage": 12.0,
        "heizkörper": 10.0,
        "heizkessel": 10.0,
        "heizungspumpe": 10.0,
        "heizkreislauf": 10.0,
        # Temperature control
        "thermostat": 8.0,
        "thermostatventil": 12.0,
        "raumtemperatur": 8.0,
        "kalt": 4.0,
        "warm": 3.0,
        # Hot water
        "warmwasser": 10.0,
        "warmwasserversorgung": 12.0,
        "boiler": 8.0,
        "durchlauferhitzer": 12.0,
        # Radiator issues
        "entlüften": 8.0,
        "gluckert": 7.0,
        "gluckern": 7.0,
        # English (Casavi)
        "radiator": 10.0,
        "heating": 8.0,
        "heat": 5.0,
        "cold": 4.0,
    },
    MaintenanceCategory.MEP_ELECTRIC: {
        # General electrical
        "strom": 6.0,
        "stromausfall": 10.0,
        "elektrik": 8.0,
        "elektrisch": 6.0,
        "elektroinstallation": 12.0,
        # Fixtures
        "steckdose": 8.0,
        "schalter": 6.0,
        "lichtschalter": 10.0,
        "sicherung": 8.0,
        "sicherungskasten": 12.0,
        "fi-schalter": 10.0,
        # Lighting
        "licht": 5.0,
        "beleuchtung": 8.0,
        "lampe": 6.0,
        "flackern": 8.0,
        "flackert": 7.0,
        "flackernd": 8.0,
        # Safety
        "kurzschluss": 10.0,
        "kabelbrand": 12.0,
        "stromschlag": 10.0,
        "lose": 4.0,  # "lose Steckdose"
        # E-Check (periodic electrical safety inspection)
        "e-check": 12.0,
        "echeck": 10.0,
        # Appliance connections
        "herdanschluss": 10.0,
        "herd": 6.0,
        # ERP raw category codes
        "elek": 8.0,
        "ele": 6.0,
        # English (Casavi)
        "electrical": 10.0,
        "outlet": 8.0,
        "sparking": 10.0,
        "socket": 8.0,
        "wiring": 8.0,
        "circuit": 8.0,
    },
    MaintenanceCategory.MEP_ELEVATOR: {
        "aufzug": 10.0,
        "fahrstuhl": 10.0,
        "lift": 8.0,
        "aufzugsanlage": 12.0,
        "aufzugstür": 10.0,
        "aufzugsschacht": 12.0,
        "kabine": 6.0,
        "stockwerk": 4.0,
        "etage": 4.0,
        "steckengeblieben": 10.0,
        "eingeschlossen": 8.0,
        # English (Casavi)
        "elevator": 10.0,
    },
    MaintenanceCategory.STRUCTURAL_ROOF: {
        # Roof elements
        "dach": 8.0,
        "dachdecker": 10.0,
        "dachziegel": 12.0,
        "dachrinne": 15.0,  # High weight - often root cause of water damage
        "fallrohr": 10.0,
        "dachfenster": 10.0,
        "dachboden": 8.0,
        "dachstuhl": 10.0,
        "dachabdichtung": 12.0,
        # Damage types
        "regenwasser": 10.0,
        "einregnen": 12.0,
        "wassereintritt": 10.0,
        "decke": 6.0,  # ceiling - often indicates roof issues
        "regen": 5.0,
        # Storm damage
        "sturmschaden": 12.0,
        "ziegel": 8.0,
        # Insulation
        "dämmung": 8.0,
        "dachdämmung": 12.0,
        # English (Casavi)
        "roof": 10.0,
        "gutter": 10.0,
        "storm damage": 12.0,
    },
    MaintenanceCategory.STRUCTURAL_FACADE: {
        # Facade elements
        "fassade": 10.0,
        "fassadenschaden": 12.0,
        "außenwand": 10.0,
        "putz": 6.0,
        "verputz": 8.0,
        "außenputz": 10.0,
        "klinker": 8.0,
        # Damage types
        "riss": 6.0,
        "risse": 7.0,
        "abplatzen": 8.0,
        "abblättern": 8.0,
        "absanden": 8.0,
        # Painting / cosmetic repair (closest structural category)
        "anstrich": 8.0,
        "malerarbeit": 10.0,
        "touch-up": 8.0,
        "painting": 8.0,
        # ERP raw category codes
        "mal": 6.0,
        # Insulation
        "wärmedämmung": 12.0,
        "wdvs": 8.0,  # Wärmedämmverbundsystem
        # English (Casavi)
        "facade": 10.0,
        "plaster": 8.0,
        "crack": 6.0,
    },
    MaintenanceCategory.SAFETY_FIRE: {
        # Fire safety
        "brand": 10.0,
        "feuer": 10.0,
        "rauch": 8.0,
        "rauchmelder": 12.0,
        "brandmelder": 12.0,
        "brandschutz": 14.0,
        "brandschutztür": 16.0,
        "feuerlöscher": 14.0,
        "fluchtweg": 12.0,
        "notausgang": 12.0,
        "notbeleuchtung": 14.0,
        # Alarms
        "fehlalarm": 10.0,
        "alarm": 8.0,
        "sirene": 8.0,
        # Electrical fire risk
        "schmorbrand": 15.0,
        "kabelbrand": 18.0,  # High priority - immediate fire risk
        "brandgeruch": 14.0,
        "brandgefahr": 16.0,
        # English (Casavi)
        "fire": 10.0,
        "smoke detector": 12.0,
        "fire extinguisher": 14.0,
        "emergency exit": 12.0,
    },
}

# Related categories for ghost detection
RELATED_CATEGORIES: dict[MaintenanceCategory, set[MaintenanceCategory]] = {
    MaintenanceCategory.MEP_PLUMBING: {
        MaintenanceCategory.MEP_PLUMBING,
        MaintenanceCategory.LEGAL_MOLD,  # Plumbing leaks can cause mold
    },
    MaintenanceCategory.LEGAL_MOLD: {
        MaintenanceCategory.LEGAL_MOLD,
        MaintenanceCategory.MEP_PLUMBING,
        MaintenanceCategory.STRUCTURAL_ROOF,
        MaintenanceCategory.STRUCTURAL_FACADE,
    },
    MaintenanceCategory.MEP_HEATING: {MaintenanceCategory.MEP_HEATING},
    MaintenanceCategory.MEP_ELECTRIC: {
        MaintenanceCategory.MEP_ELECTRIC,
        MaintenanceCategory.SAFETY_FIRE,
    },
    MaintenanceCategory.MEP_ELEVATOR: {MaintenanceCategory.MEP_ELEVATOR},
    MaintenanceCategory.STRUCTURAL_ROOF: {
        MaintenanceCategory.STRUCTURAL_ROOF,
        MaintenanceCategory.LEGAL_MOLD,
    },
    MaintenanceCategory.STRUCTURAL_FACADE: {
        MaintenanceCategory.STRUCTURAL_FACADE,
        MaintenanceCategory.LEGAL_MOLD,
    },
    MaintenanceCategory.SAFETY_FIRE: {
        MaintenanceCategory.SAFETY_FIRE,
        MaintenanceCategory.MEP_ELECTRIC,
    },
    MaintenanceCategory.UNKNOWN: {MaintenanceCategory.UNKNOWN},
}


def get_related_categories(category: MaintenanceCategory) -> set[MaintenanceCategory]:
    """Get categories that are related for ghost detection purposes."""
    return RELATED_CATEGORIES.get(category, {category})


def are_categories_related(cat1: MaintenanceCategory, cat2: MaintenanceCategory) -> bool:
    """Check if two categories are related for ghost detection."""
    return cat2 in get_related_categories(cat1) or cat1 in get_related_categories(cat2)
