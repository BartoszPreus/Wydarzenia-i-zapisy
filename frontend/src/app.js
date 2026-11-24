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

function utworz(tag, klasa, tekst) {
  const element = document.createElement(tag);
  if (klasa) {
    element.className = klasa;
  }
  if (tekst !== undefined) {
    element.textContent = tekst;
  }
  return element;
}

function dataIGodzina(tekst) {
  return new Date(tekst).toLocaleString("pl-PL", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function kafelekDaty(tekst) {
  const data = new Date(tekst);
  const kafelek = utworz("div", "data-kafelek");
  kafelek.appendChild(utworz("small", "", data.toLocaleString("pl-PL", { month: "short" })));
  kafelek.appendChild(utworz("strong", "", data.getDate()));
  return kafelek;
}

function dodajLink(menu, adres, tekst) {
  const aktualnaStrona = window.location.pathname.split("/").pop() || "index.html";

  if (adres === aktualnaStrona) {
    menu.appendChild(utworz("strong", "zakladka", tekst));
    return;
  }

  const link = utworz("a", "zakladka", tekst);
  link.href = adres;
  menu.appendChild(link);
}

async function pokazMenu() {
  const menu = document.getElementById("menu");
  if (!menu) {
    return;
  }
  menu.textContent = "";

  const logo = utworz("a", "logo", "Poznań");
  logo.href = "index.html";
  logo.appendChild(utworz("span", "", "StudentEvents"));
  menu.appendChild(logo);

  dodajLink(menu, "index.html", "Wydarzenia");

  if (!czyZalogowany()) {
    const konto = utworz("span", "konto");
    menu.appendChild(konto);
    dodajLink(menu, "login.html", "Zaloguj się");

    const rejestracja = utworz("a", "przycisk", "Załóż konto");
    rejestracja.href = "register.html";
    menu.appendChild(rejestracja);
    return;
  }

  dodajLink(menu, "registrations.html", "Moje zgłoszenia");
  dodajLink(menu, "history.html", "Historia zmian");

  const konto = utworz("span", "konto");
  menu.appendChild(konto);

  const wyloguj = utworz("button", "przycisk-jasny", "Wyloguj się");
  wyloguj.type = "button";
  wyloguj.addEventListener("click", () => {
    sessionStorage.removeItem("access_token");
    zapamietajPowiadomienie("Wylogowano.");
    window.location.href = "index.html";
  });
  menu.appendChild(wyloguj);

  try {
    const user = await api("/api/auth/me");
    konto.textContent = user.name;
  } catch {
    konto.textContent = "";
  }
}

function pokazPowiadomienie(tekst) {
  const okno = utworz("div", "powiadomienie", tekst);
  okno.setAttribute("role", "status");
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
