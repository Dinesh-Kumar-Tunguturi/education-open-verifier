"""Install DB-level append-only controls when using PostgreSQL."""

from __future__ import annotations

import logging

from django.db import connection

logger = logging.getLogger(__name__)


def install_append_only_triggers(**kwargs):  # noqa: ANN003
    if connection.vendor != "postgresql":
        logger.info("Skipping audit DB triggers (vendor=%s)", connection.vendor)
        return
    statements = [
        """
        CREATE OR REPLACE FUNCTION prevent_audit_mutation()
        RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION 'audit tables are append-only';
        END;
        $$ LANGUAGE plpgsql;
        """,
        """
        DO $$
        BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_trigger WHERE tgname = 'audit_event_append_only'
          ) THEN
            CREATE TRIGGER audit_event_append_only
            BEFORE UPDATE OR DELETE ON audit_auditevent
            FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
          END IF;
        END $$;
        """,
        """
        DO $$
        BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_trigger WHERE tgname = 'audit_access_append_only'
          ) THEN
            CREATE TRIGGER audit_access_append_only
            BEFORE UPDATE OR DELETE ON audit_auditaccessevent
            FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
          END IF;
        END $$;
        """,
    ]
    with connection.cursor() as cursor:
        for sql in statements:
            try:
                cursor.execute(sql)
            except Exception:  # noqa: BLE001
                logger.exception("Failed installing audit append-only controls")
