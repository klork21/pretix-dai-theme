"""
Das Mail-Design des Shops, im Stil des Onepagers.

Auswahl in pretix: Einstellungen -> E-Mail -> E-Mail-Design -> „D.AI".
Vorlage: templates/pretix_dai_theme/email.html, die Zerlegung des Textes
steht in templatetags/dai_mail.py.

ACHTUNG BEIM LIVEGANG: Erst wenn ALLE Server (Web und Worker) dieses
Theme haben, darf das Design ausgewaehlt werden. pretix schlaegt den
gewaehlten Namen ohne Rueckfall nach — ein Server, der „dai" nicht kennt,
bricht beim Mailversand mit KeyError ab. Aus demselben Grund vor einem
Rollback oder dem Abschalten des Plugins zuerst auf „Standard"
zurueckstellen.
"""
from pretix.base.email import TemplateBasedMailRenderer

from .templatetags.dai_mail import harte_umbrueche

# pretix rechnet alle <style>-Bloecke in die Elemente und wirft sie danach
# weg. Schriften und die Handy-Regeln lassen sich nicht inlinen, sie kommen
# deshalb NACH dem Rendern dazu. Wer sie ignoriert (Gmail: Schriften,
# Outlook: beides), bekommt trotzdem eine vollstaendige Mail.
KOPF_STIL = """<style>
@font-face{font-family:'Anton';src:url('https://daifestival.dance/fonts/anton-latin.woff2') format('woff2');}
@font-face{font-family:'Funnel Display';src:url('https://daifestival.dance/fonts/funnel-display-latin.woff2') format('woff2');font-weight:300 800;}
@media only screen and (max-width:520px){
.pad{padding-left:20px !important;padding-right:20px !important}
.gross{font-size:52px !important;line-height:56px !important}
.mittel{font-size:32px !important;line-height:38px !important}
.titel{font-size:27px !important;line-height:32px !important}
.karte{padding-left:18px !important;padding-right:18px !important}
.sp{display:block !important;width:100% !important;box-sizing:border-box !important;padding-left:0 !important;padding-right:0 !important}
.sp2{padding-top:26px !important}
}
</style>"""


class DaiMailRenderer(TemplateBasedMailRenderer):
    verbose_name = "D.AI"
    identifier = "dai"
    # pretix verlangt ein Vorschaubild; das Logo reicht.
    thumbnail_filename = "pretix_dai_theme/mail-logo.png"
    template_name = "pretix_dai_theme/email.html"

    def compile_markdown(self, plaintext, context=None):
        return super().compile_markdown(harte_umbrueche(plaintext), context)

    # Gleiche Signatur wie in pretix: es prueft die Parameternamen und
    # uebergibt `context` nur, wenn es ihn hier findet.
    def render(self, plain_body, plain_signature, subject, order=None, position=None, context=None):
        html = super().render(plain_body, plain_signature, subject, order, position, context)
        return html.replace("</head>", KOPF_STIL + "</head>", 1)
