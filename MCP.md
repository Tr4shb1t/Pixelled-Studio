# Pixelled Studio 0.2.1 · MCP on the Pico W

**English** · [Deutsch](MCP.de.md)

The Pico serves up to 29 tools at `http://PICO-IP/mcp`. In hotspot mode use `http://192.168.4.1/mcp`. Use the separate MCP key on a trusted network. HTTP carries the key in clear text. Keep your personal ZIP and private folder to yourself.

## First check

1. From `Privat`, run `python3 test_pico.py 192.168.4.1` for a read-only installation check. Substitute the current IP on a home network.
2. Run `python3 studio.py 192.168.4.1`, open `http://127.0.0.1:8765/` and select **MCP**. Updating preserves existing permissions. Select and save the new permissions individually. Refresh the tool list in your AI client.
3. For an optional display demo, allow **Panel-Infos**, **Uhr anzeigen**, **Lauftext im Bereich** and **Figur bewegen**. From a second terminal in `Privat`, run `python3 test_pico.py 192.168.4.1 --ebenen`. This replaces the display with a clock set from the computer, a moving star and scrolling text. It needs at least 19 × 15 pixels. The animation continues after the computer disconnects. Send a new scene to end the demo.

## Tool arguments

Examples use a 32 × 16 matrix. The origin (0,0) is at the top left. X increases to the right, Y downwards. Use six hex digits RRGGBB without a hash. A dot is transparent for `panel_canvas` and `panel_sprite`.

Start with `panel_status`. Grant `panel_snapshot` only if the client may read the image. Granting `panel_store` also allows deletion. `panel_upload` writes to flash.

| Tool | Example | Result |
|---|---|---|
| `panel_diagnostics` | `{}` | Read uptime, Wi-Fi, RAM, errors and HTTP timings. Separate permission since 0.2.1. |
| `panel_status` | `{}` | Read mode, measured FPS, free RAM in bytes and the brightness limit. |
| `panel_text` | `{"text":"HI","scroll":false,"font":"mini","color":"40E9BB"}` | Show a still greeting. Set `scroll` to true for a ticker. |
| `panel_art` | `{"rows":[".R.R.","RRRRR",".RRR.","..R.."],"palette":{"R":"FF5420"}}` | Center a small heart. Dots are black. |
| `panel_brightness` | `{"brightness":5}` | Set a raw level within the current limit. The Pico saves changes after three seconds. |
| `panel_off` | `{}` | Stop the scene and turn off the LEDs. Wi-Fi stays on. |
| `panel_animation` | `{"frames":[["R.."],[".R."],["..R"]],"palette":{"R":"FF3045"},"ms":120,"loop":true}` | Loop a moving dot. Use 2–24 frames with a shared palette. |
| `panel_effect` | `{"effect":"stars","density":32,"ms":16}` | Start a meteor at a target of 60 FPS. Also available are `pulse`, `snow`, `bounce` and `fly`. |
| `panel_stop` | `{}` | Pause on the current frame. Send `{"resume":true}` to continue. |
| `panel_speed` | `{"ms":50}` | Set 50 ms per frame (20 FPS) and preserve pause state. |
| `panel_info` | `{}` | Dimensions, channels and limits |
| `panel_snapshot` | `{}` | Read current RGB image including overlays before global brightness. Returns visible content to the client. |
| `panel_canvas` | `{"x":4,"y":2,"rows":[".R.","RRR"],"palette":{"R":"FF6633"}}` | Patch a region of the base |
| `panel_draw` | `{"shape":"rect","x":2,"y":2,"width":8,"height":6,"color":"FF4477","fill":true}` | Also dot, line with x2/y2 and circle with radius |
| `panel_gradient` | `{"start":"161340","end":"F88358","axis":"y"}` | Gradient with optional x, y, width, height |
| `panel_shift` | `{"dx":1,"dy":0,"wrap":true}` | Shift the base with wraparound |
| `panel_program` | `{"ms":90,"ops":[["dot",null,["frame",32,"%"],[8],[255],[100],[0]]]}` | Animate a dot across row 8 |
| `panel_layers` | `{"action":"list"}` | List overlays, use remove with layer to remove one or clear to remove all |
| `panel_clock` | `{"time":"16:42:00","x":6,"layer":1}` | Clock, 19 × 5 pixels |
| `panel_ticker` | `{"layer":2,"y":11,"width":32,"text":"HELLO","ms":90}` | Scroll within a five-pixel-high strip |
| `panel_sprite` | `{"layer":3,"y":7,"rows":[".A.","AAA"],"palette":{"A":"FFD455"},"dx":1,"dy":0,"ms":80}` | Bounce up to 64 colored pixels |
| `panel_weather` | `{"celsius":-2,"condition":"snow"}` | Temperature and icon for sun, cloud, rain or snow |
| `panel_progress` | `{"percent":65,"y":14,"height":2,"layer":3}` | Progress from 0 to 100 percent |
| `panel_store` | `{"action":"save","slot":1}` | Save a still. Use list for inventory or delete with slot to erase one. |
| `panel_upload` | See below | Write an animation to flash in blocks |
| `panel_play` | `{"slot":1}` | Show a still or loop an animation |
| `panel_playlist` | `{"slots":[1,2],"seconds":10}` | Switch every ten seconds |
| `panel_transition` | `{"slot":2,"duration_ms":800}` | Crossfade and play the target |
| `panel_schedule` | `{"time":"17:45:00","entries":[{"at":"07:00","slot":1},{"at":"18:00","slot":2}]}` | Switch at daily local times |

