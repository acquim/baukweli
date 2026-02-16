#!/usr/bin/env python3
"""Cron-compatible script to clean up expired audit vault files.

Usage:
    python scripts/vault_cleanup.py

Add to crontab for daily cleanup:
    0 3 * * * cd /path/to/project && python scripts/vault_cleanup.py
"""

import asyncio
import sys
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


async def main():
    from src.services.audit_vault import get_vault_backend

    vault = get_vault_backend()
    deleted = await vault.cleanup_expired()
    print(f"Vault cleanup complete: {deleted} file(s) removed")


if __name__ == "__main__":
    asyncio.run(main())
