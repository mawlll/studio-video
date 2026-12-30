// Carica la musica (pagina «Musica» e foglio di «Scrivi»): un file per volta, con la barra vera; poi l'elenco, o la tendina, si aggiorna da solo finche' i brani non sono pronti.
const carica = document.querySelector(".carica");
if (carica) {
  const campo = carica.querySelector("input"), bottone = carica.querySelector("button"), barra = carica.querySelector("progress"), detto = carica.querySelector("[role=status]");
  let sveglia, occupato = false;
  const elenco = async () => {
    clearTimeout(sveglia);
    const qui = document.querySelector("#brani");
    if (!qui) return tendina();
    const usato = [...qui.querySelectorAll("audio")].some(a => !a.paused) || qui.querySelector("details[open]");      // non si toglie da sotto le dita
    if (!usato && !document.hidden) try {
      const r = await fetch("/musica", { cache: "no-store", signal: AbortSignal.timeout(8000) });
      const nuovo = new DOMParser().parseFromString(await r.text(), "text/html").querySelector("#brani");
      if (r.ok && !nuovo) return location.reload();
      if (r.ok) qui.replaceWith(nuovo);
    } catch { /* rete ferma: al prossimo giro */ }
    if (document.querySelector("#brani[data-attesa]")) sveglia = setTimeout(elenco, 2000);
  };
  // nel foglio non c'e' l'elenco: si legge la pagina Musica e si aggiungono alla tendina i brani nuovi, scegliendoli
  const scegli = document.querySelector("select[name=musica]"), parti = () => document.querySelectorAll("button[name=cosa][value=salva]");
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
