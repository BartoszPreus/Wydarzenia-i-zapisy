BEGIN;

CREATE UNIQUE INDEX IF NOT EXISTS registrations_one_active_per_user
ON registrations (event_id, user_id)
WHERE deleted_at IS NULL;

COMMIT;