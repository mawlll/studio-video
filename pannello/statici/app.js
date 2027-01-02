// Avanzamento senza ricaricare; il contenuto si rifa' solo quando cambia qualcosa e nessun video sta girando.
let segno = document.querySelector("[data-firma]");
let salvato = true, inviato = false;
document.addEventListener("submit", e => {
  salvato = inviato = true;               // da qui in poi non si ricarica: annullerebbe quello che si e' appena toccato
  setTimeout(() => e.target.querySelectorAll("button").forEach(b => b.disabled = true));
});
addEventListener("pageshow", () => { inviato = false; document.querySelectorAll("button:disabled").forEach(b => b.disabled = false); });
// «Fai a mano»: aperto, resta aperto anche se la pagina si rifa'. In ascolto sul documento: il riquadro puo' essere sostituito
const mano = document.querySelector(".mano");
if (mano) mano.open = sessionStorage.mano === location.pathname;
document.addEventListener("toggle", e => { if (e.target.matches?.(".mano")) sessionStorage.mano = e.target.open ? location.pathname : ""; }, true);
// La barra: numeri veri dall'operaio. Un tratto non torna mai indietro finche' la pagina e' la stessa.
const avanza = (qui, b) => {
  const tratti = qui ? [...qui.querySelectorAll("progress")] : [];
  if (tratti.length !== b.passi.length) return;
  tratti.forEach((p, i) => {
    p.value = Math.max(p.value, b.passi[i]);
    p.classList.toggle("mosso", i === b.ora && b.tutto === null);
  });
  const [testo, quanto] = qui.querySelector(".dice").children, tutto = b.tutto === null ? null : Math.max(b.tutto, qui.ariaValueNow || 0);
  testo.textContent = b.testo;
  quanto.textContent = tutto === null ? "" : `${tutto}% in tutto`;
  if (tutto === null) qui.removeAttribute("aria-valuenow"); else qui.setAttribute("aria-valuenow", tutto);
  qui.setAttribute("aria-valuetext", b.testo + (tutto === null ? "" : `, in tutto ${tutto}%`));
};
// Pagine di un progetto e dell'elenco: quando cambia passo si sostituisce il contenuto, senza ricaricare. Torna false se bisogna ricaricare davvero.
const rifai = async signal => {
  if (!/^\/(progetti$|v\/)/.test(location.pathname)) return false;
  const r = await fetch(location.pathname, { cache: "no-store", signal });
  const nuova = new DOMParser().parseFromString(await r.text(), "text/html").querySelector("main"), vecchia = document.querySelector("main");
  const s = nuova?.querySelector("[data-firma]");
  if (!r.ok || !s) return false;
  if (inviato || [...document.querySelectorAll("video")].some(v => !v.paused)) return true;      // toccato o acceso mentre arrivava: al prossimo giro
  const titolo = d => d.querySelector("summary")?.textContent, aperti = [...vecchia.querySelectorAll("details[open]")].map(titolo), y = scrollY;
  nuova.querySelectorAll("details").forEach(d => { if (aperti.includes(titolo(d))) d.open = true; });
  const guarda = vecchia.querySelector(".guarda"), altra = nuova.querySelector(".guarda");
  if (guarda && altra && "vivo" in s.dataset && guarda.innerHTML === altra.innerHTML) altra.replaceWith(guarda);      // il video non lampeggia
  vecchia.replaceWith(nuova);
  scrollTo({ top: y, behavior: "instant" });
  segno = s;
  return true;
};
if (segno) {
  let sveglia, freno = null, subito = false;
  const giro = async () => {
    clearTimeout(sveglia);
    freno = new AbortController();
    const scade = setTimeout(() => freno?.abort(), 8000);        // rete del telefono cambiata a meta': senza scadenza il giro resterebbe fermo per sempre
    let attesa = "vivo" in segno.dataset ? 3000 : 20000;
    if (!document.hidden) try {
      const signal = freno.signal, r = await fetch("/stato.json", { cache: "no-store", signal });
      if (r.ok && !(r.headers.get("content-type") || "").includes("json")) return location.reload();   // sessione finita
      if (r.ok) {
        const d = await r.json();
        const gira = [...document.querySelectorAll("video")].some(v => !v.paused);
        if (d.firma !== segno.dataset.firma && !gira && !inviato) {
          if (!await rifai(signal)) return location.reload();
          if ("vivo" in segno.dataset) attesa = 3000;
        }
        for (const l of d.lavori) {
          const p = document.querySelector(`progress[data-lavoro="${l.id}"]`);
          if (p && l.avanzamento !== null) p.value = l.avanzamento;
          const f = document.querySelector(`[data-detto="${l.id}"]`);
          if (f && f.textContent !== l.detto) f.textContent = l.detto;
        }
        for (const [k, b] of Object.entries(d.barre || {})) avanza(document.querySelector(`[data-barra="${k}"]`), b);
      } else attesa = 60000;
    } catch { attesa = 3000; }
    clearTimeout(scade);
    freno = null;
    sveglia = setTimeout(giro, subito ? 0 : attesa);
    subito = false;
  };
  const ora = () => {                      // schermo riacceso, rete tornata: numeri nuovi subito
    if (document.hidden) return;
    if (freno) { subito = true; freno.abort(); } else giro();
  };
  document.addEventListener("visibilitychange", ora);
  addEventListener("online", ora);
  addEventListener("pageshow", e => { if (e.persisted) ora(); });
  sveglia = setTimeout(giro, "vivo" in segno.dataset ? 2000 : 20000);
}

