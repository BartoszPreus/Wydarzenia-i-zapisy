# Wydarzenia i zapisy

Projekt na przedmiot Metody Wirtualizacji. Aplikacja składa się z backendu FastAPI, bazy PostgreSQL i frontendu HTML/JavaScript serwowanego przez nginx.

## Konfiguracja

Projekt ma domyślną konfigurację w `compose.yaml` i można go uruchomić bez tworzenia pliku `.env`.

| Zmienna | Domyślna wartość |
|---|---|
| `POSTGRES_DB` | `wydarzenia` |
| `POSTGRES_USER` | `wydarzenia` |
| `POSTGRES_PASSWORD` | `12345` |
| `JWT_SECRET` | Losowy klucz generowany przy starcie backendu |

Aby użyć własnej konfiguracji, przed pierwszym uruchomieniem opcjonalnie skopiuj plik przykładowy:

```powershell
Copy-Item .env.example .env
```

Następnie ustaw w `.env` nazwę bazy, użytkownika i hasło. Wartości z tego pliku nadpisują domyślne ustawienia Compose.

Plik `.env.example` zawiera przykładową konfigurację. Lokalny `.env` jest pomijany przez Git.

Zmiana tych ustawień nie zmienia nazwy istniejącej bazy ani hasła zapisanego już w wolumenie PostgreSQL.

## Uruchomienie

Uruchom Docker Desktop, a następnie wykonaj w katalogu projektu:

```powershell
docker compose up -d --build
```

Adresy:

- Frontend: http://localhost:8080
- Lista wydarzeń w API: http://localhost:8000/api/events

## API

Backend jest dostępny pod adresem `http://localhost:8000`.
Dane żądań i odpowiedzi API mają format JSON.

Aplikacja udostępnia dziewięć własnych endpointów:

| Metoda | Ścieżka | Działanie | Kod sukcesu |
|---|---|---|---|
| GET | `/api/events` | Pobranie listy wydarzeń | `200` |
| GET | `/api/events/{event_id}` | Pobranie pojedynczego wydarzenia | `200` |
| POST | `/api/events/{event_id}/registrations` | Utworzenie zapisu na wydarzenie | `201` |
| DELETE | `/api/registrations/{registration_id}` | Anulowanie zapisu | `200` |
| GET | `/health` | Sprawdzenie połączenia z bazą i odczytu tabel | `200` |
| POST | `/api/auth/register` | Utworzenie konta użytkownika | `201` |
| POST | `/api/auth/login` | Logowanie i uzyskanie tokena | `200` |
| GET | `/api/auth/me` | Pobranie danych zalogowanego użytkownika | `200` |
| GET | `/api/registrations` | Pobranie własnych zgłoszeń | `200` |

`GET /api/events` zwraca tablicę obiektów. Jeśli nie ma wydarzeń, zwraca pustą tablicę `[]`.

`GET /api/events/{event_id}` zwraca jeden obiekt.

Obiekt wydarzenia zawiera pola: `id`, `title`, `description`, `starts_at`, `location`, `address`, `city`, `capacity`.

Parametry `event_id` i `registration_id` muszą być liczbami całkowitymi. Niepoprawna wartość, np. `abc`, powoduje odpowiedź `400`:

```json
{
  "detail": "Nieprawidłowe dane wejściowe"
}
```

Ten sam kod i komunikat są zwracane przy błędnych danych wejściowych podczas tworzenia zapisu.

Jeżeli wydarzenie o podanym identyfikatorze nie istnieje, API zwraca kod `404` oraz:

```json
{
  "detail": "Nie znaleziono wydarzenia"
}
```
### Zakładanie konta

`POST /api/auth/register`

Żądanie przyjmuje JSON:

```json
{
  "name": "Bartek Demo",
  "email": "bartek.demo@example.com",
  "password": "StudenckieHaslo123!"
}
```

