BEGIN;

CREATE TABLE events (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    starts_at TIMESTAMP NOT NULL,
    location VARCHAR(255) NOT NULL,
    address VARCHAR(255) NOT NULL,
    city VARCHAR(255) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

INSERT INTO events (title, description, starts_at, location, address, city, capacity) VALUES
('Pierwszy meetup studencki', 'Spotkanie studentów dla członków kół naukowych', '2026-11-05 17:00', 'Sala 204', 'ul. Polanka 3', 'Poznań', 30),
('Drugi meetup studencki', 'Spotkanie studentów dla członków samorządu studenckiego', '2026-11-21 10:00', 'Sala 013', 'ul. Polanka 3', 'Poznań', 20),
('Trzeci meetup studencki', 'Spotkanie studentów dla członków organizacji studenckich', '2026-11-21 10:00', 'Sala 101', 'ul. Polanka 3', 'Poznań', 15);

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE registrations (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX registrations_one_active_per_user
ON registrations (event_id, user_id)
WHERE deleted_at IS NULL;

CREATE TABLE history (
    id SERIAL PRIMARY KEY,
    registration_id INTEGER REFERENCES registrations(id),
    target_user_id INTEGER REFERENCES users(id),
    actor_user_id INTEGER NOT NULL REFERENCES users(id),
    action VARCHAR(20) NOT NULL
        CHECK (action IN ('created', 'updated', 'deleted')),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    old_data JSONB,
    new_data JSONB,
    CHECK (num_nonnulls(registration_id, target_user_id) = 1)
);

COMMIT;