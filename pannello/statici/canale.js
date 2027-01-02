// Canale: conteggi mentre si scrive e bozza salvata in questo browser. Senza JavaScript il resto funziona lo stesso.
(() => {
  const CAMPI = ["titolo", "descrizione", "tag", "lingua_audio"], DURA = 30 * 864e5;
  let uscito = false;                                     // dopo «Esci» niente si rimette nel browser
  const pari = t => t.normalize("NFC").replace(/\r\n/g, "\n").trim();
  const tag = t => pari(t).split(/[,\n]/).map(x => x.trim()).filter(Boolean);
  const conto = { tag: t => tag(t).reduce((n, x) => n + [...x].length + (x.includes(" ") ? 2 : 0) + 1, 0) - (tag(t).length ? 1 : 0) };
  const leggi = k => { try { const b = JSON.parse(localStorage.getItem(k)); return b && b.testi && Date.now() - b.ora < DURA ? b : null; } catch { return null; } };
  const togli = k => { try { localStorage.removeItem(k); } catch { } };
  const bozze = () => { try { return Object.keys(localStorage).filter(k => /^bozza:[\w-]{11}$/.test(k)); } catch { return []; } };
  const el = (nome, testo, altro = {}) => Object.assign(document.createElement(nome), { textContent: testo }, altro);
  const quando = ora => new Date(ora).toLocaleString("it-IT", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

  const pezzo = (x, k, vuoto) => { try { return JSON.parse(x.dataset[k]); } catch { return vuoto; } };
  const uguale = (c, a, b) => c === "tag" ? tag(a).sort().join("\n") === tag(b).sort().join("\n") : pari(a) === pari(b);

  // la bozza e un'anteprima: solo se i testi sono gli stessi si segna «confermata», o si toglie a cose fatte
  const conf = document.querySelector("[data-op]");
  if (conf) {
    const op = pezzo(conf, "op", { testi: {} }), chiave = "bozza:" + op.video;
    const mia = () => { const b = leggi(chiave); return b && CAMPI.every(c => c in b.testi === c in op.testi && (!(c in b.testi) || uguale(c, b.testi[c], op.testi[c]))) ? b : null; };
    const segna = mandata => { const b = mia(); if (b) try { localStorage.setItem(chiave, JSON.stringify({ ...b, mandata })); } catch { } };
    if ("fatto" in conf.dataset) mia() && togli(chiave);
    else if ("ferma" in conf.dataset) segna();
    else conf.addEventListener("submit", () => segna(op.n));
  }
  // una conferma si usa una volta: nella cronologia il suo posto lo prende la pagina dopo, cosi' «Indietro» non ci ricasca. Se qualcosa non va, il modulo parte come sempre
  const una = document.querySelector("form[data-una], form[data-op]");
  una?.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      const r = await fetch(una.action, { method: "POST", body: new URLSearchParams(new FormData(una)) });
      if (r.ok && r.redirected) return location.replace(r.url);
      if (!r.redirected && "una" in una.dataset) {        // un rifiuto, e la conferma e' gia' consumata: si mostra quello
        document.querySelector("main").replaceChildren(...new DOMParser().parseFromString(await r.text(), "text/html").querySelector("main").childNodes);
        return;
      }
    } catch { }
    una.submit();
  });
  const esito = (b, video, dove) => b.mandata ? pezzo(dove, "esiti", {})[`${video}/${b.mandata}`] || "ignoto" : "";
  const passata = s => s === "fatto" || s === "avvisi", gira = s => s === "coda" || s === "in_corso";

  const modulo = document.querySelector("form[data-video]");
  if (modulo) {
    const chiave = "bozza:" + modulo.dataset.video, campo = c => modulo.elements[c];
    const conta = c => {
      const x = modulo.querySelector(`[data-conto="${c}"]`);
      if (!x) return;
      const n = conto[c] ? conto[c](campo(c).value) : [...pari(campo(c).value)].length, m = +x.dataset.massimo;
      x.textContent = `${n.toLocaleString("it-IT", { useGrouping: "always" })} di ${m.toLocaleString("it-IT", { useGrouping: "always" })} caratteri` + (n > m ? `, ${n - m} di troppo` : "");
      x.classList.toggle("troppo", n > m);
    };
    // i testi veri da cui si parte: nel modulo ce ne possono essere altri. `basi`: quelli che c'erano quando si e' cominciato a scrivere
    const partenza = Object.fromEntries(CAMPI.map(c => [c, campo(c).dataset.partenza ?? ""])), basi = { ...partenza };
    const NOMI = { titolo: "il titolo", descrizione: "la descrizione", tag: "i tag" };
    let serve = false, fra;
    const salva = () => {
      if (uscito) return;
      const testi = Object.fromEntries(CAMPI.filter(c => !uguale(c, campo(c).value, partenza[c])).map(c => [c, campo(c).value]));
      if (!Object.keys(testi).length) return togli(chiave);
      try { localStorage.setItem(chiave, JSON.stringify({ testi, base: Object.fromEntries(Object.keys(testi).map(c => [c, basi[c]])), ora: Date.now(), impronta: modulo.dataset.impronta, titolo: document.querySelector("h1").textContent })); } catch { }
    };
    const nota = b => {
      const q = document.querySelector(".bozza"), cambiati = Object.keys(b.testi).filter(c => c in NOMI && !uguale(c, basi[c], partenza[c]));
      const sotto = cambiati.map(c => {
        const d = el("details", "", { className: "adesso_yt", open: true });
        d.append(el("summary", "Adesso su YouTube"), el("div", partenza[c] || "Vuoto.", { className: "foglio" }));
        campo(c).closest(".campo").append(d);
        return d;
      });
      q.replaceChildren(el("p", `Ho rimesso nel modulo il testo che avevi scritto (${quando(b.ora)}). Non è ancora su YouTube.` +
        (cambiati.length ? ` Nel frattempo su YouTube ${cambiati.length > 1 || cambiati[0] === "tag" ? "sono cambiati" : "è cambiato"}: ${cambiati.map(c => NOMI[c]).join(", ")}. Sotto al campo c'è il testo di adesso: scegli tu quale tenere.`
          : b.impronta !== modulo.dataset.impronta ? " Nel frattempo altri testi del video sono cambiati: quelli sono già come adesso." : "")));
      const via = el("button", "Butta e torna ai testi di YouTube", { type: "button", className: "piano" });
      via.addEventListener("click", () => { CAMPI.forEach(c => { campo(c).value = partenza[c]; conta(c); }); clearTimeout(fra); Object.assign(basi, partenza); sotto.forEach(d => d.remove()); togli(chiave); serve = false; q.hidden = true; });
      q.append(via); q.hidden = false;
    };
    const b = leggi(chiave);
    if ("rimesso" in modulo.dataset) salva();
    else if (b && !gira(esito(b, modulo.dataset.video, modulo))) {       // confermata e in corso: si vede in «Adesso», non si rimette
      const diversi = passata(esito(b, modulo.dataset.video, modulo)) ? [] : CAMPI.filter(c => typeof b.testi[c] === "string" && !uguale(c, b.testi[c], partenza[c]));
      if (diversi.length) { diversi.forEach(c => { campo(c).value = b.testi[c]; basi[c] = b.base?.[c] ?? partenza[c]; }); nota({ ...b, testi: Object.fromEntries(diversi.map(c => [c, b.testi[c]])) }); } else togli(chiave);
    }
    modulo.addEventListener("input", e => { serve = true; conta(e.target.name); clearTimeout(fra); fra = setTimeout(salva, 300); });
    modulo.addEventListener("submit", salva);
    addEventListener("pagehide", () => { if (serve) salva(); });
    CAMPI.forEach(conta);
  }

  const posto = document.getElementById("bozze");
  if (posto) for (const k of bozze()) {
    const b = leggi(k);
    const s = b && esito(b, k.slice(6), posto);
    if (!b || passata(s)) { togli(k); continue; }
    if (gira(s)) continue;
    const p = el("p", !s ? "Hai un testo non finito per " : s === "ignoto" ? "Guarda com'è finita la modifica che hai confermato per " : s === "incerto" ? "Non si sa com'è finita la modifica per " : "Modifica non riuscita, il testo è salvato: ", { className: "bozza" });
    p.append(el("a", String(b.titolo || "un video").slice(0, 120), { href: s ? `/canale/${k.slice(6)}/${b.mandata}` : `/canale/${k.slice(6)}#testi` }), ` (${quando(b.ora)}).`);
    posto.append(p);
  }

  // «Scrivi»: quello che si sta scrivendo resta in questo browser, una bozza per indirizzo, finche' non e' arrivato al PC
  const F = "foglio:", fogli = () => { try { return Object.keys(localStorage).filter(k => k.startsWith(F)); } catch { return []; } };
  const testo = b => Object.values(b.testi).filter(x => typeof x === "string" && x.trim()).join("\n\n");
  const leggilo = b => { const d = el("details", ""); d.append(el("summary", "Vedi il testo"), el("div", testo(b), { className: "foglio" })); return d; };
  const strada = b => /^\/(scrivi(\/progetto\/[a-z0-9_-]+)?|ai\/[0-9a-f-]+)$/.test(b.via || "") ? b.via : "/scrivi";
  let arrivo = "";
  try { arrivo = new URL(document.referrer).pathname; } catch { }
  if (location.pathname.startsWith("/ai/")) for (const k of fogli()) if (leggi(k)?.mandata === arrivo) togli(k);      // la richiesta e' sul PC: il testo ora sta li'
  const scritto = document.querySelector("form[data-bozza]");
  if (scritto) {
    const chiave = F + scritto.dataset.bozza;
    const campi = [...scritto.elements].filter(x => x.name && x.name !== "sopra" && x.tagName !== "BUTTON" && !["hidden", "password"].includes(x.type));
    const adesso = () => Object.fromEntries(campi.map(x => [x.name, x.type === "checkbox" ? x.checked : x.value]));
    const metti = t => campi.forEach(x => { if (x.type === "checkbox") x.checked = t[x.name] === true; else x.value = t[x.name]; });
    const serie = JSON.stringify, prima = adesso();
    const salva = mandata => {
      if (uscito) return;
      const testi = adesso();
      if (!mandata && !("rimesso" in scritto.dataset) && serie(testi) === serie(prima)) return togli(chiave);
      const struttura = scritto.dataset.struttura;
      // scene tolte o aggiunte stanno nei campi nascosti: per rimetterle serve il modulo intero
      const tutto = struttura ? [...new FormData(scritto)].filter(([k]) => k !== "gettone" && k !== "sopra") : undefined;
      try { localStorage.setItem(chiave, serie({ struttura, tutto, testi, ora: Date.now(), via: scritto.dataset.bozza, titolo: testi.titolo || (testi.argomento || "").slice(0, 60), ...(mandata ? { mandata } : {}) })); } catch { }
    };
    const b = leggi(chiave);
    const nuovi = b ? ["invito", "tema"].filter(k => k in prima && !(k in b.testi)) : [];      // bozza di prima che ci fossero la casella o il tema: restano come li da' la pagina
    if (nuovi.length) b.testi = Object.assign(Object.fromEntries(Object.keys(prima).filter(k => nuovi.includes(k) || k in b.testi).map(k => [k, prima[k]])), b.testi);
    // una proposta toccata: il suo testo va nel campo, e i dettagli gia' scritti restano sotto
    if (b && "proposta" in scritto.dataset && "argomento" in b.testi && !b.testi.argomento.startsWith(prima.argomento)) b.testi = { ...b.testi, tema: prima.tema, formato: prima.formato, argomento: [prima.argomento, b.testi.argomento].filter(x => x.trim()).join("\n\n") };
    if ("rimesso" in scritto.dataset) salva();
    else if (b && b.struttura && b.struttura !== scritto.dataset.struttura && Array.isArray(b.tutto)) {
      const q = el("div", "", { className: "bozza" }), f = el("form", "", { method: "post", action: "/scrivi/foglio" });
      const metto = (k, v) => f.append(el("input", "", { type: "hidden", name: k, value: v }));
      b.tutto.forEach(([k, v]) => metto(k, v));
      metto("gettone", scritto.elements.gettone.value);
      metto("cosa", "rivedi");
      f.append(el("button", "Rimetti le scene come le avevi", { type: "submit" }));
      const via = el("button", "Butta", { type: "button", className: "piano" });
      via.addEventListener("click", () => { togli(chiave); q.remove(); });
      q.append(el("p", `Avevi tolto o aggiunto delle scene (${quando(b.ora)}) senza salvare.`), leggilo(b), f, via);
      scritto.before(q);
    } else if (b && serie(b.testi) !== serie(prima)) {
      const stessi = serie(Object.keys(b.testi)) === serie(Object.keys(prima)), q = el("div", "", { className: "bozza" });
      if (stessi) {
        metti(b.testi);
        const sparite = campi.filter(x => x.tagName === "SELECT" && x.selectedIndex < 0);      // una scelta che non c'e' piu'. Il valore vuoto («Nessuna») e' una scelta, e resta
        sparite.forEach(x => { x.value = x.name === "musica" ? "" : prima[x.name]; });          // la musica no: `prima` puo' essere il brano predefinito, che qui nessuno ha scelto
        if (sparite.some(x => x.name === "musica")) q.append(el("p", "Il brano che avevi scelto non c'è più, e ho messo «Nessuna». Se vuoi la musica, scegline un altro.", { className: "allarme" }));
        scritto.dispatchEvent(new Event("input"));
      }
      q.prepend(el("p", stessi ? `Ho rimesso quello che stavi scrivendo (${quando(b.ora)}). Non è ancora salvato sul PC.` : `Stavi scrivendo qui (${quando(b.ora)}), ma nel frattempo il testo è cambiato. Quello che avevi scritto è qui sotto: copia quello che serve.`));
      if (!stessi) q.append(leggilo(b));
      const via = el("button", stessi ? ("idea" in scritto.dataset ? "Butta e usa l'idea" : "Butta e torna al testo di prima") : "Butta", { type: "button", className: "piano" });
      via.addEventListener("click", () => { clearTimeout(fra); fra = 0; if (stessi) { metti(prima); scritto.dispatchEvent(new Event("change")); } togli(chiave); q.remove(); });
      q.append(via);
      scritto.before(q);
    } else if (b) togli(chiave);
    let fra;
    const poi = () => { clearTimeout(fra); fra = setTimeout(() => { fra = 0; salva(); }, 300); };
    scritto.addEventListener("input", poi);
    scritto.addEventListener("submit", e => { clearTimeout(fra); fra = 0; salva(e.submitter?.value === "proponi" ? undefined : location.pathname); });      // chiedendo proposte il testo resta qui
    addEventListener("pagehide", () => { if (fra) { clearTimeout(fra); salva(); } });
  }
  document.querySelectorAll("[data-fogli]").forEach(posto => {
    for (const k of fogli()) {
      const b = leggi(k);
      if (!b || !testo(b)) { togli(k); continue; }
      if (scritto && k === F + scritto.dataset.bozza) continue;
      const p = el("div", "", { className: "bozza" }), riga = el("p", "Hai un testo non finito in Scrivi: "), via = el("button", "Butta", { type: "button", className: "piano" });
      riga.append(el("a", String(b.titolo || "senza titolo").slice(0, 120), { href: strada(b) }), ` (${quando(b.ora)}).`);
      via.addEventListener("click", () => { togli(k); p.remove(); });
      p.append(riga, leggilo(b), via);
      posto.append(p);
    }
  });
  document.querySelector('form[action="/esci"]')?.addEventListener("submit", () => { uscito = true; [...bozze(), ...fogli()].forEach(togli); });

  document.querySelectorAll("[data-copia]").forEach(b => {
    if (!navigator.clipboard) return;
    b.hidden = false;
    b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(document.getElementById(b.dataset.copia).textContent.replace(/\s/g, "")); b.textContent = "Copiata"; } catch { b.textContent = "Non si copia da qui: selezionala a mano"; }
    });
  });

  const attesa = document.querySelector("[data-attesa]:not(#brani)");      // i brani li segue musica.js; lettura del canale in corso: la pagina si rifa' quando finisce, se non si sta scrivendo
  if (attesa) {
    const giro = async () => {
      let fra = 3000;
      if (!document.hidden) try {
        const r = await fetch("/stato.json", { cache: "no-store", signal: AbortSignal.timeout(8000) });
        if (!r.ok) fra = 30000;
        else if (!(r.headers.get("content-type") || "").includes("json") || (await r.json()).firma !== attesa.dataset.attesa && !document.activeElement?.closest(".cerca")) return location.reload();
      } catch { fra = 20000; }
      setTimeout(giro, fra);
    };
    setTimeout(giro, 2000);
  }
})();
