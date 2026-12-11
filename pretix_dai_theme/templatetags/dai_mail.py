"""Bausteine fuer email.html: Text zerlegen, Ticketkarte fuellen."""
import base64
import re
from functools import lru_cache
from pathlib import Path

from django import template
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe
from django.utils.translation import get_language

register = template.Library()

_STATIC = Path(__file__).resolve().parent.parent / "static" / "pretix_dai_theme"

TEXTE = {
    "de": {
        "ticket_fuer": "Ticket für",
        "tickets_fuer": "Tickets für",
        "bestellung": "Bestellung",
        "ort_offen": "Location & Einlass",
        "ort_folgt": "folgen per Mail",
        "ort": "Location",
        "gesamt": "Gesamt",
        "knopf_ticket": "Zu deinen Tickets",
        "knopf_bestellung": "Zu deiner Bestellung",
        "dein_ticket": "Dein Ticket",
        "name_titel": "Neuer Name?",
        "name_text": "Ändern kannst du ihn bis 48 Stunden vor Beginn über den Knopf oben. Dort kannst du dein Ticket auch nochmal laden.",
        "laden_titel": "Nochmal laden?",
        "laden_text": "Dein Ticket findest du jederzeit über den Knopf oben.",
        "bald_mehr": "Bald mehr",
        "bald_titel": "Wer, wo, wann?",
        "bald_text": "Line-up, Location und Einlasszeit verraten wir dir rechtzeitig per Mail und auf",
        "impressum": "Impressum",
        "datenschutz": "Datenschutz",
        "grund": "Du bekommst diese Mail, weil du Tickets bestellt hast.",
        "grund_position": "Du bekommst diese Mail, weil jemand ein Ticket für dich bestellt hat.",
    },
    "en": {
        "ticket_fuer": "Ticket for",
        "tickets_fuer": "Tickets for",
        "bestellung": "Order",
        "ort_offen": "Venue & entry",
        "ort_folgt": "coming by email",
        "ort": "Venue",
        "gesamt": "Total",
        "knopf_ticket": "Go to your tickets",
        "knopf_bestellung": "Go to your order",
        "dein_ticket": "Your ticket",
        "name_titel": "New name?",
        "name_text": "You can change it up to 48 hours before the event using the button above. You can download your ticket again there too.",
        "laden_titel": "Need it again?",
        "laden_text": "You can always find your ticket using the button above.",
        "bald_mehr": "More soon",
        "bald_titel": "Who, where, when?",
        "bald_text": "We'll share the line-up, venue and entry time in good time by email and on",
        "impressum": "Imprint",
        "datenschutz": "Privacy",
        "grund": "You are receiving this email because you ordered tickets.",
        "grund_position": "You are receiving this email because someone ordered a ticket for you.",
    },
}


def harte_umbrueche(text):
    """Einfache Zeilenwechsel bleiben Zeilenwechsel.

    pretix zieht sie in Mails zusammen; „…auf dich!" und „Dein D.AI-Team"
    standen dadurch in einer Zeile. Absaetze (Leerzeilen) bleiben unberuehrt.
    """
    # Nach <br> nicht noch einmal: In der Signatur setzt pretix es selbst.
    text = str(text).replace("\r\n", "\n")
    return re.sub(r"(?<=\S)(?<!<br>) ?\n(?=\S)", "  \n", text)


def ohne_dai_links(html):
    """„D.AI" ist unser Name, keine Adresse.

    pretix haelt ihn fuer eine Domain und verlinkt ihn auf http://d.ai/ —
    eine fremde Seite. Nur genau diese Links fallen weg, der Text bleibt.
    """
    return re.sub(
        r'<a\b[^>]*\bhref="https?://d\.ai/?"[^>]*>(.*?)</a>',
        r"\1",
        str(html),
        flags=re.IGNORECASE | re.DOTALL,
    )


@register.filter
def dai_sauber(html):
    return mark_safe(ohne_dai_links(html))


@register.simple_tag
def dai_texte():
    return TEXTE["de" if (get_language() or "de").startswith("de") else "en"]


