-- Append-only audit enforcement for PostgreSQL.
-- Application role should use INSERT only on audit tables.
-- This script runs on first DB init in Docker.

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'eduagent_audit_writer') THEN
    CREATE ROLE eduagent_audit_writer NOLOGIN;
  END IF;
END
$$;

-- Tables are created by Django migrations; grants applied via post-migrate hook / deploy script.
-- Trigger function to reject UPDATE/DELETE once tables exist:

CREATE OR REPLACE FUNCTION prevent_audit_mutation()
RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'audit tables are append-only';
END;
$$ LANGUAGE plpgsql;
