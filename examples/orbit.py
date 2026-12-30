def draw(m, frame, state):
    x = 2 + abs(frame % (2 * (m.width - 5)) - (m.width - 5))
    y = 2 + abs(frame % (2 * (m.height - 5)) - (m.height - 5))
    m.set_pixel_circle(x, y, 2, (255, 104, 35), fill=True)
    m.set_pixel(x - 1, y - 1, (255, 230, 120))
    m.set_pixel_line(0, m.height - 1, m.width - 1, m.height - 1, (22, 110, 255))
    return 70
