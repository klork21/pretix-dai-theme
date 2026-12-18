/* ============================================================
   D.AI Ticketshop: Seitenaufrufe an Plausible melden.

   Der Pfad kommt bereinigt vom Server (messung.py), NIE aus
   location.pathname: Dort steht auf Bestellseiten der geheime
   Schluessel der Bestellung. Aus der Adresszeile werden nur die
   UTM-Parameter uebernommen, vom Verweis nur die fremde Domain.
   Keine Cookies, kein localStorage.
   ============================================================ */
(function () {
  'use strict';

  var tag = document.getElementById('dai-messung');
  if (!tag || !tag.dataset.domain || !tag.dataset.seite) return;

  var ERLAUBT = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'];
  // Wer von der Bezahlung zurueckkommt, kommt nicht „von PayPal".
  var KEINE_QUELLE = /(^|\.)(paypal\.com|payone\.com|pay1\.de|payone\.de)$/;

  function adresse() {
    var aus = new URLSearchParams();
    var ein = new URLSearchParams(window.location.search);
    ERLAUBT.forEach(function (name) {
      var wert = ein.get(name);
      if (wert) aus.set(name, wert.slice(0, 100));
    });
    var text = aus.toString();
    return window.location.origin + tag.dataset.seite + (text ? '?' + text : '');
  }

  function quelle() {
    try {
      var von = new URL(document.referrer);
      var eigene = tag.dataset.domain;
      if (von.hostname === eigene || von.hostname.endsWith('.' + eigene)) return null;
      if (KEINE_QUELLE.test(von.hostname)) return null;
      return von.protocol + '//' + von.hostname + '/';
    } catch (e) {
      return null;
    }
  }

  function melden(name) {
    try {
      fetch('https://plausible.io/api/event', {
        method: 'POST',
        headers: { 'Content-Type': 'text/plain' },
        credentials: 'omit',
        keepalive: true,
        referrerPolicy: 'no-referrer',
        body: JSON.stringify({ n: name, u: adresse(), d: tag.dataset.domain, r: quelle() }),
      }).catch(function () {});
    } catch (e) { /* Statistik darf nie stoeren. */ }
  }

  // Kaeufe meldet seit 18.12.2026 der Server (kaufmeldung.py), auch wenn
  // niemand nach dem Bezahlen zurueckkommt. Hier nur der Seitenaufruf.
  melden('pageview');
})();
