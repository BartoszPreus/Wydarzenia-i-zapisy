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
('Trzeci meetup studencki', 'Spotkanie studentów dla członków organizacji studenckich', '2026-11-21 10:00', 'Sala 101', 'ul. Polanka 3', 'Poznań', 15),
('Betlejem Poznańskie 2026', 'Świąteczny jarmark w centrum Poznania. Otwarcie na placu Wolności, a od 21 listopada także na Starym Rynku. Jarmark potrwa do 6 stycznia 2027 roku.', '2026-11-20 18:00', 'Plac Wolności', 'Plac Wolności i Stary Rynek', 'Poznań', 300),
('Lech Poznań – Ferencváros (Liga Europy)', 'Mecz Ligi Europy UEFA na stadionie przy ulicy Bułgarskiej.', '2026-12-10 21:00', 'Enea Stadion', 'ul. Bułgarska 17', 'Poznań', 200),
('Poznań Ice Festival 2026', 'Jubileuszowa, 20. edycja festiwalu rzeźby w lodzie, część Ice Carving World Championship. 11 grudnia konkurs małych rzeźb, 12 grudnia Speed Ice Carving, 13 grudnia konkurs główny.', '2026-12-11 16:00', 'Stary Rynek', 'okolice Ratusza, Stary Rynek 1', 'Poznań', 150),
('Magic Christmas Concert 2026', 'Świąteczny koncert z najbardziej znanymi przebojami bożonarodzeniowymi w Sali Ziemi na terenie Międzynarodowych Targów Poznańskich.', '2026-12-13 16:00', 'Sala Ziemi MTP', 'ul. Głogowska 14', 'Poznań', 80),
('35. Finał WOŚP w Poznaniu', 'Finał Wielkiej Orkiestry Świątecznej Pomocy. Tegoroczna zbiórka jest poświęcona zdrowiu noworodków.', '2027-01-31 10:00', 'MTP Poznań Expo', 'ul. Głogowska 14', 'Poznań', 100);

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

CREATE TABLE alerts (
    id SERIAL PRIMARY KEY,
    alert_type VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL,
    user_id INTEGER REFERENCES users(id),
    failed_attempts INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMIT;