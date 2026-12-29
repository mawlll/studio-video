"""Risponde alle domande di avvia.sh in un terminale finto. Password a caso, solo per questa macchina: resta in $RUNNER_TEMP/pw."""
import os, pty, re, secrets, select, subprocess, sys, time
f = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "pw")
if not os.path.exists(f):
    with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT, 0o600), "w") as x: x.write(secrets.token_urlsafe(18))
pw = open(f).read()
m, s = pty.openpty()
p = subprocess.Popen(sys.argv[1:], stdin=s, stdout=s, stderr=s, start_new_session=True, close_fds=True)
os.close(s)
R = [(r"Nome utente[^\n]*: $", "prova"), (r"Ripeti password: $", pw), (r"Password: $", pw), (r"Lo metti adesso\?[^\n]*: $", ""), (r"Scrivi SI[^\n]*: $", "SI")]
coda = ""
while True:
    if select.select([m], [], [], 1)[0]:
        try: b = os.read(m, 65536)
        except OSError: break
        if not b: break
        t = b.decode("utf-8", "replace"); sys.stdout.write(t); sys.stdout.flush(); coda = (coda + t)[-600:]
        for k, v in R:
            if re.search(k, coda):
                time.sleep(.5); os.write(m, (v + "\n").encode()); coda = ""; break
    elif p.poll() is not None: break
sys.exit(p.wait())
