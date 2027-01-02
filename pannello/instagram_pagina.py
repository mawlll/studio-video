"""Instagram nella pagina: e' tiktok_pagina.py con un'altra rete (R), cosi' i due riquadri non si allontanano. Esce solo se in Buffer c'e' un canale Instagram."""
import importlib.util, sys

_s = importlib.util.find_spec("tiktok_pagina")
_m = importlib.util.module_from_spec(_s)
_m.R = "instagram"
_s.loader.exec_module(_m)
sys.modules[__name__] = _m
