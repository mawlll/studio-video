// Avanzamento senza ricaricare; la pagina si rifa' solo quando cambia qualcosa e nessun video sta girando.
const segno = document.querySelector("[data-firma]");
let salvato = true;
document.addEventListener("submit", e => {
  salvato = true;
  setTimeout(() => e.target.querySelectorAll("button").forEach(b => b.disabled = true));
});
addEventListener("pageshow", () => document.querySelectorAll("button:disabled").forEach(b => b.disabled = false));
if (segno) {
  const giro = async () => {
    let attesa = "vivo" in segno.dataset ? 3000 : 20000;
    if (!document.hidden) try {
      const r = await fetch("/stato.json", { cache: "no-store" });
      if (r.ok && !(r.headers.get("content-type") || "").includes("json")) return location.reload();   // sessione finita
      if (r.ok) {
        const d = await r.json();
        const gira = [...document.querySelectorAll("video")].some(v => !v.paused);
        if (d.firma !== segno.dataset.firma && !gira) return location.reload();
        for (const l of d.lavori) {
          const p = document.querySelector(`progress[data-lavoro="${l.id}"]`);
          if (p && l.avanzamento !== null) p.value = l.avanzamento;
        }
      } else attesa = 60000;
    } catch { attesa = 20000; }
    setTimeout(giro, attesa);
  };
  setTimeout(giro, "vivo" in segno.dataset ? 2000 : 20000);
}

// Una richiesta di collegamenti o testi: si ricarica quando cambia stato.
const lavoro = document.querySelector("[data-ai]");
if (lavoro) {
  const giro = async () => {
    let attesa = 2000;
    if (!document.hidden) try {
      const r = await fetch("/stato.json", { cache: "no-store" });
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
  const nomi = { gemini: "Google Gemini", openai: "OpenAI", claude: "Claude", grok: "Grok", deepseek: "DeepSeek", telegram: "Telegram" };
  const forme = [[/^sk-ant-/, ["claude"]], [/^xai-/, ["grok"]], [/^(AIza|AQ\.)/, ["gemini"]], [/^\d{6,}:[\w-]{30,}$/, ["telegram"]], [/^sk-proj-/, ["openai"]], [/^sk-/, ["openai", "deepseek"]]];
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

// Un foglio corretto e non salvato non si perde per un tocco sbagliato.
const foglio = document.querySelector("[data-foglio]");
if (foglio) {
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
