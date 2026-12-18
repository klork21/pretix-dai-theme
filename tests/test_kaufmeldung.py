"""Ohne pretix lauffaehig: python3 -m unittest discover -s tests"""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pretix_dai_theme"))
import kaufmeldung as k  # noqa: E402

JETZT = datetime(2026, 12, 18, 16, 0, tzinfo=timezone.utc)
IPHONE = "Mozilla/5.0 (iPhone) Instagram 300"


class Merken(unittest.TestCase):
    def test_merkt_ziel_ip_und_browser(self):
        m = k.merken("daifestival.dance", "https://tickets.daifestival.dance/", " 203.0.113.7 ", IPHONE, JETZT)
        self.assertEqual(
            m,
            {
                "dai_messung": {
                    "d": "daifestival.dance",
                    "u": "https://tickets.daifestival.dance/shop/bestellung",
                    "ip": "203.0.113.7",
                    "ua": IPHONE,
                    "t": "2026-12-18T16:00:00+00:00",
                }
            },
        )

    def test_nichts_ohne_domain_oder_ip(self):
        # Testmodus, nicht live, fremde Domain: _plausible_domain liefert "".
        self.assertEqual(k.merken("", "https://x", "203.0.113.7", IPHONE), {})
        self.assertEqual(k.merken("daifestival.dance", "https://x", None, IPHONE), {})

    def test_kuerzt_lange_browserkennung(self):
        m = k.merken("d", "https://x", "1.2.3.4", "a" * 5000, JETZT)
        self.assertEqual(len(m["dai_messung"]["ua"]), k.MAX_UA)


class Meldung(unittest.TestCase):
    def test_meldet_ziel_mit_ip_des_kaeufers_ohne_bestelldaten(self):
        meta = {"unlock_hashes": ["x"], **k.merken("daifestival.dance", "https://tickets.daifestival.dance", "203.0.113.7", IPHONE, JETZT)}
        url, daten, kopf = k.meldung(meta)
        self.assertEqual(url, "https://plausible.io/api/event")
        self.assertEqual(daten, {"name": "Ticket gekauft", "url": "https://tickets.daifestival.dance/shop/bestellung", "domain": "daifestival.dance"})
        self.assertEqual(kopf["X-Forwarded-For"], "203.0.113.7")
        self.assertEqual(kopf["User-Agent"], IPHONE)

    def test_nichts_ohne_gemerkte_daten(self):
        self.assertIsNone(k.meldung({}))
        self.assertIsNone(k.meldung(None))
        self.assertIsNone(k.meldung({"dai_messung": "kaputt"}))
        self.assertIsNone(k.meldung({"dai_messung": {"d": "x"}}))


class Vergessen(unittest.TestCase):
    def test_entfernt_nur_die_messdaten(self):
        meta = {"unlock_hashes": ["x"], **k.merken("d", "https://x", "1.2.3.4", IPHONE, JETZT)}
        self.assertEqual(k.vergessen(meta), {"unlock_hashes": ["x"]})
        self.assertIn("dai_messung", meta)  # Original bleibt unveraendert


if __name__ == "__main__":
    unittest.main()
