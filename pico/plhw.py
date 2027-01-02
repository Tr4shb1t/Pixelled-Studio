"""Setup values. Old 32x16 configurations still work in update mode."""
try:
    import plsettings as cfg
except ImportError:
    cfg = None
MCP_BODY = 6144
LAYOUT = getattr(cfg, "LAYOUT", ((0,), (1,)))
STARTS = getattr(cfg, "STARTS", ("BR", "TL"))
PW = getattr(cfg, "PW", 32)
PH = getattr(cfg, "PH", 8)
W, H = PW*len(LAYOUT[0]), PH*len(LAYOUT)
BPP = getattr(cfg, "BPP", 3)
ROWS = getattr(cfg, "ROWS", False)
COLOR_PROFILE = getattr(cfg, "COLOR_PROFILE", True)
ACCESS = getattr(cfg, "ACCESS", "key")
USERHASH = getattr(cfg, "USERHASH", "")
if not (8<=W<=64 and 8<=H<=64 and W*H<=512 and BPP in (3,4)):
    raise ValueError("Panel dimensions")
