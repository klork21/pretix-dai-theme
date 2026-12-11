"""
Nur EINE Mail pro Kartenkauf.

pretix schickt bei jeder Bestellung sofort „Bestellung eingegangen" und,
sobald PAYONE die Zahlung meldet, „Du bist dabei!" mit den Tickets. Bei
Kartenzahlung kommen beide innerhalb einer Minute an (Testkauf,
09.12.2026). pretix selbst kann nur beide zusammen abschalten
(`mail_sales_channel_placed_paid`), deshalb haelt dieser Filter die erste
zurueck.

Zurueckgehalten wird NUR die Bestellbestaetigung einer noch offenen
Bestellung, die ueber PAYONE bezahlt wird. Alles andere geht unveraendert
raus: Ticket-Mail, kostenlose Bestellungen, Zahlung fehlgeschlagen,
Ablauf-Erinnerung, Manuelle Zahlung (dort steht die Bankverbindung in der
ersten Mail).

Wer die Zahlung abbricht, bekommt dadurch erst die Ablauf-Erinnerung mit
dem Bestell-Link. Zurueckgehaltene Mails stehen im Backend unter
Bestellung -> E-Mail-Verlauf als „zurueckgehalten" und lassen sich dort
von Hand doch noch senden.
"""
import logging

from django.dispatch import receiver

from pretix.base.signals import email_filter

logger = logging.getLogger(__name__)

AKTION_BESTELLT = "pretix.event.order.email.order_placed"


def ist_bestellbestaetigung(order, subject):
    """Ist diese Mail die „Bestellung eingegangen"-Mail der Bestellung?

    pretix legt den Log-Eintrag mit dem Betreff an, bevor die Mail
    verschickt wird (der Versand startet erst nach dem Speichern). Der
    Betreff unterscheidet sie von allen anderen Mails der Bestellung.
    """
    for eintrag in order.all_logentries().filter(action_type=AKTION_BESTELLT):
        if (eintrag.parsed_data or {}).get("subject") == subject:
            return True
    return False


def zahlt_ueber_payone(order):
    return order.payments.filter(provider__startswith="payone").exists()


def zurueckhalten(order, subject):
    if order is None or order.status != order.STATUS_PENDING:
        return False
    return zahlt_ueber_payone(order) and ist_bestellbestaetigung(order, subject)


@receiver(email_filter, dispatch_uid="dai_theme_eine_mail")
def nur_eine_mail(sender, message, order=None, outgoing_mail=None, **kwargs):
    from pretix.base.services.mail import WithholdMailException

    subject = outgoing_mail.subject if outgoing_mail is not None else message.subject
    try:
        halten = zurueckhalten(order, subject)
    except Exception:
        # Im Zweifel lieber zwei Mails als keine.
        logger.exception("D.AI: Pruefung der Bestellbestaetigung fehlgeschlagen")
        halten = False
    if halten:
        raise WithholdMailException(
            "D.AI: nur eine Mail",
            "Bestellbestaetigung zurueckgehalten, die Ticket-Mail folgt "
            "nach der Zahlung (pretix_dai_theme/eine_mail.py).",
        )
    return message