Imię musi mieć od 1 do 100 znaków, email podstawowy format adresu i maksymalnie 255 znaków, a hasło od 15 do 128 znaków.

Początkowe i końcowe białe znaki imienia oraz emaila są usuwane. Email jest zapisywany małymi literami. Hasło pozostaje bez zmian i jest przechowywane jako hash Argon2.

Poprawne utworzenie konta zwraca `201` i obiekt zawierający `id`, `name`, `email`.

Błędy:
- `400` — niepoprawne dane wejściowe.
- `409` — konto z takim adresem email już istnieje.

Odpowiedź nie zawiera hasła ani jego hasha. Utworzenie konta nie oznacza zalogowania.

### Logowanie

`POST /api/auth/login`

Żądanie przyjmuje JSON:

```json
{
  "email": "bartek.demo@example.com",
  "password": "StudenckieHaslo123!"
}
```

Poprawne logowanie zwraca `200` oraz pola `access_token` i `token_type`.
Token JWT jest ważny przez 30 minut.

Błędy:

- `400` — niepoprawna struktura danych lub format emaila.
- `401` — nieprawidłowy email lub hasło.

### Dane zalogowanego użytkownika

`GET /api/auth/me`

Żądanie wymaga nagłówka:

```http
Authorization: Bearer TOKEN
```

Poprawny token daje `200` i obiekt z polami `id`, `name`, `email`.
Brak tokena, token niepoprawny, wygasły lub wskazujący nieistniejące konto daje `401`.

Klucz podpisujący można ustawić przez zmienną `JWT_SECRET`. Domyślnie jest losowany przy starcie backendu, więc restart backendu wymaga ponownego logowania.

### Dostęp do zgłoszeń

Pobieranie własnych zgłoszeń, tworzenie i anulowanie zgłoszeń wymaga poprawnego tokena JWT:

```http
Authorization: Bearer TOKEN
```

Backend przypisuje nowe zgłoszenie do konta rozpoznanego z tokena. Właściciel nie jest ustalany na podstawie imienia, emaila ani identyfikatora przesłanego w treści żądania.

Brak tokena, token niepoprawny lub wygasły powoduje odpowiedź `401`.

### Własne zgłoszenia

`GET /api/registrations`

Endpoint wymaga nagłówka `Authorization: Bearer TOKEN`.

Zwraca `200` i tablicę istniejących zgłoszeń zalogowanego użytkownika. Każdy obiekt zawiera pola: `id`, `event_id`, `user_id`, `name`, `email`, `event_title`.

Jeśli użytkownik nie ma zgłoszeń, odpowiedzią jest `200` i pusta tablica `[]`.

Brak poprawnego tokena powoduje odpowiedź `401`. Zgłoszenia innych kont i stare zgłoszenia bez właściciela nie są zwracane.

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
  "user_id": 1,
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

Anulować można wyłącznie własne zgłoszenie. Jeśli zapis nie istnieje lub nie należy do zalogowanego użytkownika, API zwraca `404` oraz:

```json
{
  "detail": "Nie znaleziono zapisu"
}
```
### Sprawdzenie gotowości backendu

`GET /health`

Endpoint sprawdza połączenie z PostgreSQL oraz możliwość odczytu wymaganych kolumn tabel `events`, `registrations` i `users`.

- `200` i `{"status":"ok"}` — wszystkie odczyty zakończyły się poprawnie.
- `503` i `{"status":"error"}` — wystąpił problem z połączeniem, odczytem lub przekroczeniem czasu zapytania.

Pusta tabela nie oznacza awarii. Sprawdzenie nie wykonuje zapisu ani usuwania danych.

## Dane bazy

Dane PostgreSQL są przechowywane w nazwanym wolumenie `db_data`.

Przy inicjalizacji pustej bazy wykonywane są kolejno:

