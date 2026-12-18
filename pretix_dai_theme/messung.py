"""
Reichweitenmessung im Shop: Plausible, dieselbe Seite wie die Website.

WARUM NICHT DAS FERTIGE PLAUSIBLE-SKRIPT: Es meldet die volle Adresse
jeder Seite. Auf Bestellseiten steht darin der geheime Schluessel, mit
dem sich die Bestellung oeffnen laesst; auf Gutscheinseiten der Code.
Hier nennt deshalb der SERVER dem Skript einen bereinigten Pfad aus einer
festen Liste (`_seite`). Was nicht auf der Liste steht, wird nicht
gemeldet. Zugleich laeuft so kein fremdes Skript im Shop: messung.js
liegt bei uns und schickt nur vier Felder an die Plausible-Schnittstelle.

WANN EIN KAUF ZAEHLT: Sobald die Bestellung bezahlt ist, meldet der SERVER
den Kauf (kaufmeldung.py, seit 18.12.2026). Vorher zaehlte er nur, wenn der
Kaeufer auf die Bestellseite zurueckkam; aus dem Instagram-Browser mit
PayPal kam fast niemand zurueck. Die Bestellseite meldet weiter nur ihren
Seitenaufruf.
"""
import json
import logging
from urllib.parse import urlsplit

import requests
from django.dispatch import receiver
from django.template.loader import get_template
from django.templatetags.static import static
from django.utils.timezone import now
from django_scopes import scopes_disabled

from pretix.base.models import Order
from pretix.base.services.tasks import TransactionAwareTask
from pretix.base.signals import order_paid, periodic_task
from pretix.celery_app import app
from pretix.helpers.http import get_client_ip
from pretix.presale.signals import html_head, order_meta_from_request, process_response

from . import kaufmeldung

logger = logging.getLogger(__name__)

PLAUSIBLE = "https://plausible.io"


def _plausible_domain(sender, request):
    """Die Website-Domain, wenn der Shop auf einer Subdomain davon laeuft.

    Sonst leer, und es wird nichts gemessen: So schicken Testumgebungen
    (localhost, andere Domains) nie Zahlen in die echte Statistik.
    """
    if sender.testmode or not sender.live:
        return ""
    website = urlsplit(str(sender.settings.get("imprint_url") or "")).hostname or ""
    website = website.removeprefix("www.")
    shop = request.get_host().split(":")[0]
    return website if website and shop.endswith("." + website) else ""


def _seite(request):
    """Der bereinigte Pfad, oder None, wenn die Seite nicht gemeldet wird."""
    treffer = request.resolver_match
    if treffer is None:
        return None
    if treffer.url_name == "event.index":
        return "/shop"
    if treffer.url_name == "event.redeem":
        return "/shop/gutschein"
    if treffer.url_name == "event.checkout":
        schritt = treffer.kwargs.get("step")
        return {
            "questions": "/shop/kasse/daten",
            "confirm": "/shop/kasse/pruefen",
        }.get(schritt)
    if treffer.url_name == "event.order":
        return "/shop/bestellung"
    return None


@receiver(html_head, dispatch_uid="dai_theme_messung_head")
def add_messung(sender, request=None, **kwargs):
    # Auf der Zahlungsseite laeuft nichts, was dort nicht gebraucht wird
    # (PCI DSS 6.4.3, Hinweis in pretix' Signal-Doku).
    if request is None or getattr(request, "pci_dss_payment_page", False):
        return ""
    try:
        domain = _plausible_domain(sender, request)
        seite = _seite(request) if domain else None
        if not seite:
            return ""
    except Exception:
        # Eine Statistik darf nie den Verkauf stoeren.
        logger.exception("Messung uebersprungen")
        return ""

    request._dai_messung = True
    return get_template("pretix_dai_theme/messung.html").render(
        {
            "js": static("pretix_dai_theme/messung.js"),
            "domain": domain,
            "seite": seite,
        }
    )


