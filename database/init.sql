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
('Pierwszy meetup studencki', 'Spotkanie studentów dla członków kół naukowych', '2026-11-05 17:00', 'Sala 204', 'ul. Polanka 3','Poznań', 30),
('Drugi meetup studencki', 'Spotkanie studentów dla członków samorządu studenckiego', '2026-11-21 10:00', 'Sala 013', 'ul. Polanka 3', 'Poznań', 20),
('Trzeci meetup studencki', 'Spotkanie studentów dla członków organizacji studenckich', '2026-11-21 10:00', 'sala 101', 'ul. Polanka 3','Poznań', 15);


CREATE TABLE registrations (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL
);

INSERT INTO registrations (event_id, name, email)
SELECT id, 'Jan Kowalski', 'jan.kowalski@example.com'
FROM events
ORDER BY id
LIMIT 1;