1. `database/init.sql` — tworzy wydarzenia, zgłoszenia i dane startowe.
2. `database/02-users.sql` — tworzy tabelę kont `users` oraz dodaje powiązanie zgłoszenia z kontem przez `registrations.user_id`.
3. `database/03-history.sql` — dodaje kolumnę `deleted_at` do zgłoszeń i tworzy tabelę `history`, powiązaną z wydarzeniami, zgłoszeniami i kontami.

Na tym etapie przygotowana jest struktura historii. Zapisywanie operacji i archiwizacja zgłoszeń zostaną podłączone w backendzie w kolejnym kroku.

Dla istniejącego wolumenu nowy skrypt należy wykonać jednorazowo przez `psql`. Nie usuwa on dotychczasowych danych.

Dotychczasowe zgłoszenia pozostają bez przypisanego konta. Konta można tworzyć przez `POST /api/auth/register`. Logowanie jest dostępne przez `POST /api/auth/login`, a dane zalogowanego konta przez `GET /api/auth/me`. Nowe zgłoszenia są przypisywane do zalogowanego konta. Użytkownik może anulować wyłącznie własne zgłoszenia. Stare zgłoszenia z `user_id = NULL` pozostają nieprzypisane i nie można anulować ich przez konto studenta.
Zatrzymanie projektu z zachowaniem danych:

```powershell
docker compose down
```

## Frontend

Aplikacja udostępnia cztery widoki:

- `index.html` — lista wydarzeń.
- `events.html?id=1` — szczegóły wydarzenia, formularz zapisu i anulowanie zapisu.
- `login.html` — logowanie, sprawdzenie zalogowanego konta i wylogowanie.
- `registrations.html` — lista własnych zgłoszeń z możliwością anulowania.

Frontend komunikuje się wyłącznie z API backendu.

Token JWT jest przechowywany w `sessionStorage` danej karty przeglądarki. Hasło nie jest zapisywane w `sessionStorage`. Widok logowania potwierdza konto przez `/api/auth/me`.

Wylogowanie usuwa token z tej karty. Nie unieważnia jego wcześniej skopiowanych kopii; token ma termin ważności ustawiony przez backend.

Konta można obecnie zakładać przez API. Formularz zakładania konta zostanie dodany później.

W szczegółach wydarzenia można anulować zapis utworzony na aktualnie otwartej stronie. Wszystkie istniejące własne zgłoszenia są dostępne w widoku „Moje zgłoszenia”, który pobiera dane z API również po odświeżeniu strony.

Po poprawnym anulowaniu zgłoszenie znika z listy. Gdy API zwróci `404`, nieaktualny wpis również jest usuwany z widoku. Przy błędzie połączenia lub serwera wpis pozostaje na liście.

## Healthchecki i kolejność uruchamiania

Przy uruchamianiu projektu:

1. PostgreSQL uzyskuje status `healthy` po poprawnym sprawdzeniu przez `pg_isready`.
2. Backend rozpoczyna uruchamianie po uzyskaniu gotowości przez bazę.
3. Healthcheck backendu wywołuje `/health`.
4. Frontend rozpoczyna uruchamianie po uzyskaniu przez backend statusu `healthy`.

Healthcheck backendu wywołuje `/health`, który sprawdza połączenie z bazą i odczyt tabel aplikacji. Odpowiedź `503` oznacza nieudaną próbę kontroli. Po pięciu kolejnych nieudanych próbach backend uzyskuje status `unhealthy`.

## Scenariusz sprawdzenia

1. Uruchomić projekt i sprawdzić statusy usług przez `docker compose ps`.
2. Przejść z listy do szczegółów wydarzenia.
3. Utworzyć i anulować zapis.
4. Sprawdzić odpowiedzi API `400` i `404`.
5. Utworzyć kolejny zapis, zanotować jego identyfikator i zatrzymać projekt przez `docker compose down`.
6. Ponownie uruchomić projekt i sprawdzić, czy zachowany zapis można anulować.