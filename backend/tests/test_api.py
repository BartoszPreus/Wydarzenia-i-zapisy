import uuid

import psycopg
from fastapi.testclient import TestClient

import backend

client = TestClient(backend.app)

HASLO = "BardzoDlugieHasloTestowe123!"


# ---------- Funkcje pomocnicze ----------

def nowy_email():
    return f"test-{uuid.uuid4().hex[:10]}@example.com"


def zaloz_konto():
    email = nowy_email()
    response = client.post(
        "/api/auth/register",
        json={"name": "Tester", "email": email, "password": HASLO},
    )
    assert response.status_code == 201
    return response.json()


def zaloguj(email):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": HASLO},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def nowy_uzytkownik():
    user = zaloz_konto()
    return user, zaloguj(user["email"])


def utworz_zapis(headers, event_id=1):
    response = client.post(
        f"/api/events/{event_id}/registrations",
        json={"name": "Tester", "email": "tester@example.com"},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


# ---------- GET /health ----------

def test_health_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_503_gdy_baza_niedostepna(monkeypatch):
    def zepsute_polaczenie():
        raise psycopg.OperationalError("brak bazy")

    monkeypatch.setattr(backend, "get_connection", zepsute_polaczenie)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error"}


# ---------- GET /api/events ----------

def test_lista_wydarzen():
    response = client.get("/api/events")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert len(response.json()) >= 1


# ---------- GET /api/events/{id} ----------

def test_pojedyncze_wydarzenie():
    response = client.get("/api/events/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_wydarzenie_nie_istnieje_404():
    response = client.get("/api/events/999999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Nie znaleziono wydarzenia"


def test_wydarzenie_zle_id_400():
    response = client.get("/api/events/abc")
    assert response.status_code == 400


# ---------- POST /api/auth/register ----------

def test_rejestracja_konta_201():
    email = nowy_email()
    response = client.post(
        "/api/auth/register",
        json={"name": "Tester", "email": email, "password": HASLO},
    )
    assert response.status_code == 201
    assert response.json()["email"] == email
    assert "password" not in response.json()
    assert "password_hash" not in response.json()


def test_rejestracja_za_krotkie_haslo_400():
    response = client.post(
        "/api/auth/register",
        json={"name": "Tester", "email": nowy_email(), "password": "krotkie"},
    )
    assert response.status_code == 400


def test_rejestracja_ten_sam_email_409():
    user = zaloz_konto()
    response = client.post(
        "/api/auth/register",
        json={"name": "Tester", "email": user["email"], "password": HASLO},
    )
    assert response.status_code == 409


# ---------- POST /api/auth/login ----------

def test_logowanie_200():
    user = zaloz_konto()
    response = client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": HASLO},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_logowanie_zly_format_emaila_400():
    response = client.post(
        "/api/auth/login",
        json={"email": "to-nie-jest-email", "password": HASLO},
    )
    assert response.status_code == 400


def test_logowanie_zle_haslo_401():
    user = zaloz_konto()
    response = client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": "ZleHasloZleHaslo123"},
    )
    assert response.status_code == 401


def test_logowanie_za_duzo_prob_429():
    user = zaloz_konto()
    for _ in range(backend.LOGIN_MAX_ATTEMPTS):
        response = client.post(
            "/api/auth/login",
            json={"email": user["email"], "password": "ZleHasloZleHaslo123"},
        )
        assert response.status_code == 401

    response = client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": HASLO},
    )
    assert response.status_code == 429


def test_za_duzo_prob_logowania_zapisuje_alert():
    user = zaloz_konto()
    for _ in range(backend.LOGIN_MAX_ATTEMPTS):
        client.post(
            "/api/auth/login",
            json={"email": user["email"], "password": "ZleHasloZleHaslo123"},
        )

    with backend.get_connection() as conn:
        alerty = conn.execute(
            "SELECT alert_type, user_id, failed_attempts FROM alerts WHERE email = %s",
            (user["email"],),
        ).fetchall()

    assert len(alerty) == 1
    assert alerty[0]["alert_type"] == "login_bruteforce"
    assert alerty[0]["user_id"] == user["id"]
    assert alerty[0]["failed_attempts"] == backend.LOGIN_MAX_ATTEMPTS


# ---------- GET /api/auth/me ----------

def test_me_200():
    user, headers = nowy_uzytkownik()
    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == user["id"]


def test_me_bez_tokena_401():
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_zly_token_401():
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer zly-token"},
    )
    assert response.status_code == 401


# ---------- POST /api/events/{id}/registrations ----------

def test_zapis_201():
    user, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    assert zapis["event_id"] == 1
    assert zapis["user_id"] == user["id"]


def test_zapis_bez_tokena_401():
    response = client.post(
        "/api/events/1/registrations",
        json={"name": "Tester", "email": "tester@example.com"},
    )
    assert response.status_code == 401


