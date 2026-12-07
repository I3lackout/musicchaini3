"""Flask CLI helpers for the Economics module."""

from __future__ import annotations

import click

from extensions import db

from .catalog import seed_catalog
from .models import ECONOMICS_TABLES
from .service import expire_stale_orders


def init_economics_tables() -> None:
    """Create only the Economics tables, leaving every other table untouched."""
    db.metadata.create_all(bind=db.engine, tables=ECONOMICS_TABLES, checkfirst=True)


def register_economics_cli(app) -> None:
    @app.cli.command("economics-init-db")
    def economics_init_db() -> None:
        """Create the Economics order/payment/entitlement tables."""
        init_economics_tables()
        click.echo("Economics tables created (existing tables were left untouched).")

    @app.cli.command("economics-seed-catalog")
    @click.option(
        "--update-existing",
        is_flag=True,
        default=False,
        help="Overwrite existing products with the default V1 catalog values.",
    )
    def economics_seed_catalog(update_existing: bool) -> None:
        """Insert missing V1 catalog products (placeholder prices)."""
        summary = seed_catalog(db.session, update_existing=update_existing)
        click.echo(
            "Catalog seeded: "
            f"{len(summary['created'])} created, "
            f"{len(summary['updated'])} updated, "
            f"{len(summary['skipped'])} skipped."
        )
        if summary["created"]:
            click.echo("Created: " + ", ".join(summary["created"]))

    @app.cli.command("economics-expire-orders")
    def economics_expire_orders() -> None:
        """Mark open orders past their quote expiry as EXPIRED."""
        count = expire_stale_orders()
        click.echo(f"Expired {count} open order(s).")
