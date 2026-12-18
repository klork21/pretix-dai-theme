"""
Kauf an Plausible melden, vom SERVER statt aus dem Browser.

WARUM: Bis 18.12.2026 zaehlte ein Kauf nur, wenn der Kaeufer nach dem
Bezahlen auf die Bestellseite zurueckkam. Die meisten kommen aber aus dem
Instagram-Browser, PayPal springt in die App, und viele kommen nie zurueck.
Plausible sah deshalb keinen einzigen Kauf.

WIE: Beim Anlegen der Bestellung (Signal order_meta_from_request) merkt sich
der Shop an der Bestellung, wohin gemeldet wird, und IP und Browserkennung
des Kaeufers. Ist die Bestellung bezahlt (order_paid), meldet eine
Hintergrundaufgabe "Ticket gekauft" an Plausible, mit genau dieser IP und
Browserkennung. So ordnet Plausible den Kauf demselben Besuch zu wie die
Seitenaufrufe davor, also derselben Quelle (Instagram, Newsletter, ...),
genau wie das eigene Skript es tun wuerde.

DATENSCHUTZ: IP und Browserkennung stehen nur so lange an der Bestellung,
bis gemeldet ist, und werden danach geloescht; spaetestens nach zwei Tagen
raeumt die regelmaessige Aufgabe sie weg (auch bei nie bezahlten
Bestellungen). Plausible speichert IPs nicht, es bildet daraus einen
taeglich wechselnden Besucher-Hash. Kein Bestellcode, kein Schluessel,
kein Name, kein Betrag geht an Plausible.

Diese Datei kennt weder Django noch pretix, damit die Logik ohne Server
getestet werden kann (tests/test_kaufmeldung.py). Die Andockpunkte stehen
in messung.py.
"""
from datetime import datetime, timedelta, timezone

PLAUSIBLE_EVENT = "https://plausible.io/api/event"
KAUF_ZIEL = "Ticket gekauft"
SCHLUESSEL = "dai_messung"
AUFBEWAHRUNG = timedelta(days=2)
MAX_UA = 400


def merken(domain, shop_basis, ip, browser, jetzt=None):
    """Was an der Bestellung gemerkt wird, oder {} wenn nichts zu messen ist."""
    if not domain or not ip:
        return {}
    jetzt = jetzt or datetime.now(timezone.utc)
    return {
        SCHLUESSEL: {
            "d": domain,
            "u": shop_basis.rstrip("/") + "/shop/bestellung",
            "ip": ip.strip(),
            "ua": (browser or "")[:MAX_UA],
            "t": jetzt.isoformat(timespec="seconds"),
        }
    }


def meldung(meta):
    """(url, json, headers) fuer Plausible, oder None ohne gemerkte Daten."""
    m = (meta or {}).get(SCHLUESSEL)
    if not isinstance(m, dict) or not m.get("d") or not m.get("ip"):
        return None
    return (
        PLAUSIBLE_EVENT,
        {"name": KAUF_ZIEL, "url": m.get("u", ""), "domain": m["d"]},
        {
            "User-Agent": m.get("ua") or "pretix",
            "X-Forwarded-For": m["ip"],
            "Content-Type": "application/json",
        },
    )


def vergessen(meta):
    """Dieselben Meta-Daten ohne IP und Browserkennung (neues dict)."""
    return {k: v for k, v in (meta or {}).items() if k != SCHLUESSEL}