def test_zapis_zle_dane_400():
    _, headers = nowy_uzytkownik()
    response = client.post(
        "/api/events/1/registrations",
        json={"name": "", "email": "zly-email"},
        headers=headers,
    )
    assert response.status_code == 400


def test_zapis_zle_id_wydarzenia_400():
    _, headers = nowy_uzytkownik()
    response = client.post(
        "/api/events/abc/registrations",
        json={"name": "Tester", "email": "tester@example.com"},
        headers=headers,
    )
    assert response.status_code == 400


def test_zapis_wydarzenie_nie_istnieje_404():
    _, headers = nowy_uzytkownik()
    response = client.post(
        "/api/events/999999/registrations",
        json={"name": "Tester", "email": "tester@example.com"},
        headers=headers,
    )
    assert response.status_code == 404


def test_drugi_zapis_na_to_samo_wydarzenie_409():
    _, headers = nowy_uzytkownik()
    utworz_zapis(headers)
    response = client.post(
        "/api/events/1/registrations",
        json={"name": "Inne Imie", "email": "inny@example.com"},
        headers=headers,
    )
    assert response.status_code == 409


def test_zapis_na_inne_wydarzenie_i_ponownie_po_anulowaniu():
    _, headers = nowy_uzytkownik()
    pierwszy = utworz_zapis(headers, event_id=1)
    utworz_zapis(headers, event_id=2)
    client.delete(f"/api/registrations/{pierwszy['id']}", headers=headers)
    utworz_zapis(headers, event_id=1)


# ---------- GET /api/registrations ----------

def test_moje_zgloszenia_200():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    response = client.get("/api/registrations", headers=headers)
    assert response.status_code == 200
    assert [z["id"] for z in response.json()] == [zapis["id"]]


def test_moje_zgloszenia_bez_tokena_401():
    response = client.get("/api/registrations")
    assert response.status_code == 401


# ---------- DELETE /api/registrations/{id} ----------

