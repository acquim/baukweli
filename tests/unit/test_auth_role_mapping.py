"""Tests for IdP role/group claim → Baukweli role mapping in auth.py."""

import uuid
from unittest.mock import patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.organization import Organization
from src.models.role_mapping import RoleMapping
from src.models.user import User, UserRole


@pytest_asyncio.fixture
async def default_org(async_session: AsyncSession):
    """Create an org that matches test email domains (example.com).

    Includes a seed user so that auto-provisioned test users are NOT
    the first user (first user always gets ADMIN).
    """
    org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000080"),
        name="Example Org",
        slug="example",
        domain="example.com",
    )
    async_session.add(org)
    await async_session.flush()
    # Seed user so new test users aren't the first in the org
    seed_user = User(
        auth0_sub="auth0|seed-user",
        email="seed@example.com",
        name="Seed User",
        role=UserRole.ADMIN,
        org_id=org.id,
        is_active=True,
    )
    async_session.add(seed_user)
    await async_session.flush()
    return org


def _make_credentials(token: str = "fake-jwt"):
    """Create a mock HTTPAuthorizationCredentials."""
    from fastapi.security import HTTPAuthorizationCredentials

    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def _patch_settings_and_verify(payload: dict):
    """Return context managers that mock settings (auth_enabled=True) and verify_token."""
    settings_mock = patch(
        "src.core.auth.get_settings",
        return_value=type("S", (), {
            "auth_enabled": True,
            "auth0_claim_namespace": "https://baukweli.com/",
            "auth0_domain": "",
            "auth0_client_secret": "",
        })(),
    )
    verify_mock = patch(
        "src.core.security.verify_token",
        return_value=payload,
    )
    return settings_mock, verify_mock


# --- Direct role claim tests (fallback path) ---


