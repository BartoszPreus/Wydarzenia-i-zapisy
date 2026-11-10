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
### Zapisywanie uczestnika

`POST /api/events/{event_id}/registrations`

Żądanie przyjmuje JSON z wymaganymi polami `name` i `email`:

```json
{
  "name": "Anna Nowak",
  "email": "anna@example.com"
}
```

Imię musi mieć od 1 do 100 znaków po usunięciu początkowych i końcowych białych znaków. E-mail musi mieć podstawowy format adresu i maksymalnie 255 znaków.

Poprawny zapis zwraca kod `201` i utworzony rekord, przykładowo:

```json
{
  "id": 2,
  "event_id": 1,
  "name": "Anna Nowak",
  "email": "anna@example.com"
}
```

Identyfikator zapisu jest nadawany automatycznie.

Błędne dane zwracają kod `400`:

```json
{
  "detail": "Nieprawidłowe dane wejściowe"
}
```

Nieistniejące wydarzenie zwraca kod `404`:

```json
{
  "detail": "Nie znaleziono wydarzenia"
}
```

### Anulowanie zapisu

`DELETE /api/registrations/{registration_id}`

Parametr `registration_id` oznacza identyfikator zapisu zwrócony podczas tworzenia go przez POST. Żądanie nie wymaga treści JSON.

Poprawne anulowanie zwraca kod `200`:

```json
{
  "message": "Zapis anulowany"
}
```

Jeżeli zapis nie istnieje, API zwraca kod `404`:

```json
{
  "detail": "Nie znaleziono zapisu"
}
```
### Sprawdzenie działania backendu

`GET /health`

Endpoint potwierdza, że backend działa i obsługuje żądania HTTP. Zwraca kod `200` oraz:

```json
{
  "status": "ok"
}
```

Ten wariant endpointu nie sprawdza połączenia z bazą danych.

## Dane bazy

Dane PostgreSQL są przechowywane w nazwanym wolumenie `db_data`. Plik `database/init.sql` tworzy schemat i dane początkowe przy inicjalizacji pustej bazy.

Zatrzymanie projektu z zachowaniem danych:

```powershell
docker compose down
```

## Frontend

Aplikacja udostępnia dwa widoki:

- `index.html` — lista wydarzeń z odnośnikami do szczegółów.
- `events.html?id=1` — szczegóły wybranego wydarzenia, formularz zapisu i anulowanie zapisu.

Frontend komunikuje się wyłącznie z API backendu.

Przycisk anulowania dotyczy zapisu utworzonego na aktualnie otwartej stronie. Po odświeżeniu numer zapisu nie jest pamiętany przez frontend, ale sam zapis pozostaje w bazie.

## Healthchecki i kolejność uruchamiania

Przy uruchamianiu projektu:

1. PostgreSQL uzyskuje status `healthy` po poprawnym sprawdzeniu przez `pg_isready`.
2. Backend rozpoczyna uruchamianie po uzyskaniu gotowości przez bazę.
3. Healthcheck backendu wywołuje `/health`.
4. Frontend rozpoczyna uruchamianie po uzyskaniu przez backend statusu `healthy`.

Endpoint `/health` potwierdza odpowiadanie backendu przez HTTP. Nie wykonuje zapytania do bazy.

## Scenariusz sprawdzenia

1. Uruchomić projekt i sprawdzić statusy usług przez `docker compose ps`.
2. Przejść z listy do szczegółów wydarzenia.
3. Utworzyć i anulować zapis.
4. Sprawdzić odpowiedzi API `400` i `404`.
5. Utworzyć kolejny zapis, zanotować jego identyfikator i zatrzymać projekt przez `docker compose down`.
6. Ponownie uruchomić projekt i sprawdzić, czy zachowany zapis można anulować.