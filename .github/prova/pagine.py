"""Entra nella dashboard con un browser vero e guarda ogni pagina. pagine.py <indirizzo> <browser>"""
import os, sys
from playwright.sync_api import sync_playwright
base, nome = sys.argv[1].rstrip("/"), sys.argv[2]
pw = open(os.path.join(os.environ["RUNNER_TEMP"], "pw")).read()
guai = 0
with sync_playwright() as p:
    b = getattr(p, nome).launch(); c = b.new_context(viewport={"width": 1200, "height": 900}); g = c.new_page()
    err = []; g.on("console", lambda m: m.type == "error" and err.append(m.text)); g.on("pageerror", lambda e: err.append(str(e)))
    g.goto(base + "/"); g.fill("[name=utente]", "prova"); g.fill("[name=password]", pw)
    g.click("form button"); g.wait_for_load_state()
    dentro = g.locator("[name=password]").count() == 0
    print(nome, "accesso:", "ok" if dentro else "NO, resta fuori", g.url)
    g.screenshot(path=f"foto_{nome}_canale.png")
    if not dentro: sys.exit(1)
    err.clear()
    for via in ["/", "/progetti", "/scrivi", "/collegamenti", "/numeri", "/account", "/aiuto"]:
        r = g.goto(base + via); print(nome, via, r.status, g.title()); guai += r.status != 200
        g.screenshot(path=f"foto_{nome}_{via.strip('/') or 'canale'}.png")
    print(nome, "errori console:", err); guai += len(err)
sys.exit(bool(guai))