def test_anulowanie_200():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    response = client.delete(f"/api/registrations/{zapis['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"message": "Zapis anulowany"}
    lista = client.get("/api/registrations", headers=headers).json()
    assert lista == []


def test_anulowanie_bez_tokena_401():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    response = client.delete(f"/api/registrations/{zapis['id']}")
    assert response.status_code == 401


def test_anulowanie_zle_id_400():
    _, headers = nowy_uzytkownik()
    response = client.delete("/api/registrations/abc", headers=headers)
    assert response.status_code == 400


def test_anulowanie_nieistniejacego_404():
    _, headers = nowy_uzytkownik()
    response = client.delete("/api/registrations/999999", headers=headers)
    assert response.status_code == 404


def test_anulowanie_cudzego_zapisu_404():
    _, headers_wlasciciela = nowy_uzytkownik()
    _, headers_innego = nowy_uzytkownik()
    zapis = utworz_zapis(headers_wlasciciela)
    response = client.delete(
        f"/api/registrations/{zapis['id']}",
        headers=headers_innego,
    )
    assert response.status_code == 404


def test_ponowne_anulowanie_404():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    client.delete(f"/api/registrations/{zapis['id']}", headers=headers)
    response = client.delete(f"/api/registrations/{zapis['id']}", headers=headers)
    assert response.status_code == 404


# ---------- PUT /api/registrations/{id} ----------

def test_edycja_zapisu_200_i_wpis_historii():
    user, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)

    response = client.put(
        f"/api/registrations/{zapis['id']}",
        json={"name": "Nowe Imie", "email": "nowy@example.com"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Nowe Imie"
    assert response.json()["email"] == "nowy@example.com"

    historia = client.get(
        f"/api/registrations/{zapis['id']}/history",
        headers=headers,
    ).json()
    assert [wpis["action"] for wpis in historia] == ["created", "updated"]
    assert historia[1]["actor_user_id"] == user["id"]
    assert historia[1]["old_data"]["name"] == "Tester"
    assert historia[1]["new_data"]["name"] == "Nowe Imie"


def test_edycja_zle_dane_400():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    response = client.put(
        f"/api/registrations/{zapis['id']}",
        json={"name": "", "email": "zly-email"},
        headers=headers,
    )
    assert response.status_code == 400


def test_edycja_zle_id_400():
    _, headers = nowy_uzytkownik()
    response = client.put(
        "/api/registrations/abc",
        json={"name": "Tester", "email": "tester@example.com"},
        headers=headers,
    )
    assert response.status_code == 400


def test_edycja_bez_tokena_401():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    response = client.put(
        f"/api/registrations/{zapis['id']}",
        json={"name": "Tester", "email": "tester@example.com"},
    )
    assert response.status_code == 401


def test_edycja_nieistniejacego_404():
    _, headers = nowy_uzytkownik()
    response = client.put(
        "/api/registrations/999999",
        json={"name": "Tester", "email": "tester@example.com"},
        headers=headers,
    )
    assert response.status_code == 404


def test_edycja_cudzego_zapisu_404():
    _, headers_wlasciciela = nowy_uzytkownik()
    _, headers_innego = nowy_uzytkownik()
    zapis = utworz_zapis(headers_wlasciciela)
    response = client.put(
        f"/api/registrations/{zapis['id']}",
        json={"name": "Hacker", "email": "hacker@example.com"},
        headers=headers_innego,
    )
    assert response.status_code == 404


def test_edycja_anulowanego_zapisu_404():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    client.delete(f"/api/registrations/{zapis['id']}", headers=headers)
    response = client.put(
        f"/api/registrations/{zapis['id']}",
        json={"name": "Tester", "email": "tester@example.com"},
        headers=headers,
    )
    assert response.status_code == 404


# ---------- GET /api/registrations/{id}/history ----------

def test_historia_bez_tokena_401():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    response = client.get(f"/api/registrations/{zapis['id']}/history")
    assert response.status_code == 401


def test_historia_zle_id_400():
    _, headers = nowy_uzytkownik()
    response = client.get("/api/registrations/abc/history", headers=headers)
    assert response.status_code == 400


def test_historia_nieistniejacego_zapisu_404():
    _, headers = nowy_uzytkownik()
    response = client.get("/api/registrations/999999/history", headers=headers)
    assert response.status_code == 404


def test_historia_cudzego_zapisu_404():
    _, headers_wlasciciela = nowy_uzytkownik()
    _, headers_innego = nowy_uzytkownik()
    zapis = utworz_zapis(headers_wlasciciela)
    response = client.get(
        f"/api/registrations/{zapis['id']}/history",
        headers=headers_innego,
    )
    assert response.status_code == 404


# ---------- GET /api/registrations/history ----------

def test_historia_konta_200_zawiera_anulowane():
    _, headers = nowy_uzytkownik()
    pierwszy = utworz_zapis(headers, event_id=1)
    drugi = utworz_zapis(headers, event_id=2)
    client.delete(f"/api/registrations/{pierwszy['id']}", headers=headers)

    response = client.get("/api/registrations/history", headers=headers)
    assert response.status_code == 200
    wpisy = response.json()

    assert {(w["registration_id"], w["action"]) for w in wpisy} == {
        (pierwszy["id"], "created"),
        (pierwszy["id"], "deleted"),
        (drugi["id"], "created"),
    }
    for wpis in wpisy:
        assert wpis["event_title"]
        assert wpis["changed_at"]


def test_historia_konta_nie_pokazuje_cudzych_zgloszen():
    _, headers_innego = nowy_uzytkownik()
    utworz_zapis(headers_innego)
    _, headers = nowy_uzytkownik()
    response = client.get("/api/registrations/history", headers=headers)
    assert response.status_code == 200
    assert response.json() == []


def test_historia_konta_bez_tokena_401():
    response = client.get("/api/registrations/history")
    assert response.status_code == 401


# ---------- KM3 zmiana klienta: historia zmian i archiwum ----------

def test_historia_zapisuje_kto_i_kiedy_dodal_i_usunal():
    user, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    client.delete(f"/api/registrations/{zapis['id']}", headers=headers)

    response = client.get(
        f"/api/registrations/{zapis['id']}/history",
        headers=headers,
    )
    assert response.status_code == 200
    historia = response.json()

    assert [wpis["action"] for wpis in historia] == ["created", "deleted"]
    for wpis in historia:
        assert wpis["registration_id"] == zapis["id"]
        assert wpis["actor_user_id"] == user["id"]
        assert wpis["actor_email"] == user["email"]
        assert wpis["changed_at"]

    assert historia[0]["new_data"]["id"] == zapis["id"]
    assert historia[1]["old_data"]["id"] == zapis["id"]


def test_usuniety_zapis_zostaje_w_archiwum():
    _, headers = nowy_uzytkownik()
    zapis = utworz_zapis(headers)
    client.delete(f"/api/registrations/{zapis['id']}", headers=headers)

    with backend.get_connection() as conn:
        wiersz = conn.execute(
            "SELECT deleted_at FROM registrations WHERE id = %s",
            (zapis["id"],),
        ).fetchone()

    assert wiersz is not None
    assert wiersz["deleted_at"] is not None


def test_zalozenie_konta_zapisuje_historie():
    user = zaloz_konto()

    with backend.get_connection() as conn:
        wpisy = conn.execute(
            "SELECT action, actor_user_id FROM history WHERE target_user_id = %s",
            (user["id"],),
        ).fetchall()

    assert len(wpisy) == 1
    assert wpisy[0]["action"] == "created"
    assert wpisy[0]["actor_user_id"] == user["id"]
