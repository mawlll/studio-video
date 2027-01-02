"""Un solo «Pubblica» per piu' posti. YouTube va per primo; quando e' riuscito qui si mettono in fila «Manda su Telegram» e «Manda su TikTok», quelli
che il proprietario ha lasciato spuntati nella conferma. Sono richieste come le altre: ognuna ha il suo esito, e una che va male non tocca le altre.
Con un'uscita programmata TikTok va subito nella coda di Buffer, che lo pubblica alla stessa ora anche a PC spento; Telegram non ha una coda,
e parte da qui quando YouTube dice che il video e' pubblico.
esiti/seguiti.json, che la pagina legge soltanto. «seguiti»: {progetto: {di: richiesta che ha pubblicato, anche: [...], data, canale, riuscita, messi: {azione: id}, ora, prima}}. Finito = tolto.
`prima` e' quello che valeva gia': se YouTube rifiuta la data nuova vale ancora la vecchia, e con lei il suo post.
«no»: {progetto: {giri, dopo, id, stato}}, i video tolti dal proprietario che in Buffer sono, o possono essere, in coda («no_instagram» per Instagram). Si toglie finche' Buffer non conferma, anche dopo uno spegnimento.
Prima si scrive e poi si mette in fila: dopo uno spegnimento si riprende da li', con lo stesso id, quindi mai due volte."""
import secrets, time
from avvisi import log
from comune import AZIONI, ESITI, RETI, RICHIESTE, elementi, istante, programmati, scrivi_json, seguiti, stati_veri, tiktok_fatti, tiktok_no

TARDI = 86400                                            # un giorno a PC spento: non si manda piu' di sorpresa, si dice
GUARDA = 60                                              # ogni quanto si guarda se un video programmato e' uscito
DOPO, CANALE = {"tiktok": "dopo", "instagram": "dopo_ig"}, {"tiktok": "canale", "instagram": "canale_ig"}
INSISTI = (20, 60, 180, 600, 1800, 3600, 6 * 3600)       # annullo non riuscito: quando riprovare. Vicino all'ora di uscita piu' spesso. Buffer gratuito fa 1000 richieste al mese


