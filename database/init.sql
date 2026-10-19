CREATE TABLE events (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    city VARCHAR(255)
);

INSERT INTO events (title, description, city) VALUES
('Pierwszy meetup studencki', 'Spotkanie studentów dla członków kół naukowych', 'Poznań'),
('Drugi meetup studencki', 'Spotkanie studentów dla członków samorządu studenckiego', 'Poznań'),
('Trzeci meetup studencki', 'Spotkanie studentów dla członków organizacji studenckich', 'Poznań');