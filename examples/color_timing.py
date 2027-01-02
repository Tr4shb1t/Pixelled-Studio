# Pixelled Studio 0.2.1 | 32 x 16 RGB
# Im Expertenmodus unter Python laden und "Programm testen" waehlen.
# A = linear, B = mit Farbprofil. Median in Mikrosekunden pro 512 Pixel.
# Beide Pfade laufen nur im Messpuffer. Die LED-Ausgabe bleibt kalibriert.
try:
    from time import ticks_us, ticks_diff
except ImportError:
    from time import perf_counter_ns

    def ticks_us():
        return perf_counter_ns() // 1000

    def ticks_diff(a, b):
        return a - b

from pixelled import PanelMatrix


def draw(m, frame, state):
    if not frame:
        if (m.width, m.height, m.bpp) != (32, 16, 3) or m.color_profile != "gamma18-sat110":
            raise ValueError("Studio 0.2.1 mit Farbprofil und 32 x 16 RGB erforderlich")
        # Die acht Referenzfarben in der GRB-Reihenfolge des Ausgabe-Puffers.
        state["src"] = bytes((102,255,51,204,255,68,223,97,136,227,40,223,
                              125,68,255,112,174,255,52,255,97,255,255,255))*64
        state["dst"] = bytearray(len(m.buf))
        state["a"], state["b"] = [], []
    dst = state["dst"]
    m.buf[:] = state["src"]
    saved = m.master
    try:
        # Nur den Messpuffer mit festem Testwert skalieren.
        m.master = 9
        for i in range(2):
            if (frame+i) % 2:
                t = ticks_us()
                m._compose(dst)
                b = ticks_diff(ticks_us(), t)
            else:
                t = ticks_us()
                PanelMatrix._compose(m, dst)
                a = ticks_diff(ticks_us(), t)
    finally:
        m.master = saved
        m.clear()
    if frame >= 8:
        state["a"].append(a)
        state["b"].append(b)
    if frame < 108:
        m.set_text(2, 5, "TEST", (255,255,255), font="mini")
        return 32
    state["a"].sort()
    state["b"].sort()
    a, b = state["a"][50], state["b"][50]
    state.clear()
    print("512 RGB | Median 101 | A linear", a, "us | B Profil", b, "us | Delta", b-a, "us")
    m.set_text(0, 1, "A %d" % a, (255,255,255), font="mini")
    m.set_text(0, 9, "B %d" % b, (255,255,255), font="mini")
