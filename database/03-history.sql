BEGIN;

ALTER TABLE registrations
ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS history (
    id SERIAL PRIMARY KEY,
    event_id INTEGER REFERENCES events(id),
    registration_id INTEGER REFERENCES registrations(id),
    target_user_id INTEGER REFERENCES users(id),
    actor_user_id INTEGER REFERENCES users(id),
    action VARCHAR(20) NOT NULL
        CHECK (action IN ('created', 'updated', 'deleted', 'imported')),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    old_data JSONB,
    new_data JSONB,
    CHECK (
        num_nonnulls(event_id, registration_id, target_user_id) = 1
    )
);

COMMIT;