@pytest.mark.asyncio
async def test_new_user_with_pm_role_claim(async_session, default_org):
    """JWT with direct role claim 'pm' → new user auto-provisioned as PM."""
    from src.core.auth import _get_current_user_core

    payload = {
        "sub": "auth0|new-pm",
        "email": "pm@example.com",
        "name": "New PM",
        "https://baukweli.com/role": "pm",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.PM
    assert user.email == "pm@example.com"


@pytest.mark.asyncio
async def test_new_user_with_admin_role_claim(async_session, default_org):
    """JWT with role claim 'admin' → new user auto-provisioned as ADMIN."""
    from src.core.auth import _get_current_user_core

    payload = {
        "sub": "auth0|new-admin",
        "email": "admin@example.com",
        "name": "New Admin",
        "https://baukweli.com/role": "admin",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.ADMIN


@pytest.mark.asyncio
async def test_new_user_without_role_claim_defaults_viewer(async_session, default_org):
    """JWT without role claim → defaults to VIEWER."""
    from src.core.auth import _get_current_user_core

    payload = {
        "sub": "auth0|new-viewer",
        "email": "viewer@example.com",
        "name": "New Viewer",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.VIEWER


@pytest.mark.asyncio
async def test_new_user_with_invalid_role_claim_defaults_viewer(async_session, default_org):
    """JWT with invalid role claim (e.g. 'superadmin') → defaults to VIEWER."""
    from src.core.auth import _get_current_user_core

    payload = {
        "sub": "auth0|new-invalid",
        "email": "invalid@example.com",
        "name": "Invalid Role",
        "https://baukweli.com/role": "superadmin",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.VIEWER


@pytest.mark.asyncio
async def test_existing_user_role_upgraded_by_idp(async_session, default_org):
    """Existing VIEWER user upgraded to ADMIN when JWT has 'admin' role claim."""
    from src.core.auth import _get_current_user_core

    existing_user = User(
        auth0_sub="auth0|existing-upgrade",
        email="upgrade@example.com",
        name="Upgrade Me",
        role=UserRole.VIEWER,
        org_id=default_org.id,
        is_active=True,
    )
    async_session.add(existing_user)
    await async_session.flush()
    existing_user.organization = default_org

    payload = {
        "sub": "auth0|existing-upgrade",
        "email": "upgrade@example.com",
        "https://baukweli.com/role": "admin",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.ADMIN


@pytest.mark.asyncio
async def test_existing_user_role_unchanged_without_claim(async_session, default_org):
    """Existing PM user keeps role when JWT has no role/groups claim."""
    from src.core.auth import _get_current_user_core

    existing_user = User(
        auth0_sub="auth0|existing-keep",
        email="keep@example.com",
        name="Keep Role",
        role=UserRole.PM,
        org_id=default_org.id,
        is_active=True,
    )
    async_session.add(existing_user)
    await async_session.flush()
    existing_user.organization = default_org

    payload = {
        "sub": "auth0|existing-keep",
        "email": "keep@example.com",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.PM


# --- Group-based resolution tests ---


@pytest.mark.asyncio
async def test_groups_with_db_mapping_resolves_role(async_session, default_org):
    """Groups claim + DB mapping → resolves to the mapped role."""
    from src.core.auth import _get_current_user_core

    # Create a role mapping
    mapping = RoleMapping(
        org_id=default_org.id,
        external_group="AD_Managers",
        role=UserRole.PM,
    )
    async_session.add(mapping)
    await async_session.flush()

    payload = {
        "sub": "auth0|group-user-1",
        "email": "groupuser1@example.com",
        "name": "Group User",
        "https://baukweli.com/groups": ["AD_Managers"],
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.PM


@pytest.mark.asyncio
async def test_groups_no_db_mapping_falls_back_to_direct_claim(async_session, default_org):
    """Groups present but no DB mapping → falls back to direct role claim."""
    from src.core.auth import _get_current_user_core

    payload = {
        "sub": "auth0|group-user-2",
        "email": "groupuser2@example.com",
        "name": "Group Fallback",
        "https://baukweli.com/groups": ["Unknown_Group"],
        "https://baukweli.com/role": "caretaker",
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.CARETAKER


@pytest.mark.asyncio
async def test_groups_no_mapping_no_claim_defaults_viewer(async_session, default_org):
    """Groups present, no DB mapping, no direct claim → VIEWER."""
    from src.core.auth import _get_current_user_core

    payload = {
        "sub": "auth0|group-user-3",
        "email": "groupuser3@example.com",
        "name": "No Match",
        "https://baukweli.com/groups": ["Unknown_Group"],
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.VIEWER


@pytest.mark.asyncio
async def test_multiple_groups_least_privilege_wins(async_session, default_org):
    """Multiple groups → least-privilege match (highest _ROLE_LEVEL) wins."""
    from src.core.auth import _get_current_user_core

    # Create two mappings: one for PM (level 1), one for CARETAKER (level 2)
    async_session.add(RoleMapping(
        org_id=default_org.id,
        external_group="AD_Caretakers",
        role=UserRole.CARETAKER,
    ))
    async_session.add(RoleMapping(
        org_id=default_org.id,
        external_group="AD_PMs",
        role=UserRole.PM,
    ))
    await async_session.flush()

    payload = {
        "sub": "auth0|multi-group",
        "email": "multigroup@example.com",
        "name": "Multi Group",
        "https://baukweli.com/groups": ["AD_Caretakers", "AD_PMs"],
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    # Least-privilege: CARETAKER (level 2) wins over PM (level 1)
    assert user.role == UserRole.CARETAKER


@pytest.mark.asyncio
async def test_existing_user_role_synced_from_groups(async_session, default_org):
    """Existing user role synced from group mapping on login."""
    from src.core.auth import _get_current_user_core

    # Pre-create user as VIEWER
    existing = User(
        auth0_sub="auth0|existing-group-sync",
        email="groupsync@example.com",
        name="Group Sync",
        role=UserRole.VIEWER,
        org_id=default_org.id,
        is_active=True,
    )
    async_session.add(existing)

    # Create mapping
    async_session.add(RoleMapping(
        org_id=default_org.id,
        external_group="AD_Admins",
        role=UserRole.ADMIN,
    ))
    await async_session.flush()
    existing.organization = default_org

    payload = {
        "sub": "auth0|existing-group-sync",
        "email": "groupsync@example.com",
        "https://baukweli.com/groups": ["AD_Admins"],
    }

    settings_p, verify_p = _patch_settings_and_verify(payload)
    with settings_p, verify_p:
        user = await _get_current_user_core(
            credentials=_make_credentials(),
            session=async_session,
        )

    assert user.role == UserRole.ADMIN
