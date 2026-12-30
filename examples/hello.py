def draw(m, frame, state):
    for text, y, color, font in (
        ("PIXEL", 0, (255, 90, 24), "classic"),
        ("PICO W", 10, (70, 190, 255), "mini")
    ):
        x = (m.width - m.text_width(text, font=font)) // 2
        m.set_text(x, y, text, color, font=font)
    # Ohne Rückgabewert bleibt das Bild stehen.