@register.simple_tag
def dai_ueberschrift(subject):
    """Die grosse Aussage kommt aus dem Betreff.

    „Du bist dabei! Deine Tickets – ABCDE" -> gross „Du bist [dabei]."
    Jeder andere Betreff steht kleiner da, ohne Bestellnummer am Ende.
    So bleibt alles in pretix editierbar.
    """
    subject = str(subject).strip()
    kurz, ausruf, _rest = subject.partition("!")
    woerter = kurz.split()
    if ausruf and 2 <= len(woerter) <= 4 and len(kurz) <= 22:
        return {"anfang": " ".join(woerter[:-1]), "markiert": woerter[-1]}
    return {"text": re.sub(r"\s+[–-]\s+[A-Z0-9]{5,}$", "", subject)}


@register.simple_tag
def dai_teile(body):
    """Zerlegt den fertigen Text in Anrede, Haupttext und Gruss.

    Anrede: erster Absatz, kurz, endet mit Komma. Gruss: letzter Absatz
    aus genau zwei kurzen Zeilen ohne Link. Passt etwas nicht, bleibt es
    im Haupttext — verloren geht nie etwas.
    """
    html = ohne_dai_links(body)
    # Leere Absaetze: {payment_info} ist je nach Zahlungsart leer.
    html = re.sub(r"<p>(?:\s|<br\s*/?>)*</p>", "", html).strip()
    teile = {"anrede": "", "text": html, "gruss_1": "", "gruss_2": ""}

    m = re.match(r"<p>((?:(?!</p>).)*)</p>", html, flags=re.DOTALL)
    if m and "<br" not in m[1]:
        rein = strip_tags(m[1]).strip()
        if rein.endswith(",") and len(rein) <= 60:
            teile["anrede"] = mark_safe(m[1])
            html = html[m.end():].strip()

    m = re.search(r"<p>((?:(?!</?p>).)*)</p>$", html, flags=re.DOTALL)
    if m and "<a" not in m[1]:
        zeilen = re.split(r"<br\s*/?>", m[1])
        if len(zeilen) == 2 and all(0 < len(strip_tags(z).strip()) <= 60 for z in zeilen):
            zweite = zeilen[1].strip()
            # „dein D.AI-Team" steht im Entwurf gross am Zeilenanfang.
            teile["gruss_1"] = mark_safe(zeilen[0].strip())
            teile["gruss_2"] = mark_safe(zweite[:1].upper() + zweite[1:])
            html = html[: m.start()].strip()

    teile["text"] = mark_safe(html)
    return teile


@register.simple_tag
def dai_karte(order, position=None):
    """Was auf der Ticketkarte steht — oder None, wenn es keine gibt.

    DATENSCHUTZ: Mails an einzelne Ticketinhaber (`position`) zeigen NUR
    deren Ticket. Namen der anderen und der Gesamtpreis gehen nur an die
    Person, die bestellt hat.
    """
    if not order or order.status not in ("n", "p"):
        return None
    alle = list(
        order.positions.select_related("item", "variation", "addon_to").order_by("positionid")
    )
    if position:
        alle = [p for p in alle if p.pk == position.pk or p.addon_to_id == position.pk]
    if not alle:
        return None

    produkte, namen = {}, []
    for p in alle:
        titel = str(p.item.name)
        if p.variation:
            titel += " – " + str(p.variation.value)
        schluessel = (bool(p.addon_to_id), titel)
        produkte[schluessel] = produkte.get(schluessel, 0) + 1
        if p.attendee_name and not p.addon_to_id:
            namen.append(p.attendee_name)

    return {
        "produkte": [
            {"titel": titel, "anzahl": n, "addon": addon}
            for (addon, titel), n in produkte.items()
        ],
        "namen": namen,
        "gesamt": None if position else order.total,
        "bezahlt": order.status == "p",
        "name_aenderbar": (position or order).can_modify_answers,
    }


@lru_cache(maxsize=None)
def _als_data_uri(name):
    inhalt = (_STATIC / name).read_bytes()
    return "data:image/png;base64," + base64.b64encode(inhalt).decode("ascii")


@register.simple_tag
def dai_bild(name):
    """Bild fest in der Mail statt als Adresse.

    pretix haengt es beim Versand als eingebettetes Bild (CID) an. So
    braucht die Mail keinen Abruf vom Server und erscheint auch dort, wo
    externe Bilder gesperrt sind.
    """
    return mark_safe(_als_data_uri(name))


@register.simple_tag
def dai_links(event):
    from ..signals import _website

    website = _website(event)
    return {
        "impressum": f"{website}/imprint" if website else "",
        "datenschutz": str(event.settings.get("privacy_url") or "") if event else "",
    }
