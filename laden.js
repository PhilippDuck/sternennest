// Setzt die neueste Fassung im Browser zusammen. Das Repository enthält das Programm in Stücken von 1 MB,
// genau wie der Updater im Spiel sie lädt (fassung.json, teile/<sha256>.gz im Standard-Branch).
// So ist der Download nach jeder Veröffentlichung von allein aktuell, ohne dass sich hier etwas ändert.
{
  const QUELLE = 'https://raw.githubusercontent.com/PhilippDuck/sternennest/HEAD/';
  const GLEICHZEITIG = 6, VERSUCHE = 4;
  const SYSTEME = {
    windows: {name: 'Windows', programm: 'Sternennest.exe', angaben: d => d.windows},
    linux: {name: 'Linux', programm: 'Sternennest.x86_64', angaben: d => d},
  };
  const knoepfe = [...document.querySelectorAll('[data-laden]')];
  const meldung = document.getElementById('laden-meldung');
  const balken = document.getElementById('laden-balken');
  const nummer = document.getElementById('laden-fassung');
  const handy = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);

  const holen = async pfad => {
    for (let i = 1; ; i++) {
      try {
        const r = await fetch(QUELLE + pfad);
        if (!r.ok) throw new Error(pfad + ': ' + r.status);
        return new Uint8Array(await r.arrayBuffer());
      } catch (e) {
        if (i === VERSUCHE) throw e;
        await new Promise(ok => setTimeout(ok, 1000 * i));
      }
    }
  };
  const fassung = async () => JSON.parse(new TextDecoder().decode(await holen('fassung.json')));

  const stueck = async sha => {
    const gepackt = await holen('teile/' + sha + '.gz');
    const strom = new Blob([gepackt]).stream().pipeThrough(new DecompressionStream('gzip'));
    const daten = new Uint8Array(await new Response(strom).arrayBuffer());
    const summe = [...new Uint8Array(await crypto.subtle.digest('SHA-256', daten))].map(b => b.toString(16).padStart(2, '0')).join('');
    if (summe !== sha) throw new Error('Prüfsumme falsch: ' + sha);
    return daten;
  };

  const tabelle = new Uint32Array(256).map((_, n) => {
    for (let k = 0; k < 8; k++) n = n & 1 ? 0xEDB88320 ^ (n >>> 1) : n >>> 1;
    return n;
  });
  const crc32 = teile => {
    let c = ~0;
    for (const t of teile) for (let i = 0; i < t.length; i++) c = tabelle[(c ^ t[i]) & 255] ^ (c >>> 8);
    return ~c >>> 0;
  };

  // Ein schlichtes ZIP ohne Verdichtung. Es merkt sich, dass das Programm unter Linux starten darf.
  const zip = dateien => {
    const jetzt = new Date();
    const zeit = jetzt.getHours() << 11 | jetzt.getMinutes() << 5 | jetzt.getSeconds() >> 1;
    const tag = (jetzt.getFullYear() - 1980) << 9 | (jetzt.getMonth() + 1) << 5 | jetzt.getDate();
    const inhalt = [], verzeichnis = [];
    let ort = 0;
    for (const {name, teile, rechte} of dateien) {
      const n = new TextEncoder().encode(name);
      const groesse = teile.reduce((s, t) => s + t.length, 0);
      const gemeinsam = v => { // ab "benötigte Version" in beiden Köpfen gleich
        const b = new DataView(new ArrayBuffer(26));
        b.setUint16(0, 10, true);
        b.setUint16(6, zeit, true); b.setUint16(8, tag, true);
        b.setUint32(10, v, true); b.setUint32(14, groesse, true); b.setUint32(18, groesse, true);
        b.setUint16(22, n.length, true);
        return b.buffer;
      };
      const summe = crc32(teile);
      const kopf = gemeinsam(summe);
      inhalt.push(new Uint8Array([0x50, 0x4b, 3, 4]), kopf, n, ...teile);
      const ende = new DataView(new ArrayBuffer(14));
      ende.setUint32(6, (0o100000 | rechte) * 65536, true);
      ende.setUint32(10, ort, true);
      verzeichnis.push(new Uint8Array([0x50, 0x4b, 1, 2, 20, 3]), kopf, ende.buffer, n);
      ort += 30 + n.length + groesse;
    }
    const laenge = verzeichnis.reduce((s, t) => s + t.byteLength, 0);
    const schluss = new DataView(new ArrayBuffer(22));
    schluss.setUint32(0, 0x06054b50, true);
    schluss.setUint16(8, dateien.length, true); schluss.setUint16(10, dateien.length, true);
    schluss.setUint32(12, laenge, true); schluss.setUint32(16, ort, true);
    return new Blob([...inhalt, ...verzeichnis, schluss.buffer], {type: 'application/zip'});
  };

  const laden = async system => {
    if (handy) {
      meldung.textContent = 'Sternennest läuft nur am PC. Öffnet diese Seite dort und ladet es da herunter.';
      return;
    }
    if (!('DecompressionStream' in window)) {
      meldung.textContent = 'Dieser Browser ist zu alt dafür. Mit einem aktuellen Firefox, Chrome oder Edge klappt es.';
      return;
    }
    for (const k of knoepfe) k.disabled = true;
    balken.hidden = false;
    balken.value = 0;
    meldung.textContent = 'Wird geladen ...';
    try {
      const d = await fassung();
      const s = SYSTEME[system];
      const {teile} = s.angaben(d);
      const fertig = new Array(teile.length);
      let naechstes = 0, geladen = 0;
      await Promise.all(Array.from({length: GLEICHZEITIG}, async () => {
        while (naechstes < teile.length) {
          const i = naechstes++;
          fertig[i] = await stueck(teile[i]);
          balken.value = ++geladen / teile.length;
          meldung.textContent = `Wird geladen ... ${Math.floor(100 * geladen / teile.length)} %`;
        }
      }));
      const datei = zip([
        {name: 'Sternennest/' + s.programm, teile: fertig, rechte: 0o755},
        {name: 'Sternennest/LIESMICH.txt', teile: [await stueck(d.anleitung)], rechte: 0o644},
      ]);
      const a = document.createElement('a');
      a.href = URL.createObjectURL(datei);
      a.download = `Sternennest-${d.version}-${s.name}.zip`;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 120000);
      meldung.textContent = `Fertig! ${a.download} liegt in euren Downloads.`;
    } catch (e) {
      console.error(e);
      meldung.textContent = 'Das hat nicht geklappt. Prüft bitte das Internet und versucht es noch einmal.';
    }
    balken.hidden = true;
    for (const k of knoepfe) k.disabled = false;
  };

  for (const k of knoepfe) k.addEventListener('click', () => laden(k.dataset.laden));
  fassung().then(d => { nummer.textContent = `Neueste Fassung: ${d.version}`; }).catch(() => {});
}