Each row is a separate call. Start a frame sequence or effect before using `panel_stop` or `panel_speed`. Playback examples assume that slots 1 and 2 contain media. Check with `panel_store` and `{"action":"list"}` first. A new full-screen scene or `panel_off` ends overlays and playback.

## Local playback

Clock, weather, ticker, sprite and progress replace the display when you omit `layer`. Supply a layer number from 1 to 3 to replace just that overlay. Layer 3 is on top. The first overlay freezes the previous image as the base. Drawing, shifting and gradients update the base and preserve active overlays. Drawing on another running animation captures its current frame.

Clock and schedule advance from the supplied local time. Set the time again after reboot, daylight saving changes or clock drift. The client supplies and refreshes weather readings. The Pico makes no online requests for these features. A schedule uses the latest due entry, including yesterday's last entry when applicable. Schedules and playlists support up to twelve entries each. They run until another scene replaces them or the board restarts. Saved images and animations survive restarts. Startup settings stay unchanged.

`panel_program` accepts only bounded drawing instructions for dot, line, rect, circle and text. Use up to 32 instructions, including at most six shapes or text commands. Arguments are postfix expressions in lists. For instance, `["frame",32,"%"]` computes the frame counter modulo 32. MCP cannot execute arbitrary Python or change administrative settings.

## Upload larger animations

Slots 1 through 8 store RGB data. A 32 × 16 still occupies 1,544 bytes and a 64-frame animation occupies 98,312 bytes plus filesystem overhead. RGB excludes any separate white channel. Draw frequent updates in RAM. Reserve flash writes for media you want to keep.

Use 2 to 64 frames at 40 to 2,000 ms each. Send `slot`, `index`, `count`, `ms`, `rgb` and optionally `block` with each call. Order pixels by row starting at the top left. At 32 × 16 each block is 128 pixels or 768 hex characters. The final block may be shorter on smaller panels. Prefer blocks for AI clients. Omit `block` for a complete frame only if the entire JSON-RPC body, including metadata, fits in 6,144 bytes. Check `panel_info.body_bytes` for the current limit. Reduce the request after HTTP 413. Check stored slots before retrying an interrupted upload.

This Python example assumes a client function `call(name, arguments)` that raises on MCP errors. Slot 2 must be empty.

```python
for index, color in enumerate(("401000", "002040")):
    for block in range(4):
        call("panel_upload", dict(slot=2, index=index, block=block,
                                  count=2, ms=400, rgb=color * 128))
call("panel_play", {"slot": 2})
```

Upload one animation at a time. Frame 0, block 0 starts over. The final verified block commits the file and returns `stored=true`. Overwriting requires `replace=true` on every call. An interrupted upload leaves the previous file intact. Active playback locks the slots it uses. Send a different scene to release them.
