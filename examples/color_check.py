# Pixelled Studio 0.2.1 | 32 x 16 RGB
# Im Expertenmodus unter Python laden und "Programm testen" waehlen.
# Originalfarben. Der Pico wendet das Profil bei der Ausgabe an.
# Die Helligkeit fuer den Vergleich unveraendert lassen.

FARBEN = (
    (255, 102, 51), (255, 204, 68), (97, 223, 136), (40, 227, 223),
    (68, 125, 255), (174, 112, 255), (255, 52, 97), (255, 255, 255)
)


def draw(m, frame, state):
    if m.width != 32 or m.height != 16 or m.bpp != 3:
        raise ValueError("Dieses Testbild braucht 32 x 16 RGB")
    for i, rgb in enumerate(FARBEN):
        m.rect(i * 4, 6, 3, 4, rgb, fill=True)
