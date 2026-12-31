// Carica la musica (pagina «Musica» e foglio di «Scrivi»): un file per volta, con la barra vera; poi l'elenco, o la tendina, si aggiorna da solo finche' i brani non sono pronti.
const carica = document.querySelector(".carica");
if (carica) {
  const campo = carica.querySelector("input"), bottone = carica.querySelector("button"), barra = carica.querySelector("progress"), detto = carica.querySelector("[role=status]");
  let sveglia, occupato = false, saputo = false;            // saputo: elenco fermo sotto le dita, ma sul PC non c'e' piu' niente in fila
  // il brano dei prossimi video: quale e' adesso, e la tendina, vanno dietro all'elenco. Quello che si sta scegliendo resta
  const prossimi = nuova => {
    const qui = document.querySelector("#predefinito"), sua = nuova.querySelector("#predefinito");
    if (!qui || !sua) return;
    const ora = qui.querySelector(".ora"), s = qui.querySelector("select"), n = sua.querySelector("select"), era = s.value, elenca = x => JSON.stringify([...x.options].map(o => [o.value, o.text]));
    if (!ora.isEqualNode(sua.querySelector(".ora"))) ora.replaceWith(sua.querySelector(".ora"));
    qui.querySelector("[data-scegli]").hidden = sua.querySelector("[data-scegli]").hidden;
    if (elenca(s) === elenca(n)) return;
    s.replaceChildren(...n.options);
    s.value = [...s.options].some(o => o.value === era) ? era : "";
    if (s.value !== era) s.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const elenco = async () => {
    clearTimeout(sveglia);
    const qui = document.querySelector("#brani");
    if (!qui) return tendina();
    const usato = [...qui.querySelectorAll("audio")].some(a => !a.paused) || qui.querySelector("details[open]");      // non si toglie da sotto le dita
    if (!usato) saputo = false;
    if (!saputo && !document.hidden) try {
      const r = await fetch("/musica", { cache: "no-store", signal: AbortSignal.timeout(8000) });
      const pagina = new DOMParser().parseFromString(await r.text(), "text/html"), nuovo = pagina.querySelector("#brani");
      if (r.ok && !nuovo && !usato) return location.reload();
      if (r.ok && nuovo) { if (usato) saputo = !nuovo.hasAttribute("data-attesa"); else qui.replaceWith(nuovo); prossimi(pagina); }
    } catch { /* rete ferma: al prossimo giro */ }
    if (document.querySelector("#brani[data-attesa]")) sveglia = setTimeout(elenco, 2000);
  };
  // nel foglio non c'e' l'elenco: si legge la pagina Musica e si aggiungono alla tendina i brani nuovi, scegliendoli
  const scegli = document.querySelector("#foglio select[name=musica]"), parti = () => document.querySelectorAll("button[name=cosa][value=salva]");
  let aspetto = false;
  const aspetta = si => { aspetto = si; parti().forEach(b => { b.disabled = si; }); };
  // gli avvisi di prima restano nella pagina Musica per un quarto d'ora: qui contano solo quelli nuovi
  const avvisi = d => [...d.querySelectorAll("#brani .allarme")].map(p => p.textContent);
  let gia = null;
  const tendina = async () => {
    let ancora = aspetto;
    try {
      const r = await fetch("/musica", { cache: "no-store", signal: AbortSignal.timeout(8000) });
      const d = new DOMParser().parseFromString(await r.text(), "text/html"), el = d.querySelector("#brani");
      if (r.ok && el) {
        for (const li of el.querySelectorAll("li")) {
          const valore = "libreria:" + li.querySelector("input[name=brano]").value;
          if ([...scegli.options].some(o => o.value === valore)) continue;
          const nome = li.querySelector("h3").textContent;
          scegli.add(new Option(`${nome} (${li.querySelector(".chi_e").textContent})`, valore));
          scegli.value = valore;
          scegli.dispatchEvent(new Event("input", { bubbles: true }));
          detto.textContent = `Pronto: «${nome}» è scelto.`;
        }
        ancora = el.hasAttribute("data-attesa");
        const nuovo = avvisi(d).find(x => gia && !gia.includes(x));
        if (nuovo) detto.textContent = nuovo;
      }
    } catch { /* rete ferma: al prossimo giro */ }
    aspetta(ancora);
    if (ancora) { detto.textContent = "Sto preparando il brano: aspetta prima di partire."; sveglia = setTimeout(elenco, 2000); }
  };
  const manda = f => new Promise(fine => {
    const x = new XMLHttpRequest();
    x.open("POST", "/musica/carica");
    x.setRequestHeader("content-type", "application/octet-stream");
    x.setRequestHeader("x-gettone", carica.dataset.gettone);
    x.setRequestHeader("x-titolo", encodeURIComponent([...f.name.replace(/\.[^.]{1,5}$/, "").replace(/_+/g, " ")].slice(0, 80).join("")));
    x.upload.onprogress = e => { if (e.lengthComputable) barra.value = Math.floor(100 * e.loaded / e.total); };
    x.onload = () => { try { fine(JSON.parse(x.responseText)); } catch { fine({ ok: false, testo: "Non è arrivato: ricarica la pagina e riprova." }); } };
    x.onerror = () => fine({ ok: false, testo: "La rete si è interrotta: riprova." });
    x.send(f);
  });
  const pronto = () => { bottone.disabled = occupato || !campo.files.length; };
  campo.addEventListener("change", pronto);
  addEventListener("pageshow", () => setTimeout(pronto));      // app.js riaccende tutti i bottoni
  addEventListener("beforeunload", e => { if (occupato) e.preventDefault(); });
  bottone.addEventListener("click", async () => {
    const tutti = [...campo.files], guai = [];
    occupato = campo.disabled = true; pronto();
    if (scegli) try { gia = avvisi(new DOMParser().parseFromString(await (await fetch("/musica", { cache: "no-store", signal: AbortSignal.timeout(8000) })).text(), "text/html")); } catch { gia = []; }
    barra.parentElement.hidden = false;
    for (const [i, f] of tutti.entries()) {
      barra.value = 0;
      detto.textContent = `Carico «${f.name}»${tutti.length > 1 ? `, ${i + 1} di ${tutti.length}` : ""}`;
      const r = !f.size || f.size > +carica.dataset.peso ? { ok: false, testo: `vuoto, o più grande di ${carica.dataset.peso / 1048576} MB.` } : await manda(f);
      if (!r.ok) guai.push(`«${f.name}»: ${r.testo}`);
      else if (scegli) aspetta(true);
      saputo = false;
      await elenco();
    }
    occupato = campo.disabled = false; campo.value = ""; pronto();
    barra.parentElement.hidden = true;
    if (guai.length || !scegli) detto.textContent = guai.join(" ");
    detto.classList.toggle("allarme", guai.length > 0);
  });
  pronto();
  document.addEventListener("visibilitychange", () => { if (!document.hidden && document.querySelector("#brani[data-attesa]")) elenco(); });
  if (document.querySelector("#brani[data-attesa]")) sveglia = setTimeout(elenco, 1500);
}

// «Ascolta voce e musica», nel foglio di «Scrivi»: una voce gia' fatta e il brano scelto insieme, con lo stesso abbassamento del montaggio. Niente AI, e niente parte senza un tocco.
const HZ_VOCE = 24000, PAUSA = 3, PEZZO = 7;                // campioni al secondo di app/voce.py; secondi di sola musica fra una frase e l'altra; secondi al massimo per frase
let ascolto = null;                                         // {ctx, livello, acceso, uscita} mentre suona

// quanto si abbassa la musica, un valore per campione: il sidechaincompress di ffmpeg con i numeri di app/studio.py (soglia 0.02, rapporto 4, 60 e 600 ms, ginocchio 2.82843)
const discesa = voce => {
  const L = Math.log, soglia = L(.02), k0 = soglia - L(2.82843) / 2, k1 = soglia + L(2.82843) / 2, y1 = (k1 - soglia) / 4 + soglia, largo = k1 - k0, parte = Math.exp(2 * k0);
  const su = 4000 / (60 * HZ_VOCE), giu = 4000 / (600 * HZ_VOCE), g = new Float32Array(voce.length);
  let p = 0;
  for (let giro = 0; giro < 2; giro++)                      // due volte: cosi' la fine si attacca all'inizio
    for (let i = 0; i < g.length; i++) {
      const a = voce[i] * voce[i];
      p += (a - p) * (a > p ? su : giu);
      if (p <= parte) { g[i] = 1; continue; }
      const x = L(p) / 2;
      let y = (x - soglia) / 4 + soglia;
      if (x < k1) {
        const t = (x - k0) / largo, a2 = -3 * k0 - 2 * largo + 3 * y1 - largo / 4, a3 = 2 * k0 + largo - 2 * y1 + largo / 4;
        y = ((a3 * t + a2) * t + largo) * t + k0;
      }
      g[i] = Math.exp(y - x);
    }
  return g;
};

// nelle pause il pareggio finale del montaggio (loudnorm) rialza la musica: dB misurati sul video finito, con pause di 3 secondi
const RIALZO = [[.05, 4.2], [.12, 3.9], [.25, 3.3], [.4, 1.8], [.6, 1.6], [.8, .9]];
const rialzo = x => {
  const v = Math.min(Math.max(x, .05), .8);                 // fuori da qui non e' misurato: vale l'estremo
  const i = Math.max(1, RIALZO.findIndex(([x]) => v <= x)), [a, da] = RIALZO[i - 1], [b, db] = RIALZO[i];
  return 10 ** ((da + (db - da) * (v - a) / (b - a)) / 20) - 1;
};

// frase, pausa, frase, pausa; e accanto dove sono le pause
const inFila = frasi => {
  const vuoto = PAUSA * HZ_VOCE, voce = new Float32Array(frasi.reduce((n, f) => n + f.length + vuoto, 0)), pause = new Float32Array(voce.length), piano = HZ_VOCE;
  let qui = 0;
  for (const f of frasi) {
    voce.set(f, qui); qui += f.length;
    for (let i = 0; i < vuoto; i++) pause[qui + i] = Math.min(1, i / piano, (vuoto - i) / (piano / 10));
    qui += vuoto;
  }
  return { voce, pause };
};

// i nodi: la musica passa da «quanto si abbassa», volume e interruttore; la voce va dritta, 3 dB sotto come fa ffmpeg quando da un canale ne fa due. `fila` manca se la voce non e' nostra
const mescola = (ctx, musica, volume, fila) => {
  const nodo = (v, dove) => { const n = ctx.createGain(); n.gain.value = v; n.connect(dove); return n; };
  const uscita = nodo(1, ctx.destination), acceso = nodo(1, uscita), livello = nodo(volume, acceso), giu = nodo(fila ? 0 : 1, livello), sorgenti = [];
  musica.connect(giu);
  const pause = fila && nodo(rialzo(volume), giu.gain);
  if (fila) for (const [dati, dove] of [[fila.voce, nodo(Math.SQRT1_2, uscita)], [discesa(fila.voce), giu.gain], [fila.pause, pause]]) {
    const b = ctx.createBuffer(1, dati.length, HZ_VOCE), s = ctx.createBufferSource();
    b.copyToChannel(dati, 0); s.buffer = b; s.loop = true; s.connect(dove); sorgenti.push(s);
  }
  const quando = ctx.currentTime + .05;
  sorgenti.forEach(s => s.start(quando));
  const verso = (p, v) => p.setTargetAtTime(v, ctx.currentTime, .03);
  return { ctx, uscita, livello, acceso, giu, volume: v => { verso(livello.gain, v); if (pause) verso(pause.gain, rialzo(v)); }, musica: si => verso(acceso.gain, si ? 1 : 0),
    stacca: () => { sorgenti.forEach(s => s.stop()); musica.disconnect(giu); uscita.disconnect(); } };
};

// un wav di app/voce.py, anche tagliato a meta': i campioni, finiti dove la voce tace. null se non e' quello
const frase = b => {
  const d = new DataView(b), massimo = PEZZO * HZ_VOCE;
  if (b.byteLength < 44 || d.getUint32(0) !== 0x52494646) return null;
  for (let p = 12, buono = false; p + 8 <= b.byteLength;) {
    const nome = d.getUint32(p), n = d.getUint32(p + 4, true); p += 8;
    if (nome === 0x666d7420 && p + 16 <= b.byteLength) buono = d.getUint16(p, true) === 1 && d.getUint16(p + 2, true) === 1 && d.getUint32(p + 4, true) === HZ_VOCE && d.getUint16(p + 14, true) === 16;
    if (nome === 0x64617461) {
      const quanti = Math.min(n, b.byteLength - p) >> 1;
      if (!buono || quanti < HZ_VOCE / 2) return null;
      const f = Float32Array.from({ length: Math.min(quanti, massimo) }, (_, i) => d.getInt16(p + 2 * i, true) / 32768);
      const tagliata = n > b.byteLength - p && quanti < massimo;      // la rete si e' fermata a meta'
      if (tagliata && quanti < 2 * HZ_VOCE) return null;
      if (quanti < massimo && !tagliata) return f;
      const passo = HZ_VOCE / 10;
      let fine = f.length, meno = Infinity;
      for (let i = 4 * HZ_VOCE; i + passo <= f.length; i += passo / 2) {
        let e = 0;
        for (let j = i; j < i + passo; j++) e += f[j] * f[j];
        if (e < meno) { meno = e; fine = i + passo / 2; }
      }
      for (let i = 0; i < 480; i++) f[fine - 1 - i] *= i / 480;
      return f.slice(0, fine);
    }
    p += n + (n & 1);
  }
  return null;
};

const sotto = document.querySelector(".sottofondo");
if (sotto) {
  const cursore = sotto.querySelector("input[type=range]"), scritto = sotto.querySelector("output"), brano = sotto.querySelector("audio"), prova = sotto.querySelector("[data-ascolto]");
  const tieni = sotto.querySelector("[name=volume_tieni]"), tasto = prova.querySelector("button"), conMusica = prova.querySelector("input"), detto = prova.querySelector("[role=status]"), scelta = document.querySelector("select[name=musica]");
  const parole = sotto.dataset.parole.split("|").map(x => [parseFloat(x), x.slice(x.indexOf(" ") + 1)]), DA_FERMO = tasto.textContent;
  const DETTI = {
    sua: "Senti la voce di questo video.", vecchia: "Senti la voce di questo video, letta prima delle ultime correzioni al testo.",
    altra: "Questo video non ha ancora la voce: senti, come esempio, quella di un altro video fatto su questo PC.",
    esempio: "Senti, come esempio, la voce di un video fatto su questo PC.",
    browser: "Non c'è ancora nessuna voce: senti, come esempio, quella del tuo telefono o computer. Qui l'equilibrio è solo indicativo.",
    niente: "Non ho nessuna voce da farti sentire: senti solo la musica, senza parole sopra.",
    persa: "Non riesco a caricare la voce: senti solo la musica. Tocca Ferma e riprova.",
    persa_browser: "Non riesco a caricare la voce: senti, come esempio, quella del tuo telefono o computer. Tocca Ferma e riprova.",
  };
  const senzaVoce = chi => DETTI[!sotto.dataset.voci ? chi : chi === "browser" ? "persa_browser" : "persa"];
  let giro = 0, bassa = 1, ctx, sorgente, frasi = [], sveglia, suona = "";      // bassa: quanto sta giu' la musica con la voce dell'apparecchio; suona: il brano in ascolto
  const volume = () => tieni?.checked ? +tieni.dataset.volume : +cursore.value;      // la casella c'e' solo se il volume del progetto sta fuori dal cursore
  const mostra = () => {
    const v = volume(), testo = `${v ? (parole.findLast(([da]) => v >= da) ?? parole[0])[1] : "Muta"}, ${Math.round(v * 100)}`;
    scritto.textContent = testo; scritto.hidden = false;
    cursore.setAttribute("aria-valuetext", testo);
    ascolto?.volume(v);
  };
  const ferma = (testo = "") => {
    giro++; clearTimeout(sveglia); suona = "";
    brano.pause(); window.speechSynthesis?.cancel();
    ascolto?.stacca(); ascolto = null; ctx?.suspend();
    tasto.textContent = DA_FERMO; detto.textContent = testo;
  };
  const scarica = async () => {
    const r = [], basta = AbortSignal.timeout(8000);        // otto secondi per tutte: con la rete lenta si usa il pezzo gia' arrivato
    for (const via of sotto.dataset.voci.split(" ").filter(Boolean)) {
      const pezzi = [];
      try {
        const x = await fetch(`/voce/${via}`, { headers: { range: `bytes=0-${2 * PEZZO * HZ_VOCE + 200}` }, signal: basta });
        if (!x.ok) continue;
        for (let l = x.body.getReader(), p; !(p = await l.read()).done;) pezzi.push(p.value);
      } catch { /* quello che c'e' */ }
      const f = frase(await new Blob(pezzi).arrayBuffer());
      if (f && r.push(f) === 2 || basta.aborted) break;
    }
    return r;
  };
  // solo voci che stanno nell'apparecchio: le altre manderebbero il testo a un servizio
  const vociQui = () => window.speechSynthesis ? speechSynthesis.getVoices().filter(v => v.localService) : [];
  const voceQui = () => vociQui().find(v => /^it/i.test(v.lang));
  const parla = io => {
    const u = new SpeechSynthesisUtterance("Questa è una voce di prova. Mentre parlo la musica si abbassa, e quando mi fermo torna su."), v = voceQui();
    const giu = x => { if (io !== giro) return; bassa = x; ascolto?.giu.gain.setTargetAtTime(x, ctx.currentTime, x < 1 ? .06 : .3); };
    u.voice = v; u.lang = v.lang;
    u.onstart = () => giu(.26);                             // 11,6 dB: quanto scende in media nel montaggio
    u.onend = () => { giu(1); if (io === giro) sveglia = setTimeout(() => parla(io), PAUSA * 1000); };
    u.onerror = () => { giu(1); if (io === giro) detto.textContent = senzaVoce("niente"); };
    speechSynthesis.speak(u);
  };
  const avvia = async () => {
    ferma();
    const io = giro;
    bassa = 1;
    suona = scelta.value;
    tasto.textContent = "Ferma"; detto.textContent = "Preparo l'ascolto.";
    try {
      // tutto quello che vuole il tocco sta prima del primo await: iPhone e Safari dopo non lo riconoscono piu'
      if (navigator.audioSession) navigator.audioSession.type = "playback";
      ctx ??= new AudioContext(); sorgente ??= ctx.createMediaElementSource(brano);
      const sveglio = ctx.resume();
      brano.src = `/m/${scelta.value.slice(9)}`;
      const parte = brano.play(), subito = !sotto.dataset.voci && voceQui();
      if (subito) parla(io);
      const [arrivate] = await Promise.all([frasi.length ? frasi : scarica(), parte, sveglio]);
      if (arrivate.length) frasi = arrivate;                // se non e' arrivato niente, la prossima volta si riprova
      if (io !== giro) return;
      const fila = frasi.length ? inFila(frasi) : null;
      ascolto = mescola(ctx, sorgente, volume(), fila);
      if (!conMusica.checked) ascolto.acceso.gain.value = 0;
      if (!fila) ascolto.giu.gain.value = bassa;            // la voce puo' aver cominciato prima del brano
      if (!fila && !subito && voceQui()) parla(io);
      detto.textContent = fila ? DETTI[sotto.dataset.voce] : senzaVoce(voceQui() ? "browser" : "niente");
    } catch {
      if (io === giro) ferma("Non riesco a far partire il brano: riprova, o ascoltalo nella pagina Musica.");
    }
  };
  tasto.addEventListener("click", () => tasto.textContent === DA_FERMO ? avvia() : ferma());
  conMusica.addEventListener("input", e => { e.stopPropagation(); ascolto?.musica(conMusica.checked); });      // non e' una correzione al foglio
  const segui = () => { if (suona && scelta.value !== suona) scelta.value ? avvia() : ferma(); };
  cursore.addEventListener("input", () => { if (tieni) tieni.checked = false; mostra(); });
  cursore.addEventListener("pointerup", () => { if (tieni?.checked) cursore.dispatchEvent(new Event("input", { bubbles: true })); });      // toccato dov'era gia', all'estremo: vale come scelto. Non «click»: col dito, sul cursore, Chrome non lo manda
  tieni?.addEventListener("input", () => { if (tieni.checked) cursore.value = cursore.defaultValue; mostra(); });
  cursore.form.addEventListener("change", () => { mostra(); segui(); });      // anche quando canale.js rimette o butta la bozza
  scelta.addEventListener("input", segui);
  brano.addEventListener("pause", () => { if (ascolto && brano.paused) ferma(); });      // fermato da fuori: cuffie staccate, tasti della tastiera
  cursore.form.addEventListener("submit", () => ferma());
  addEventListener("pagehide", () => ferma());
  document.addEventListener("visibilitychange", () => { if (document.hidden) ferma(); });
  vociQui();                                                // Chrome riempie l'elenco solo dopo averlo chiesto una volta
  prova.hidden = !window.AudioContext;
  mostra();
}