// Una richiesta di collegamenti o testi: si ricarica quando cambia stato.
const lavoro = document.querySelector("[data-ai]");
if (lavoro) {
  const giro = async () => {
    let attesa = 2000;
    if (!document.hidden) try {
      const r = await fetch("/stato.json", { cache: "no-store", signal: AbortSignal.timeout(8000) });
      if (r.ok && !(r.headers.get("content-type") || "").includes("json")) return location.reload();
      if (r.ok) {
        const ora = (await r.json()).ai[lavoro.dataset.ai];
        if (ora !== lavoro.dataset.stato) return location.reload();
      } else attesa = 60000;
    } catch { attesa = 10000; }
    setTimeout(giro, attesa);
  };
  setTimeout(giro, 1000);
}

// Chiave incollata: la forma si guarda qui nel browser, prima di mandarla.
const chiave = document.querySelector("[data-chiave]"), forma = document.querySelector("[data-forma]");
if (chiave && forma) {
  const nomi = { gemini: "Gemini, con chiave", openai: "OpenAI", claude: "Claude, a consumo", grok: "Grok", deepseek: "DeepSeek", telegram: "Telegram", pixabay: "Pixabay", coverr: "Coverr", pexels: "Pexels", buffer: "TikTok, con Buffer", cloudflare: "Cloudflare Workers AI" };
  const forme = [[/^sk-ant-/, ["claude"]], [/^xai-/, ["grok"]], [/^(AIza|AQ\.)/, ["gemini"]], [/^\d{6,}:[\w-]{30,}$/, ["telegram"]], [/^\d{5,10}-[0-9a-f]{20,40}$/, ["pixabay"]], [/^sk-proj-/, ["openai"]], [/^sk-/, ["openai", "deepseek"]]];
  chiave.addEventListener("input", () => {
    const x = chiave.value.trim(), di = (forme.find(([r]) => r.test(x)) || [0, []])[1], qui = chiave.dataset.chiave;
    const altra = di.length && !di.includes(qui);
    forma.classList.toggle("allarme", !!altra);
    forma.textContent = altra ? `Sembra una chiave di ${di.map(s => nomi[s]).join(" o ")}, non di ${nomi[qui]}: controlla.` : di.length ? `Ha la forma di una chiave di ${nomi[qui]}.` : "";
  });
}

