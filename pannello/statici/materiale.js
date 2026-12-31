// «Riempi manualmente» e «Metti la tua»: scelto il file parte da solo, con la barra vera. In ascolto sul documento, perche' app.js rifa' il contenuto; mentre si carica non lo tocca (inviato).
let carico = false, scelgo = false;
// Mentre si sceglie il file la pagina non si rifa': il campo sparirebbe, e con lui la foto scelta, senza un errore. Finisce con la scelta, con «Annulla», o (browser vecchi) toccando di nuovo la pagina.
const smetti = () => { if (scelgo && !carico) scelgo = inviato = false; };
document.addEventListener("click", e => { if (e.target.matches?.(".materiale input[type=file]") && !carico) scelgo = inviato = true; });
document.addEventListener("cancel", e => { if (e.target.closest?.(".materiale")) smetti(); }, true);
for (const k of ["pointerdown", "keydown"]) document.addEventListener(k, smetti, true);
const heic = async f => { const b = new Uint8Array(await f.slice(0, 12).arrayBuffer()), s = String.fromCharCode(...b); return s.slice(4, 8) === "ftyp" && ["heic", "heix", "hevc", "heim", "heis", "mif1", "msf1", "avif", "avis"].includes(s.slice(8)); };
const mandaFile = (casa, f) => new Promise(fine => {
  const x = new XMLHttpRequest(), barra = casa.querySelector("progress"), detto = casa.querySelector("[role=status]");
  x.open("POST", "/materiale/carica");
  x.setRequestHeader("content-type", "application/octet-stream");
  for (const k of ["gettone", "progetto", "scena"]) x.setRequestHeader("x-" + k, casa.dataset[k]);
  x.upload.onprogress = e => {
    if (!e.lengthComputable) return;
    barra.value = Math.floor(100 * e.loaded / e.total);
    detto.textContent = e.loaded < e.total ? `Carico: ${barra.value}%` : "Arrivato, un attimo";
  };
  x.onload = () => { try { fine(JSON.parse(x.responseText)); } catch { fine({ ok: false, testo: "Non è arrivato: ricarica la pagina e riprova." }); } };
  x.onerror = () => fine({ ok: false, testo: "Non è arrivato: la rete si è interrotta, o il file non va bene. Riprova." });
  x.send(f);
});
document.addEventListener("change", async e => {
  const casa = e.target.closest?.(".materiale"), f = e.target.files?.[0];
  if (casa && !f) smetti();
  if (!casa || !f || carico) return;
  scelgo = false;
  const barra = casa.querySelector("progress"), detto = casa.querySelector("[role=status]"), campi = document.querySelectorAll(".materiale input");
  detto.classList.remove("allarme");
  carico = inviato = true;
  campi.forEach(c => { c.disabled = true; });
  barra.hidden = false; barra.value = 0;
  const r = !f.size || f.size > +casa.dataset.peso ? { ok: false, testo: `Il file è vuoto, o più grande di ${casa.dataset.peso / 1048576} MB.` }
    : await heic(f).catch(() => false) ? { ok: false, testo: "È una foto HEIC, che qui non so aprire. Salvala come JPEG, o fanne uno screenshot." } : await mandaFile(casa, f);
  carico = inviato = false;
  campi.forEach(c => { c.disabled = false; c.value = ""; });
  barra.hidden = true;
  detto.textContent = r.testo;
  detto.classList.toggle("allarme", !r.ok);
  if (!r.ok) return;
  if (!await rifai(AbortSignal.timeout(8000)).catch(() => false)) return location.reload();
  document.dispatchEvent(new Event("visibilitychange"));     // app.js riparte a guardare subito, non fra venti secondi
});
addEventListener("beforeunload", e => { if (carico) e.preventDefault(); });
