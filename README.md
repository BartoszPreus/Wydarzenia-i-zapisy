# Wydarzenia i zapisy

Projekt na przedmiot Metody Wirtualizacji. Aplikacja składa się z backendu FastAPI, bazy PostgreSQL i frontendu HTML/JavaScript serwowanego przez nginx.

## Konfiguracja

Przed pierwszym uruchomieniem skopiuj przykładową konfigurację:

```powershell
Copy-Item .env.example .env
```

Zmienne w pliku `.env`:

- `POSTGRES_DB` — nazwa bazy danych.
- `POSTGRES_USER` — użytkownik bazy danych.
- `POSTGRES_PASSWORD` — hasło użytkownika bazy danych.

Plik `.env.example` zawiera przykładowe wartości. Lokalny `.env` jest pomijany przez Git.

## Uruchomienie

Uruchom Docker Desktop, a następnie wykonaj w katalogu projektu:

```powershell
docker compose up -d --build
```

Adresy:

- Frontend: http://localhost:8080
- Lista wydarzeń w API: http://localhost:8000/api/events

## API

API zwraca dane w formacie JSON.

- `GET /api/events` — zwraca tablicę wydarzeń, kod `200`.
- `GET /api/events/{event_id}` — zwraca pojedynczy obiekt wydarzenia, kod `200`.

Obiekt wydarzenia zawiera pola: `id`, `title`, `description`, `starts_at`, `location`, `address`, `city`, `capacity`.

Jeżeli wydarzenie o podanym identyfikatorze nie istnieje, API zwraca kod `404` oraz:

```json
{
  "detail": "Nie znaleziono wydarzenia"
}
```

## Dane bazy

Dane PostgreSQL są przechowywane w nazwanym wolumenie `db_data`. Plik `database/init.sql` tworzy schemat i dane początkowe przy inicjalizacji pustej bazy.

Zatrzymanie projektu z zachowaniem danych:

```powershell
docker compose down
```