// Tetti solo per le chiavi a pagamento.
const tipi = [...document.querySelectorAll("input[name=tipo][type=radio]")], tetti = document.querySelector("[data-solo=pagamento]");
if (tipi.length && tetti) {
  const vedi = () => { tetti.hidden = tipi.some(t => t.checked && t.value !== "pagamento"); };
  tipi.forEach(t => t.addEventListener("change", vedi));
  vedi();
}

// «Scrivi»: cambiando tema si mettono il suo formato e il suo esempio. Senza JavaScript restano quelli del tema con cui la pagina e' arrivata.
const tema = document.querySelector("select[data-tema]");
if (tema) tema.addEventListener("change", () => {
  const o = tema.selectedOptions[0], f = tema.form.elements;
  f.argomento.placeholder = o.dataset.esempio || "Es.: di cosa parla il video e i fatti veri da dire.";
  if (o.dataset.formato && f.formato.value !== o.dataset.formato) {
    f.formato.value = o.dataset.formato;
    f.secondi.value = o.dataset.formato === "lungo" ? "180" : "40";
  }
});

// Un foglio corretto e non salvato non si perde per un tocco sbagliato.
const foglio = document.querySelector("[data-foglio]");
if (foglio) {
  salvato = !("cambiato" in foglio.dataset);      // scene tolte o aggiunte: non ancora salvate
  foglio.addEventListener("input", () => { salvato = false; });
  addEventListener("beforeunload", e => { if (!salvato) e.preventDefault(); });
}

// Il menu del telefono si apre e si chiude da solo: qui si chiude anche toccando fuori o con Esc.
const menu = document.querySelector(".menu");
if (menu) {
  document.addEventListener("click", e => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
  menu.addEventListener("keydown", e => { if (e.key === "Escape" && menu.open) { menu.open = false; menu.querySelector("summary").focus(); } });
}

// Conti alla rovescia: solo il testo, una volta ogni 10 secondi.
setInterval(() => document.querySelectorAll("[data-fine]").forEach(x => {
  const m = Math.max(0, Math.floor((x.dataset.fine - Date.now() / 1000) / 60));
  x.textContent = m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
}), 10000);

// Grafici: il valore della colonna sotto il dito, il mouse o le frecce. Gli stessi numeri sono nella tabella.
document.querySelectorAll(".grafico").forEach(g => {
  const fumetto = g.querySelector(".fumetto");
  let scelta = null;
  const via = () => { scelta?.classList.remove("scelta"); scelta = null; fumetto.hidden = true; };
  const vedi = v => {
    if (v === scelta) return;
    via();
    scelta = v;
    v.classList.add("scelta");
    const nome = document.createElement("b");
    nome.textContent = v.dataset.nome;
    fumetto.replaceChildren(nome, v.dataset.valore);
    fumetto.hidden = false;
    const c = v.querySelector(".tocca").getBoundingClientRect(), q = g.getBoundingClientRect(), l = fumetto.offsetWidth;
    const destra = c.right - q.left + 8, posto = destra + l <= q.width ? destra : c.left - q.left - l - 8;
    fumetto.style.left = `${Math.min(Math.max(0, posto), q.width - l)}px`;
  };
  g.querySelectorAll("svg").forEach(s => {
    const voci = [...s.querySelectorAll(".voce")];
    const sotto = e => { const v = e.target.closest?.(".voce"); if (v) vedi(v); };
    s.addEventListener("pointermove", sotto);
    s.addEventListener("pointerdown", sotto);
    s.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") via(); });
    s.addEventListener("blur", via);
    s.addEventListener("keydown", e => {
      const i = voci.indexOf(scelta), n = { ArrowRight: i + 1, ArrowLeft: i < 0 ? voci.length - 1 : i - 1, Home: 0, End: voci.length - 1 }[e.key];
      if (e.key === "Escape") return via();
      if (n === undefined) return;
      e.preventDefault();
      vedi(voci[Math.min(Math.max(n, 0), voci.length - 1)]);
    });
  });
});
