/* ============================================================
   D.AI Ticketshop — der geteilte Pass-Titel.

   pretix liefert den Produktnamen als EINEN Text ("D.AI & Night —
   Pass"). Im Widget auf daifestival.dance bekommt "D.AI" einen
   Neon-Marker und "NIGHT" einen schwarzen; CSS kann keine Wortteile
   greifen, also zerlegt dort widgetVerhalten.ts den Namen. Damit die
   Produktliste im Shop genauso aussieht, tut dieses Skript dasselbe —
   nur fuer pretix' eigene Klassen.

   MEHR MACHT ES NICHT. Zeilensummen und der Summen-Block sind
   Widget-Sache: Im Shop rechnet pretix selbst, und der Warenkorb steht
   auf der naechsten Seite.

   Laeuft das Skript nicht, bleibt eine schlichte Zeile mit einem
   Marker stehen — das CSS ist darauf eingerichtet.
   ============================================================ */
(function () {
  'use strict';

  var ZIEL =
    '.item-category[aria-labelledby="category-1"] .product-description > h4,' +
    '.item-category[aria-labelledby="category-1"] .product-description > .h4';

  function teile() {
    var titel = document.querySelectorAll(ZIEL);

    for (var i = 0; i < titel.length; i++) {
      var t = titel[i];
      if (t.getAttribute('data-geteilt')) continue;

      var text = (t.textContent || '').trim();
      if (text.indexOf('D.AI') !== 0) continue;
      // „D.AI & Night — Pass" → D.AI | Night | Pass
      var drei = text.match(/^(.*?)\s*&\s*(.*?)\s+[—–-]\s+(.*)$/);
      var zwei = drei ? null : text.match(/^(.*?)\s*&\s*(.*)$/);
      var teile = drei || zwei;
      // Passt der Name nicht aufs Muster, bleibt die Zeile wie sie ist.
      if (!teile) continue;

      t.setAttribute('data-geteilt', '1');
      t.textContent = '';

      span(t, 't-dai', teile[1]);
      // Das „&" bleibt im Text, nur optisch versteckt (CSS) — damit
      // Screenreader und Warenkorb den echten Produktnamen behalten.
      span(t, 't-amp', ' & ');
      span(t, 't-night', teile[2]);
      // MIT DEM TRENNER, nicht nur dem Wort: sonst stuende im
      // Textinhalt „D.AI & NightPass", zusammengeklebt.
      if (drei) span(t, 't-pass', ' — ' + drei[3]);
    }
  }

  function span(eltern, klasse, inhalt) {
    var s = document.createElement('span');
    s.className = klasse;
    s.textContent = inhalt;
    eltern.appendChild(s);
  }

  /* ============================================================
     DER PREISHINWEIS AN DEN WARENKORB

     Der Hinweis haengt ueber `html_footer` am Seitenende — dort steht
     er im Checkout bei Pixel 1345 von 1383 und wird nie gelesen
     (gemessen am 25.09.). Er gehoert dorthin, wo die Betraege stehen.

     IN DEN KORB, NICHT DARUNTER: Zuerst stand die Kopie hinter dem
     `<details>`-Block. Auch dort wurde sie uebersehen — weil daneben
     „inkl. 7% MwSt." steht und die Zeile wie eine Fussnote zum
     Seitenende aussah, nicht wie Teil der Rechnung. Jetzt sitzt sie
     unmittelbar unter der Gesamtsumme, im selben Zeilenrhythmus.
     Faellt die Gesamtzeile weg (leerer Korb), landet sie wie vorher
     hinter dem Block — der Hinweis verschwindet nie.

     KOPIERT, NICHT GERECHNET: Der Text kommt fertig uebersetzt aus
     signals.py; hier wird er nur ein zweites Mal platziert. Das Theme
     bleibt frei von Preislogik — es nennt keine Zahl, die es sich
     selbst ausgedacht hat.
     ============================================================ */
  function hinweisAnDenWarenkorb() {
    var quelle = document.querySelector('.dai-preishinweis');
    var korb = document.querySelector('.cart');
    if (!quelle || !korb) return;
    if (document.querySelector('.dai-preishinweis-korb')) return;

    var kopie = document.createElement('p');
    kopie.className = 'dai-preishinweis dai-preishinweis-korb';
    kopie.textContent = quelle.textContent.trim();

    var summe = korb.querySelector('.cart-row.total');
    if (summe) {
      summe.parentNode.insertBefore(kopie, summe.nextSibling);
    } else {
      korb.parentNode.insertBefore(kopie, korb.nextSibling);
    }

    // DAS ORIGINAL TRITT AB, sobald die Kopie steht: Sonst stuende
    // derselbe Satz zweimal auf der Seite — einmal in der Rechnung,
    // einmal als Fussnote darunter. Es bleibt im DOM (nur verborgen),
    // damit die Kopie ihren Text weiter daraus zieht. Auf Seiten ohne
    // Warenkorb greift dieser Zweig nie, dort bleibt es sichtbar.
    quelle.classList.add('dai-preishinweis-verborgen');
  }

  /* ============================================================
     DIE ZUSTIMMUNG UEBER DEN BESTELL-KNOPF

     pretix kennt fuer AGB nur Pflicht-Checkboxen. Gewuenscht ist der
     Hinweis-Weg: Wer auf „Zahlungspflichtig bestellen" drueckt, stimmt
     damit zu. Der Satz kommt fertig uebersetzt und verlinkt aus
     signals.py; hier wird er nur an die richtige Stelle gesetzt —
     unmittelbar ueber den Knopf, denn nur dort erfuellt er seinen
     Zweck.

     NUR AUF DER PRUEFEN-SEITE: Dort steht der Knopf, der den Vertrag
     schliesst. Auf den Schritten davor waere der Satz falsch — da
     schliesst „Fortfahren" nichts ab.
     ============================================================ */
  function zustimmungUeberDenKnopf() {
    if (!/\/checkout\/confirm\/?$/.test(window.location.pathname)) return;
    if (document.querySelector('.dai-zustimmung')) return;

    var quelle = document.querySelector('.dai-zustimmung-quelle');
    var reihe = document.querySelector('.checkout-button-row');
    if (!quelle || !reihe) return;

    var satz = document.createElement('p');
    satz.className = 'dai-zustimmung';
    satz.innerHTML = quelle.innerHTML;
    reihe.parentNode.insertBefore(satz, reihe);
  }

  function los() {
    teile();
    hinweisAnDenWarenkorb();
    zustimmungUeberDenKnopf();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', los);
  } else {
    los();
  }
})();