class Seguito:
    def __init__(self):
        self.tutti, self.guardato, self.no = seguiti(), {}, {x: tiktok_no(x) for x in RETI}

    def _salva(self, tutti, no):
        if tutti != self.tutti or no != self.no:
            scrivi_json(ESITI / "seguiti.json", {"seguiti": tutti, "no": no["tiktok"]} | ({"no_instagram": no["instagram"]} if no["instagram"] else {}), 5)
            self.tutti, self.no = tutti, no

    def _scrivi(self, nome, c):
        self._salva({k: x for k, x in self.tutti.items() if k != nome} | ({nome: c} if c else {}), self.no)

    def segna(self, nome, di, anche, data, canale=None, canale_ig=None):
        """Prima che «Pubblica» o «Programma» parta. Se riesce vale questa; se YouTube dice no, resta quello che si era chiesto prima."""
        c = self.tutti.get(nome)
        prima = c and (c.get("prima") if c["di"] == di else c)      # stessa richiesta ripresa: il «prima» e' gia' scritto
        self._scrivi(nome, {"di": di, "anche": list(anche), "data": data, "canale": canale, "riuscita": False, "messi": {}, "ora": time.time()} | ({"canale_ig": canale_ig} if canale_ig else {}) | ({"prima": prima} if prima else {}) if anche or prima else None)

    def dopo(self, nome, data, canale, rete="tiktok"):
        """Per Buffer era troppo tardi: TikTok (o Instagram) parte da qui appena il video e' pubblico, come Telegram."""
        c = self.tutti.get(nome) or {"di": "", "anche": [], "data": data, "riuscita": True, "messi": {}, "ora": time.time()}
        self._scrivi(nome, c | {"anche": [x for x in c["anche"] if x != rete] + [rete], "data": c["data"] or data, CANALE[rete]: canale, DOPO[rete]: True, "messi": {k: x for k, x in c["messi"].items() if k != rete}})

    def di_no(self, nome, giri=0, rete="tiktok"):
        """Questo video su TikTok non deve piu' uscire. `giri` = 1: un annullo sta gia' partendo."""
        self._salva(self.tutti, self.no | {rete: self.no[rete] | {nome: {"giri": giri, "dopo": time.time() + INSISTI[0] if giri else 0, "stato": None, "id": None}}})

    def di_si(self, nome, rete="tiktok"):
        """L'ha richiesto di nuovo."""
        self._salva(self.tutti, self.no | {rete: {k: x for k, x in self.no[rete].items() if k != nome}})

    def togli(self, reg):
        """Mette in fila gli annulli che mancano. Lo si chiama anche durante i lavori lunghi: un urgente passa accanto."""
        for rete in RETI:
            self._togli(reg, rete)

    def _togli(self, reg, rete):
        if not self.no[rete] or (fatti := tiktok_fatti(rete)) is None:
            return
        ora, no, parte = time.time(), {}, []
        for nome, c in self.no[rete].items():
            v = fatti.get(nome) or {}
            s, quando = v.get("stato"), istante(v.get("quando"))
            if s != "programmato" and any(x["stato"] == "in_corso" and x["azione"] == rete and x["oggetto"] == nome for x in reg.voci):
                no[nome] = c                             # non si sa ancora se finira' in coda
                continue
            if s not in ("programmato", "invio") or not quando:      # tolto, mai arrivato, o gia' mandato: niente piu' da annullare
                continue
            if quando < ora + 60:
                log.error("%s: un video tolto non si è potuto togliere dalla coda in tempo", RETI[rete], extra={"tipo": RETI[rete] + "NonTolto"})
                continue
            if c.get("stato") not in (None, s):          # ritrovato adesso: subito
                c = c | {"giri": 0, "dopo": 0}
            if ora >= c["dopo"] and not (c.get("id") and (RICHIESTE / f"{c['id']}.json").exists()):
                passo = INSISTI[min(c["giri"] + (s == "invio"), len(INSISTI) - 1)]      # un invio mai confermato Buffer puo' mostrarlo dopo qualche minuto
                c = c | {"giri": c["giri"] + 1, "dopo": ora + min(passo, max(20, (quando - ora) / 3)), "id": self._id()}
                parte.append((c["id"], nome))
            no[nome] = c | {"stato": s}
        self._salva(self.tutti, self.no | {rete: no})
        for i, nome in parte:
            scrivi_json(RICHIESTE / f"{i}.json", {"azione": f"{rete}_annulla", "oggetto": nome, "quando": time.time(), "guardato": False}, 5)

    def dimentica(self, nome, solo=None):
        """Il video si toglie: quello che non e' ancora in fila non ci va piu'."""
        def senza(c):
            if not c:
                return None
            anche, prima = [x for x in c["anche"] if solo and x != solo], senza(c.get("prima"))
            return {k: x for k, x in c.items() if k != "prima"} | {"anche": anche} | ({"prima": prima} if prima else {}) if anche or prima else None
        if nome in self.tutti:
            self._scrivi(nome, senza(self.tutti[nome]))

    def suo(self, nome, i):
        """Questa richiesta l'ha messa in fila lui: puo' aspettare piu' delle altre."""
        return i in (self.tutti.get(nome) or {}).get("messi", {}).values()

    def avanti(self, reg):
        for nome, c in list(self.tutti.items()):
            try:
                self._uno(nome, c, reg)
            except (KeyError, TypeError, AttributeError):      # file rovinato: non si indovina
                log.error("seguiti.json non torna per un video", exc_info=True)
                self._scrivi(nome, None)

    def _uno(self, nome, c, reg):
        voce = lambda i: next((v for v in reversed(reg.voci) if v["id"] == i), None)
        if not c["riuscita"]:
            v = voce(c["di"])
            if v and v["stato"] == "in_corso" or not v and (RICHIESTE / f"{c['di']}.json").exists():
                return
            if not v or v["stato"] not in ("fatto", "avvisi"):
                # non si sapeva se era riuscito: lo dira' la lettura degli stati
                bene = False if not v or v["stato"] != "incerto" or time.time() - c["ora"] > TARDI else (self._pubblico(nome) or None) if v["azione"] == "pubblica" else self._con_data(nome, c, v["fine"])
                if bene is None:
                    if annulli := [x for x in c["anche"] if x.endswith("_annulla")]:      # il no del proprietario non aspetta YouTube. Una volta sola
                        for x in annulli:
                            self.di_no(nome, rete=x.removesuffix("_annulla"))
                        self._scrivi(nome, c | {"anche": [x for x in c["anche"] if x not in annulli]})
                    return
                if not bene:
                    return self._scrivi(nome, c.get("prima"))
            c = {k: x for k, x in c.items() if k != "prima"} | {"riuscita": True}
            self._scrivi(nome, c)
        resta, uscito = [], None
        for x in c["anche"]:
            if x.endswith("_annulla"):
                self.di_no(nome, rete=x.removesuffix("_annulla"))
                continue
            i = c["messi"].get(x)
            if i and voce(i):
                continue
            resta.append(x)
            if i and (RICHIESTE / f"{i}.json").exists():
                continue
            su = x in RETI
            aspetta = bool(c["data"]) and (x == "telegram" or su and c.get(DOPO[x]) is True)
            quando = (istante(c["data"]) if aspetta else None) or c["ora"]
            if quando > time.time():
                continue
            if aspetta and uscito is None:
                uscito = self._pubblico(nome)
            if aspetta and not uscito and time.time() - quando < TARDI:
                continue
            e = elementi().get(nome)
            if not i and time.time() - quando > TARDI or not e:
                reg.nuova(id=self._id(), azione=x, oggetto=nome, titolo=e["titolo"][:200] if e else "", stato="rifiutata",
                          testo=f"Doveva partire da solo, ma è passato più di un giorno: se lo vuoi ancora, tocca «{AZIONI[x][0]}».")
                resta.remove(x)
                continue
            i = i or self._id()
            c = c | {"messi": c["messi"] | {x: i}}
            self._scrivi(nome, c)
            sposta = su and (e[x] or {}).get("stato") == "programmato"
            if sposta:
                self.di_si(nome, x)                      # lo toglie lui, prima di rimetterlo
            scrivi_json(RICHIESTE / f"{i}.json", {"azione": x, "oggetto": nome, "quando": time.time(), "guardato": False} | ({"data": c["data"]} if su and c["data"] and not aspetta else {})
                        | ({CANALE[x]: c[CANALE[x]]} if su and c.get(CANALE[x]) else {}) | ({"sposta": True} if sposta else {}), 5)
        self._scrivi(nome, c | {"anche": resta} if resta else None)

    @staticmethod
    def _id():
        return f"{time.time_ns():019d}-{secrets.token_hex(8)}"

    def _con_data(self, nome, c, da):
        """Il cambio di data e' riuscito? None = gli stati letti sono di prima."""
        if stati_veri()[0] <= da:
            return None
        e = elementi().get(nome)
        return bool(e) and (e["stato"] == "pubblico" or istante(programmati().get(e["id"])) == istante(c["data"]))

    def _pubblico(self, nome):
        """Leggere tutti i progetti dal disco costa: una volta al minuto."""
        if time.monotonic() - self.guardato.get(nome, -GUARDA) < GUARDA:
            return False
        self.guardato[nome] = time.monotonic()
        e = elementi().get(nome)
        return bool(e and e["stato"] == "pubblico")