@receiver(process_response, dispatch_uid="dai_theme_messung_csp")
def allow_plausible(sender, request=None, response=None, **kwargs):
    """Erlaubt dem Browser die Verbindung zu Plausible, nur wo gemessen wird."""
    if not getattr(request, "_dai_messung", False):
        return response
    from pretix.base.middleware import _merge_csp, _parse_csp, _render_csp

    csp = (
        _parse_csp(response["Content-Security-Policy"])
        if "Content-Security-Policy" in response
        else {}
    )
    _merge_csp(csp, {"connect-src": [PLAUSIBLE]})
    response["Content-Security-Policy"] = _render_csp(csp)
    return response


# --- Kauf vom Server melden (kaufmeldung.py) --------------------------------


@receiver(order_meta_from_request, dispatch_uid="dai_theme_kauf_merken")
def kauf_merken(sender, request=None, **kwargs):
    """Beim Anlegen der Bestellung: Ziel der Meldung, IP und Browser merken."""
    if request is None:
        return {}
    try:
        domain = _plausible_domain(sender, request)
        shop = request.scheme + "://" + request.get_host()
        return kaufmeldung.merken(domain, shop, get_client_ip(request), request.headers.get("User-Agent", ""))
    except Exception:
        logger.exception("Kauf nicht gemerkt")
        return {}


@receiver(order_paid, dispatch_uid="dai_theme_kauf_bezahlt")
def kauf_bezahlt(sender, order=None, **kwargs):
    if order is None or order.testmode:
        return
    try:
        if kaufmeldung.SCHLUESSEL in (order.meta_info or ""):
            # Laeuft erst, wenn die Zahlung in der Datenbank steht.
            kauf_melden.apply_async(args=(order.pk,))
    except Exception:
        logger.exception("Kaufmeldung nicht eingeplant")


def _meta(order):
    try:
        return json.loads(order.meta_info) if order.meta_info else {}
    except (TypeError, ValueError):
        return {}


def _vergessen(order, meta):
    order.meta_info = json.dumps(kaufmeldung.vergessen(meta))
    order.save(update_fields=["meta_info"])


@app.task(base=TransactionAwareTask, bind=True, max_retries=3, default_retry_delay=120, acks_late=True)
def kauf_melden(self, order_pk):
    with scopes_disabled():
        order = Order.objects.filter(pk=order_pk).first()
        if order is None:
            return
        meta = _meta(order)
        teile = kaufmeldung.meldung(meta)
        if teile is None:
            return  # schon gemeldet oder nichts gemerkt
        url, daten, kopf = teile
        try:
            antwort = requests.post(url, json=daten, headers=kopf, timeout=10)
        except requests.RequestException as fehler:
            if self.request.retries < self.max_retries:
                raise self.retry(exc=fehler)
            logger.warning("Kaufmeldung an Plausible gescheitert: %s", fehler)
            _vergessen(order, meta)
            return
        if antwort.status_code >= 500 and self.request.retries < self.max_retries:
            raise self.retry()
        if antwort.status_code >= 300:
            logger.warning("Plausible lehnt Kaufmeldung ab: HTTP %s", antwort.status_code)
        _vergessen(order, meta)


@receiver(periodic_task, dispatch_uid="dai_theme_kauf_aufraeumen")
def kauf_aufraeumen(sender, **kwargs):
    """IP und Browser nie laenger als zwei Tage halten, auch bei unbezahlten Bestellungen."""
    try:
        with scopes_disabled():
            alt = Order.objects.filter(
                datetime__lt=now() - kaufmeldung.AUFBEWAHRUNG,
                meta_info__contains=kaufmeldung.SCHLUESSEL,
            )
            for order in alt.iterator():
                meta = _meta(order)
                if kaufmeldung.SCHLUESSEL in meta:
                    _vergessen(order, meta)
    except Exception:
        logger.exception("Aufraeumen der Kaufmeldungen gescheitert")
