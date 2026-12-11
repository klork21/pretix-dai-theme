# pretix-dai-theme

Plugin für [pretix](https://pretix.eu): Gestaltung des Ticketshops und der
Mails des D.AI-Festivals.

Der Shop läuft mit einem unveränderten pretix 2026.8 (Image
`pretix/standalone`), diesem Plugin und dem Plugin
[pretix-payone](https://pypi.org/project/pretix-payone/).

## Installation

    pip install .
    find pretix_dai_theme/locale -name '*.po' -exec sh -c 'msgfmt -o "${1%.po}.mo" "$1"' _ {} \;
    python -m pretix rebuild

Danach im Backend unter Einstellungen → Erweiterungen aktivieren.

## Lizenz

Der Code steht unter der GNU Affero General Public License v3.

Nicht unter dieser Lizenz stehen die Logos und Marken in
`pretix_dai_theme/static/` (D.AI, BW-Bank GiroXtend); alle Rechte daran
bleiben bei den jeweiligen Inhabern. Die Schriften Anton und Funnel Display
stehen unter der SIL Open Font License 1.1.
