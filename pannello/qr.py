"""Il disegno da inquadrare per il codice a 6 cifre, senza librerie: QR versione 5, correzione L (un blocco solo), fino a 106 caratteri ASCII."""
LATO, DATI, CORREZIONE = 37, 108, 26


def _resto(dati):
    """Reed-Solomon su GF(256), polinomio 0x11d."""
    esp, log, x = [0] * 512, [0] * 256, 1
    for i in range(255):
        esp[i] = esp[i + 255] = x
        log[x] = i
        x = x << 1 ^ (0x11d if x & 128 else 0)
    g = [1]
    for i in range(CORREZIONE):
        g = [(g[j] if j < len(g) else 0) ^ (esp[log[g[j - 1]] + i] if j else 0) for j in range(len(g) + 1)]
    r = [0] * CORREZIONE
    for b in dati:
        f, r = b ^ r[0], r[1:] + [0]
        if f:
            r = [a ^ esp[log[f] + log[c]] for a, c in zip(r, g[1:])]
    return r


def griglia(testo):
    """37 righe di 37 caselle, 1 = nera."""
    b = testo.encode("ascii")
    if len(b) > DATI - 2:
        raise ValueError("testo troppo lungo")
    bit = f"0100{len(b):08b}" + "".join(f"{x:08b}" for x in b) + "0000"
    d = [int(bit[i:i + 8], 2) for i in range(0, len(bit), 8)]
    d += [(0xec, 0x11)[i % 2] for i in range(DATI - len(d))]
    d = "".join(f"{x:08b}" for x in d + _resto(d)) + "0" * 7
    m = [[None] * LATO for _ in range(LATO)]
    for cy, cx in (3, 3), (3, LATO - 4), (LATO - 4, 3):              # tre quadrati grandi, col bordo bianco
        for y in range(max(0, cy - 4), min(LATO, cy + 5)):
            for x in range(max(0, cx - 4), min(LATO, cx + 5)):
                m[y][x] = int(max(abs(y - cy), abs(x - cx)) not in (2, 4))
    for y in range(28, 33):                                          # quello piccolo, centro in (30, 30)
        for x in range(28, 33):
            m[y][x] = int(max(abs(y - 30), abs(x - 30)) != 1)
    for i in range(8, LATO - 8):
        m[6][i] = m[i][6] = 1 - i % 2
    f, r = 0b01000, 0b01000 << 10                                    # correzione L, maschera 0
    for i in range(4, -1, -1):
        r ^= 0x537 << i if r >> (i + 10) & 1 else 0
    f = (f << 10 | r) ^ 0x5412
    v = [f >> i & 1 for i in range(15)]                              # dal bit meno pesante
    for i in range(15):
        y = i if i < 6 else i + 1 if i < 8 else LATO - 15 + i
        x = LATO - 1 - i if i < 8 else 15 - i if i < 9 else 14 - i
        m[y][8], m[8][x] = v[i], v[i]
    m[LATO - 8][8] = 1
    n, su = 0, True
    for x in range(LATO - 1, 0, -2):
        x -= x <= 6
        for y in range(LATO - 1, -1, -1) if su else range(LATO):
            for c in (x, x - 1):
                if m[y][c] is None:
                    m[y][c] = int(d[n]) ^ ((y + c) % 2 == 0)
                    n += 1
        su = not su
    return m


def svg(testo):
    """Senza stili dentro: la CSP non li farebbe passare."""
    p = "".join(f"M{x + 4} {y + 4}h1v1h-1z" for y, r in enumerate(griglia(testo)) for x, c in enumerate(r) if c)
    n = LATO + 8
    return f'<svg class="qr" viewBox="0 0 {n} {n}" role="img" aria-label="Disegno da inquadrare con l\'app dei codici"><path fill="#fff" d="M0 0h{n}v{n}H0z"/><path fill="#000" d="{p}"/></svg>'
