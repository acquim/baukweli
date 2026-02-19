"""CLI entry point: python -m src.sync [--dry-run] [--verbose]."""

import argparse
import asyncio
import logging
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Auth0 users to local database")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Log what would change without writing to the database",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose (DEBUG) logging",
    )
    args = parser.parse_args()

    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )

    from src.sync.auth0_sync import run_sync

    result = asyncio.run(run_sync(dry_run=args.dry_run))

    log = logging.getLogger("auth0_sync")
    log.info(
        "Sync complete: created=%d updated=%d deactivated=%d "
        "reactivated=%d skipped=%d errors=%d",
        result.created,
        result.updated,
        result.deactivated,
        result.reactivated,
        result.skipped,
        result.errors,
    )

    if result.by_org:
        log.info("--- Per-organization breakdown ---")
        for slug in sorted(result.by_org):
            s = result.by_org[slug]
            parts = []
            if s.created:
                parts.append(f"created={s.created}")
            if s.updated:
                parts.append(f"updated={s.updated}")
            if s.deactivated:
                parts.append(f"deactivated={s.deactivated}")
            if s.reactivated:
                parts.append(f"reactivated={s.reactivated}")
            if parts:
                log.info("  %-20s %s", slug, " ".join(parts))

    if result.errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
