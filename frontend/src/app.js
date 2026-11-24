const API = "http://localhost:8000";

function pobierzToken() {
  return sessionStorage.getItem("access_token");
}

function czyZalogowany() {
  return pobierzToken() !== null;
}

async function api(sciezka, metoda = "GET", dane = null) {
  const token = pobierzToken();
  const naglowki = {};

  if (token) {
    naglowki.Authorization = `Bearer ${token}`;
  }
  if (dane) {
    naglowki["Content-Type"] = "application/json";
  }

  let response;
  try {
    response = await fetch(API + sciezka, {
      method: metoda,
      headers: naglowki,
      body: dane ? JSON.stringify(dane) : undefined,
      cache: "no-store",
    });
  } catch {
    throw new Error("Nie udało się połączyć z serwerem.");
  }

  const wynik = await response.json();

  if (response.status === 401 && token) {
    sessionStorage.removeItem("access_token");
    pokazMenu();
    throw new Error("Sesja wygasła. Zaloguj się ponownie.");
  }
  if (!response.ok) {
    throw new Error(wynik.detail || "Wystąpił błąd.");
  }
  return wynik;
}

function dodajLink(menu, adres, tekst) {
  const aktualnaStrona = window.location.pathname.split("/").pop() || "index.html";

  if (adres === aktualnaStrona) {
    const biezaca = document.createElement("strong");
    biezaca.textContent = tekst;
    menu.appendChild(biezaca);
    return;
  }

  const link = document.createElement("a");
  link.href = adres;
  link.textContent = tekst;
  menu.appendChild(link);
}

async function pokazMenu() {
  const menu = document.getElementById("menu");
  menu.textContent = "";

  dodajLink(menu, "index.html", "Wydarzenia");

  if (!czyZalogowany()) {
    dodajLink(menu, "login.html", "Zaloguj się");
    dodajLink(menu, "register.html", "Załóż konto");
    return;
  }

  dodajLink(menu, "registrations.html", "Moje zgłoszenia");
  dodajLink(menu, "history.html", "Historia zmian");

  const konto = document.createElement("span");
  konto.className = "konto";
  menu.appendChild(konto);

  const wyloguj = document.createElement("button");
  wyloguj.type = "button";
  wyloguj.textContent = "Wyloguj się";
  wyloguj.addEventListener("click", () => {
    sessionStorage.removeItem("access_token");
    zapamietajPowiadomienie("Wylogowano.");
    window.location.href = "index.html";
  });
  menu.appendChild(wyloguj);

  try {
    const user = await api("/api/auth/me");
    konto.textContent = `Zalogowany: ${user.name}`;
  } catch {
    konto.textContent = "";
  }
}

function pokazPowiadomienie(tekst) {
  const okno = document.createElement("div");
  okno.className = "powiadomienie";
  okno.setAttribute("role", "status");
  okno.textContent = tekst;
  document.body.appendChild(okno);
  setTimeout(() => okno.remove(), 4000);
}

function zapamietajPowiadomienie(tekst) {
  sessionStorage.setItem("powiadomienie", tekst);
}

function przejdzZPowrotem(adres) {
  const strona = window.location.pathname.split("/").pop() + window.location.search;
  sessionStorage.setItem("powrot", strona);
  window.location.href = adres;
}

pokazMenu();

const zapamietane = sessionStorage.getItem("powiadomienie");
if (zapamietane) {
  sessionStorage.removeItem("powiadomienie");
  pokazPowiadomienie(zapamietane);
}
