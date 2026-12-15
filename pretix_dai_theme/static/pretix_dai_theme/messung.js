/* ============================================================
   D.AI Ticketshop: Seitenaufrufe und Kaeufe an Plausible melden.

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

  melden('pageview');
  if (tag.dataset.kauf === '1') melden('Ticket gekauft');

  // Die Zahlung ist durch, PAYONE hat sie dem Shop aber noch nicht
  // bestaetigt: dieselbe Seite ein paar Mal leise nachfragen.
  var pausen = tag.dataset.warten === '1' ? [3, 5, 10, 20, 30, 60] : [];
  function nachfragen() {
    if (!pausen.length) return;
    window.setTimeout(function () {
      fetch(window.location.href, { credentials: 'same-origin' })
        .then(function (antwort) { return antwort.text(); })
        .then(function (html) {
          var neu = new DOMParser().parseFromString(html, 'text/html').getElementById('dai-messung');
          if (neu && neu.dataset.kauf === '1') melden('Ticket gekauft');
          else if (neu && neu.dataset.warten === '1') nachfragen();
        })
        .catch(function () {});
    }, pausen.shift() * 1000);
  }
  nachfragen();
})();
