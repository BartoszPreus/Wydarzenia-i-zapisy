# Wydarzenia i zapisy

Projekt na przedmiot Metody Wirtualizacji. Aplikacja pozwala założyć konto, zalogować się, przeglądać wydarzenia, zapisywać się na nie i anulować zapisy. Każda zmiana zgłoszenia i założenie konta są zapisywane w historii zmian.

## Architektura

Aplikacja składa się z czterech usług uruchamianych przez Docker Compose (plus dwóch usług monitoringu opisanych w sekcji [Monitoring](#monitoring-prometheus--grafana)):

```text
 przeglądarka
     |  http://localhost:8080
     v
 [frontend: nginx] -- obraz z frontend/Dockerfile
     |  /          -> strony HTML/JS/CSS
     |  /api/...   -> reverse proxy, ruch rozdzielany po kolei między kopie backendu
     v
 [backend x3: FastAPI + uvicorn] -- obraz z backend/Dockerfile
     |  sieć app_net
     +--> [redis: redis:8.2-alpine] -- cache listy wydarzeń, liczniki nieudanych logowań
     v
 [db: postgres:17] -- wolumen db_data
```

- **frontend**: nginx, który serwuje statyczne strony HTML/JavaScript (port `8080`) i przekazuje żądania `/api/...`, `/health` oraz `/docs` do backendu (konfiguracja `frontend/nginx.conf`). Strony i API są pod jednym adresem, więc przeglądarka nie wysyła zapytań CORS.
- **backend**: API w FastAPI uruchamiane w kilku kopiach (domyślnie 3). Port backendu nie jest publikowany na zewnątrz, dostęp jest tylko przez nginx. Łączy się z bazą przez sieć Compose pod nazwą hosta `db`.
- **db**: oficjalny obraz `postgres:17`. Port bazy nie jest publikowany na zewnątrz. Dane są trwałe dzięki nazwanemu wolumenowi `db_data`.
- **redis**: oficjalny obraz `redis:8.2-alpine`, wspólny dla wszystkich kopii backendu. Trzyma tylko dane tymczasowe (cache i liczniki), dlatego nie ma wolumenu. Port nie jest publikowany na zewnątrz.
- Wszystkie usługi należą do jawnie zdefiniowanej sieci `app_net` (driver `bridge`).
- Kolejność startu wymuszają healthchecki i `depends_on: condition: service_healthy`.

## Konfiguracja

Projekt ma domyślną konfigurację w `compose.yaml` i można go uruchomić bez tworzenia pliku `.env`.

| Zmienna | Domyślna wartość |
|---|---|
| `POSTGRES_DB` | `wydarzenia` |
| `POSTGRES_USER` | `wydarzenia` |
| `POSTGRES_PASSWORD` | `12345` |
| `JWT_SECRET` | `lokalny-klucz-jwt-do-zmiany-w-pliku-env` (wspólny dla wszystkich kopii backendu) |
| `FRONTEND_PORT` | `8080` |
| `BACKEND_REPLICAS` | `3` |
| `EVENTS_CACHE_SECONDS` | `30` |
| `LOGIN_MAX_ATTEMPTS` | `5` |
| `LOGIN_BLOCK_SECONDS` | `60` |
| `PROMETHEUS_PORT` | `9090` |
| `GRAFANA_PORT` | `3000` |
| `GRAFANA_USER` | `admin` |
| `GRAFANA_PASSWORD` | `admin` |

Aby użyć własnej konfiguracji, przed pierwszym uruchomieniem opcjonalnie skopiuj plik przykładowy:

```powershell
Copy-Item .env.example .env
```

Wartości z `.env` nadpisują domyślne ustawienia Compose. Lokalny `.env` jest pomijany przez Git.

Zmiana tych ustawień nie zmienia nazwy istniejącej bazy ani hasła zapisanego już w wolumenie PostgreSQL.

## Uruchomienie

Wymagany jest Docker Desktop. Z czystego klonu repozytorium:

```powershell
git clone https://github.com/BartoszPreus/Wydarzenia-i-zapisy.git
cd Wydarzenia-i-zapisy
docker compose up -d --build
```

Nie są potrzebne żadne ręczne kroki: baza tworzy schemat i dane startowe automatycznie przy pierwszym uruchomieniu.

Sprawdzenie statusu usług:

```powershell
docker compose ps
```

Adresy:

- Frontend: http://localhost:8080
- Lista wydarzeń w API: http://localhost:8080/api/events
- Dokumentacja API (Swagger): http://localhost:8080/docs
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (login i hasło z `.env`, domyślnie `admin` / `admin`)

Zatrzymanie projektu z zachowaniem danych:

```powershell
docker compose down
```

Zatrzymanie z usunięciem danych bazy (kolejne uruchomienie utworzy bazę od nowa):

```powershell
docker compose down -v
```

## Testy

Testy automatyczne endpointów backendu znajdują się w `backend/tests/test_api.py` (pytest + `TestClient` z FastAPI). Działają wewnątrz kontenera backendu na prawdziwej bazie.

Przy uruchomionym projekcie (`docker compose up -d --build`) wszystkie testy uruchamia jedna komenda:

```powershell
docker compose exec backend python -m pytest -v
```

Testy obejmują każdy endpoint, każdy przypadek błędu (`400`, `401`, `404`, `409`, `503`) oraz zmianę od klienta: wpisy historii (kto i kiedy dodał, zmienił lub usunął rekord) i archiwizację anulowanego zgłoszenia. Każdy test zakłada własne konto z losowym adresem email, więc testy można uruchamiać wielokrotnie. Testy zostawiają w bazie konta testowe `test-...@example.com`.

## API

API jest dostępne przez nginx pod adresem `http://localhost:8080` (ścieżki `/api/...` i `/health`). Dane żądań i odpowiedzi API mają format JSON.

| Metoda | Ścieżka | Działanie | Kod sukcesu | Token |
|---|---|---|---|---|
| GET | `/api/events` | Pobranie listy wydarzeń | `200` | nie |
| GET | `/api/events/{event_id}` | Pobranie pojedynczego wydarzenia | `200` | nie |
| POST | `/api/auth/register` | Utworzenie konta użytkownika | `201` | nie |
| POST | `/api/auth/login` | Logowanie i uzyskanie tokena | `200` | nie |
| GET | `/api/auth/me` | Pobranie danych zalogowanego użytkownika | `200` | tak |
| GET | `/api/registrations` | Pobranie własnych aktywnych zgłoszeń | `200` | tak |
| GET | `/api/registrations/history` | Historia zmian wszystkich własnych zgłoszeń (również anulowanych) | `200` | tak |
| POST | `/api/events/{event_id}/registrations` | Utworzenie zapisu na wydarzenie | `201` | tak |
| PUT | `/api/registrations/{registration_id}` | Edycja imienia i emaila w zgłoszeniu | `200` | tak |
| DELETE | `/api/registrations/{registration_id}` | Anulowanie zapisu (przeniesienie do archiwum) | `200` | tak |
| GET | `/api/registrations/{registration_id}/history` | Historia zmian zgłoszenia | `200` | tak |
| GET | `/health` | Sprawdzenie połączenia z bazą i odczytu tabel | `200` | nie |

Parametry `event_id` i `registration_id` muszą być liczbami całkowitymi. Niepoprawna wartość, np. `abc`, lub błędne dane w treści żądania powodują odpowiedź `400`:

```json
{
  "detail": "Nieprawidłowe dane wejściowe"
}
```

Endpointy oznaczone jako wymagające tokena przyjmują nagłówek:

```http
Authorization: Bearer TOKEN
```

Brak tokena, token niepoprawny, wygasły lub wskazujący nieistniejące konto daje `401`.

### Wydarzenia

`GET /api/events` zwraca tablicę obiektów. Jeśli nie ma wydarzeń, zwraca pustą tablicę `[]`.

`GET /api/events/{event_id}` zwraca jeden obiekt. Obiekt wydarzenia zawiera pola: `id`, `title`, `description`, `starts_at`, `location`, `address`, `city`, `capacity`.

Jeżeli wydarzenie nie istnieje, API zwraca `404`:

```json
{
  "detail": "Nie znaleziono wydarzenia"
}
```

### Zakładanie konta

`POST /api/auth/register`

```json
{
  "name": "Bartek Demo",
  "email": "bartek.demo@example.com",
  "password": "StudenckieHaslo123!"
}
```

Imię musi mieć od 1 do 100 znaków, email podstawowy format adresu i maksymalnie 255 znaków, a hasło od 15 do 128 znaków. Początkowe i końcowe białe znaki imienia oraz emaila są usuwane, a email jest zapisywany małymi literami. Hasło jest przechowywane jako hash Argon2.

Poprawne utworzenie konta zwraca `201` i obiekt z polami `id`, `name`, `email`. Odpowiedź nie zawiera hasła ani jego hasha. Utworzenie konta zapisuje wpis `created` w historii.

Błędy: `400` przy niepoprawnych danych, `409` gdy konto z takim adresem email już istnieje.

### Logowanie

`POST /api/auth/login`

```json
{
  "email": "bartek.demo@example.com",
  "password": "StudenckieHaslo123!"
}
```

Poprawne logowanie zwraca `200` oraz pola `access_token` i `token_type`. Token JWT jest ważny przez 30 minut.

Błędy: `400` przy niepoprawnej strukturze danych lub formacie emaila, `401` przy nieprawidłowym emailu lub haśle, `429` po 5 nieudanych próbach dla tego samego emaila (blokada na 60 sekund, także dla poprawnego hasła).

Klucz podpisujący ustawia zmienna `JWT_SECRET`. Wszystkie kopie backendu używają tego samego klucza, więc token działa niezależnie od tego, która kopia obsłuży żądanie.

### Dane zalogowanego użytkownika

`GET /api/auth/me` zwraca `200` i obiekt z polami `id`, `name`, `email`.

### Własne zgłoszenia

`GET /api/registrations` zwraca `200` i tablicę aktywnych (nieanulowanych) zgłoszeń zalogowanego użytkownika. Każdy obiekt zawiera pola: `id`, `event_id`, `user_id`, `name`, `email`, `event_title`. Jeśli użytkownik nie ma zgłoszeń, odpowiedzią jest `[]`.

### Zapisywanie uczestnika

`POST /api/events/{event_id}/registrations`

```json
{
  "name": "Anna Nowak",
  "email": "anna@example.com"
}
```

Imię musi mieć od 1 do 100 znaków po usunięciu początkowych i końcowych białych znaków. E-mail musi mieć podstawowy format adresu i maksymalnie 255 znaków. Zgłoszenie jest przypisywane do konta z tokena, a nie do danych z treści żądania.

Poprawny zapis zwraca `201` i utworzony rekord:

```json
{
  "id": 2,
  "event_id": 1,
  "user_id": 1,
  "name": "Anna Nowak",
  "email": "anna@example.com"
}
```

Użytkownik może mieć tylko jeden aktywny zapis na dane wydarzenie (niezależnie od podanego imienia i emaila). Na różne wydarzenia może zapisywać się bez ograniczeń, a po anulowaniu zapisu może zapisać się ponownie.

Utworzenie zapisu dodaje wpis `created` w historii. Błędy: `400` przy błędnych danych, `404` przy nieistniejącym wydarzeniu, `409` gdy użytkownik ma już aktywny zapis na to wydarzenie:

```json
{
  "detail": "Jesteś już zapisany na to wydarzenie"
}
```

### Anulowanie zapisu (miękkie usuwanie)

`DELETE /api/registrations/{registration_id}`

Żądanie nie wymaga treści JSON. Zgłoszenie **nie jest usuwane z bazy**. Backend ustawia mu datę `deleted_at` (przeniesienie do archiwum) i zapisuje wpis `deleted` w historii. Zarchiwizowane zgłoszenie nie pojawia się na liście własnych zgłoszeń, ale jego historia pozostaje dostępna.

Poprawne anulowanie zwraca `200`:

```json
{
  "message": "Zapis anulowany"
}
```

Anulować można wyłącznie własne, aktywne zgłoszenie. Jeśli zapis nie istnieje, należy do innego konta lub był już anulowany, API zwraca `404`:

```json
{
  "detail": "Nie znaleziono zapisu"
}
```

### Historia zmian zgłoszenia

`GET /api/registrations/{registration_id}/history`

Zwraca `200` i tablicę wpisów historii zgłoszenia (również zarchiwizowanego), od najstarszego:

```json
[
  {
    "id": 2,
    "registration_id": 5,
    "event_title": "Pierwszy meetup studencki",
    "action": "created",
    "changed_at": "2026-11-23T10:15:00.123456Z",
    "actor_user_id": 1,
    "actor_name": "Anna Nowak",
    "actor_email": "anna@example.com",
    "old_data": null,
    "new_data": {"id": 5, "event_id": 1, "user_id": 1, "name": "Anna Nowak", "email": "anna@example.com"}
  },
  {
    "id": 3,
    "registration_id": 5,
    "event_title": "Pierwszy meetup studencki",
    "action": "deleted",
    "changed_at": "2026-11-23T10:20:00.654321Z",
    "actor_user_id": 1,
    "actor_name": "Anna Nowak",
    "actor_email": "anna@example.com",
    "old_data": {"id": 5, "event_id": 1, "user_id": 1, "name": "Anna Nowak", "email": "anna@example.com"},
    "new_data": null
  }
]
```

Pola: `action` (co się stało: `created`, `updated` lub `deleted`), `changed_at` (kiedy), `actor_user_id`, `actor_name`, `actor_email` (kto), `event_title` (tytuł wydarzenia), `old_data` i `new_data` (dane rekordu przed i po zmianie).


### Historia wszystkich własnych zgłoszeń

`GET /api/registrations/history`

Zwraca `200` i tablicę wpisów historii wszystkich zgłoszeń zalogowanego użytkownika, również anulowanych, od najnowszego. Wpisy mają te same pola co historia pojedynczego zgłoszenia. Wpisy dotyczące zgłoszeń innych kont nie są zwracane. Jeśli użytkownik nie ma zgłoszeń, odpowiedzią jest `[]`.

### Edycja danych zgłoszenia

`PUT /api/registrations/{registration_id}`

Przyjmuje ten sam JSON i te same zasady walidacji co tworzenie zapisu:

```json
{
  "name": "Anna Kowalska",
  "email": "anna.kowalska@example.com"
}
```

Poprawna edycja zwraca `200` i zaktualizowany rekord (`id`, `event_id`, `user_id`, `name`, `email`) oraz zapisuje w historii wpis `updated` z danymi przed i po zmianie.

Edytować można wyłącznie własne, aktywne zgłoszenie. Błędy: `400` przy błędnych danych, `404` gdy zapis nie istnieje, należy do innego konta lub został anulowany.

### Sprawdzenie gotowości backendu

`GET /health` sprawdza połączenie z PostgreSQL oraz odczyt wymaganych kolumn tabel `events`, `registrations`, `users` i `history`.

- `200` i `{"status":"ok"}`: wszystkie odczyty zakończyły się poprawnie.
- `503` i `{"status":"error"}`: problem z połączeniem, odczytem lub przekroczeniem czasu zapytania.

Pusta tabela nie oznacza awarii. Sprawdzenie nie zapisuje ani nie usuwa danych.

## Baza danych

Dane PostgreSQL są przechowywane w nazwanym wolumenie `db_data`. Przy pierwszym uruchomieniu (pusty wolumen) PostgreSQL wykonuje skrypt `database/init.sql`, który tworzy cały schemat i dane startowe: trzy przykładowe meetupy studenckie oraz pięć prawdziwych wydarzeń w Poznaniu z przełomu 2026 i 2027 roku (m.in. Betlejem Poznańskie, Poznań Ice Festival, 35. Finał WOŚP).

Tabele i powiązania:

- `events`: wydarzenia.
- `users`: konta użytkowników (hasło jako hash Argon2, unikalny email).
- `registrations`: zgłoszenia na wydarzenia. Każde zgłoszenie jest powiązane z wydarzeniem (`event_id`) i z kontem (`user_id`). Oba pola są obowiązkowe, więc baza nie przyjmie zgłoszenia bez konta. Kolumna `deleted_at` oznacza zgłoszenie anulowane (archiwum).
- `alerts`: alerty bezpieczeństwa (moduł alertów). Zapisuje rodzaj alertu (`alert_type`), email, którego dotyczył, liczbę nieudanych prób i czas. Kolumna `user_id` wskazuje konto (klucz obcy do `users`) i jest pusta, gdy próbowano logować się na email, którego nie ma w bazie.
- `history`: historia zmian. Wpis jest powiązany kluczem obcym z zasobem, którego dotyczy (`registration_id` albo `target_user_id`, dokładnie jedno z nich), oraz z kontem, które wykonało zmianę (`actor_user_id`). Zapisuje operację (`action`: `created`, `updated`, `deleted`), czas (`changed_at`) oraz dane przed i po zmianie (`old_data`, `new_data` w formacie JSONB).

Częściowy unikalny indeks na `registrations (event_id, user_id) WHERE deleted_at IS NULL` pozwala na jeden aktywny zapis użytkownika na wydarzenie. Po anulowaniu można zapisać się ponownie.

Skrypt wykonuje się tylko na pustym wolumenie. Po zmianie schematu bazę trzeba utworzyć od nowa poleceniem `docker compose down -v` (usuwa dane).

## Frontend

Aplikacja udostępnia sześć widoków:

- `index.html`: lista wydarzeń.
- `events.html?id=1`: szczegóły wydarzenia i zapis. Niezalogowany użytkownik widzi szczegóły i przyciski „Zaloguj się” / „Załóż konto” (po zalogowaniu wraca na to samo wydarzenie). Zalogowany widzi formularz zapisu z danymi z konta, a jeśli jest już zapisany, swoje dane i przycisk „Anuluj zapis” (także po odświeżeniu strony).
- `register.html`: zakładanie konta (z powtórzeniem hasła). Po założeniu konta użytkownik jest przenoszony na stronę logowania.
- `login.html`: logowanie.
- `registrations.html`: lista własnych aktywnych zgłoszeń z edycją danych (imię, email), anulowaniem i linkiem do historii zgłoszenia.
- `history.html`: historia wszystkich zgłoszeń zalogowanego konta, także anulowanych (kiedy, wydarzenie, operacja, kto, dane przed i po). Wersja `history.html?id=1` pokazuje historię jednego zgłoszenia.

Każda strona ma to samo menu, zależne od stanu logowania: niezalogowany widzi „Wydarzenia”, „Zaloguj się”, „Załóż konto”, a zalogowany „Wydarzenia”, „Moje zgłoszenia”, „Historia zmian”, swoje imię i „Wyloguj się”. Po zapisie, edycji, anulowaniu, logowaniu i wylogowaniu pojawia się krótkie powiadomienie.

Wspólny kod stron jest w `app.js` (adres API, funkcja `api()` wysyłająca żądania z tokenem, menu, powiadomienia, formatowanie dat), a wygląd w jednym arkuszu `style.css` (własne style CSS z kolorami w zmiennych, fonty Inter i Plus Jakarta Sans z Google Fonts, układ dopasowany do telefonów). Frontend komunikuje się wyłącznie z API backendu. Token JWT jest przechowywany w `sessionStorage` danej karty przeglądarki; hasło nie jest nigdzie zapisywane. Wylogowanie usuwa token z tej karty.

## Healthchecki i kolejność uruchamiania

1. PostgreSQL uzyskuje status `healthy` po poprawnym sprawdzeniu przez `pg_isready` przez TCP (`-h 127.0.0.1`), czyli dopiero po zakończeniu inicjalizacji bazy.
2. Backend startuje po uzyskaniu gotowości przez bazę i Redis (healthcheck Redisa: `redis-cli ping`).
3. Healthcheck backendu wywołuje `/health`, który sprawdza połączenie z bazą i odczyt tabel aplikacji. Odpowiedź `503` oznacza nieudaną próbę; po pięciu kolejnych nieudanych próbach backend ma status `unhealthy`.
4. Frontend startuje po uzyskaniu przez backend statusu `healthy`.

## Monitoring (Prometheus + Grafana)

```text
 [backend] /metrics  <-- co 5 s pobiera -- [prometheus]  <-- zapytania -- [grafana]
```

- **backend** wystawia `/metrics` (biblioteka `prometheus-fastapi-instrumentator`): liczbę żądań dla każdego endpointu z metodą i kodem odpowiedzi (`http_requests_total`) oraz czasy odpowiedzi (`http_request_duration_seconds`). Do tego własny licznik prób logowania `app_login_attempts_total` z etykietą `result` (`success` / `failure`). Żądania do `/metrics` i `/health` nie są liczone, żeby nie zaśmiecały wykresów.
- **prometheus** (`prom/prometheus:v3.5.0`) co 5 sekund pobiera metryki z każdej kopii backendu osobno: adresy kopii odczytuje z DNS Dockera (`dns_sd_configs`, nazwa `backend`). Konfiguracja: `monitoring/prometheus.yml`. Stan celów widać na http://localhost:9090/targets (każda kopia ma status `UP`). `/metrics` jest dostępne tylko wewnątrz sieci `app_net`, nginx go nie przekazuje.
- **grafana** (`grafana/grafana:12.1.1`) wczytuje źródła danych (Prometheus i PostgreSQL) oraz dashboard automatycznie z plików w `monitoring/grafana/`, więc po uruchomieniu nie trzeba nic klikać. Dane logowania do bazy dostaje przez zmienne środowiskowe z `compose.yaml`, więc w plikach konfiguracyjnych nie ma hasła.

Dashboard „Wydarzenia i zapisy” (http://localhost:3000/d/wydarzenia) ma 6 paneli:

| Panel | Zapytanie |
|---|---|
| Żądania na sekundę (per endpoint) | `sum by (method, handler) (rate(http_requests_total[1m]))` |
| Kody odpowiedzi (na sekundę) | `sum by (status) (rate(http_requests_total[1m]))` |
| Czas odpowiedzi – 95. percentyl | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))` |
| Próby logowania (łącznie od startu backendu) | `sum by (result) (app_login_attempts_total)` |
| Żądania na sekundę – podział na kopie backendu | `sum by (instance) (rate(http_requests_total[1m]))` |
| Alerty bezpieczeństwa – zgadywanie haseł (tabela, źródło PostgreSQL) | `SELECT ... FROM alerts ORDER BY created_at DESC LIMIT 20` |

Metryki są trzymane w pamięci backendu i Prometheusa, więc po `docker compose down` wykresy zaczynają się od zera.

## Skalowanie (nginx + kilka kopii backendu)

Backend jest bezstanowy: nie przechowuje sesji, a każde żądanie niesie token JWT. Wszystkie kopie podpisują i sprawdzają tokeny tym samym kluczem `JWT_SECRET`, więc dowolna kopia obsłuży dowolne żądanie. Dane są tylko w PostgreSQL.

- Liczba kopii: `deploy.replicas` w `compose.yaml` (zmienna `BACKEND_REPLICAS`, domyślnie 3). Można ją zmienić bez edycji plików:

  ```powershell
  $env:BACKEND_REPLICAS=5; docker compose up -d
  ```

  albo jednorazowo: `docker compose up -d --scale backend=5`.
- nginx (`frontend/nginx.conf`) pyta DNS Dockera (`127.0.0.11`) o adresy usługi `backend` co 5 sekund i przekazuje do nich żądania po kolei, więc nowe kopie dostają ruch bez restartu nginx.

Test obciążeniowy (3000 żądań, 30 równocześnie, narzędzie `ab` z obrazu `httpd`, uruchamiane w sieci projektu):

```powershell
docker run --rm --network wydarzenia-i-zapisy_app_net httpd:2.4-alpine ab -n 3000 -c 30 http://frontend/api/events
```

Rozkład żądań między kopie w logach:

```powershell
docker compose logs backend | Select-String "GET /api/events" | ForEach-Object { ($_ -split '\s+')[0] } | Group-Object | Select-Object Count, Name
```

Ten sam rozkład widać w Grafanie, w panelu „Żądania na sekundę – podział na kopie backendu”.

## Redis (cache i limit prób logowania)

Redis jest wspólny dla wszystkich kopii backendu, więc cache i liczniki działają tak samo, niezależnie od tego, która kopia obsłuży żądanie.

- **Cache listy wydarzeń**: `GET /api/events` najpierw sprawdza klucz `events` w Redisie. Jeśli go nie ma, pobiera listę z PostgreSQL i zapisuje ją w Redisie na `EVENTS_CACHE_SECONDS` (domyślnie 30 s).
- **Limit prób logowania**: każda nieudana próba zwiększa licznik `login_failures:<email>`, który wygasa po `LOGIN_BLOCK_SECONDS` (domyślnie 60 s) od pierwszej nieudanej próby. Po `LOGIN_MAX_ATTEMPTS` (domyślnie 5) nieudanych próbach logowanie na ten email zwraca `429`, także przy poprawnym haśle. Poprawne logowanie zeruje licznik.

Podgląd kluczy i czasu ich wygaśnięcia:

```powershell
docker compose exec redis redis-cli KEYS "*"
docker compose exec redis redis-cli TTL events
```

Wartość `-2` oznacza, że klucz nie istnieje (cache wygasł albo nikt jeszcze nie pobrał listy).

## Alerty (wykrywanie zgadywania haseł)

- **Strumień zdarzeń**: nieudane logowania. Każde zwiększa licznik `login_failures:<email>` w Redisie.
- **Reguła progowa**: `LOGIN_MAX_ATTEMPTS` (domyślnie 5) nieudanych prób na jeden email w ciągu `LOGIN_BLOCK_SECONDS` (domyślnie 60 s). Reguła działa dokładnie przy osiągnięciu progu, czyli w chwili rozpoczęcia blokady, więc jedna seria prób daje jeden alert. Kolejne próby są odrzucane kodem `429` bez sprawdzania hasła.
- **Zapis alertu**: wiersz w tabeli `alerts` (typ `login_bruteforce`, email, id konta albo `NULL`, liczba prób, czas).
- **Widok**: tabela „Alerty bezpieczeństwa – zgadywanie haseł” w Grafanie (źródło danych PostgreSQL, 20 najnowszych alertów).

Podgląd alertów w bazie:

```powershell
docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -c \"SELECT * FROM alerts ORDER BY id DESC\"'
```

Tabela jest tworzona przez `database/init.sql`. W istniejącej bazie trzeba ją utworzyć od nowa poleceniem `docker compose down -v` (usuwa dane).

## Scenariusz sprawdzenia

1. `docker compose up -d --build`, a następnie `docker compose ps`: `db` i trzy kopie `backend` mają status `healthy`.
2. `docker compose exec backend python -m pytest -v`: wszystkie testy przechodzą.
3. Na http://localhost:8080 wejść w szczegóły wydarzenia: bez logowania widać tylko przyciski „Zaloguj się” / „Załóż konto”.
4. Założyć konto, zalogować się (powrót na to samo wydarzenie) i zapisać się. Po odświeżeniu strony nadal widać zapis i przycisk „Anuluj zapis”.
5. W „Moje zgłoszenia” edytować dane zgłoszenia, a następnie je anulować.
6. W „Historia zmian” widoczne są wpisy „zapis na wydarzenie”, „edycja danych” i „anulowanie (archiwum)” z autorem, czasem oraz danymi przed i po zmianie.
7. `docker compose down` i ponowne `docker compose up -d`: dane i historia są zachowane.
8. Na http://localhost:3000/d/wydarzenia (Grafana) widać ruch z poprzednich kroków, kody odpowiedzi i próby logowania.
9. Test obciążeniowy z sekcji „Skalowanie”: `Failed requests: 0`, a w logach i w Grafanie ruch rozłożony równo między kopie backendu.
10. Sześć razy wpisać złe hasło do jednego konta: piąta próba kończy się `401`, szósta `429` („Za dużo nieudanych prób logowania”). Po minucie można zalogować się ponownie.
11. W Grafanie, w tabeli „Alerty bezpieczeństwa – zgadywanie haseł”, widać alert z kroku 10 (email, id konta, 5 nieudanych prób, czas).

## Wykorzystanie AI

Podczas pracy nad projektem korzystaliśmy z narzędzi AI:

- testy automatyczne w `backend/tests/test_api.py` zostały wygenerowane z pomocą AI,
- szablon wizualny strony (kolory, fonty, układ widoków) został wygenerowany w Google Stitch, a następnie przeniesiony na własny arkusz `frontend/src/style.css` (bez kodu wygenerowanego przez Stitch),
- asystent AI pomagał też przy propozycjach kodu, wyszukiwaniu błędów i redagowaniu dokumentacji.

Każdą zmianę czytaliśmy ze zrozumieniem, uruchamialiśmy i sprawdzaliśmy (ręcznie oraz testami) przed commitem. Odpowiedzialność za ostateczny kształt kodu ponosi zespół.