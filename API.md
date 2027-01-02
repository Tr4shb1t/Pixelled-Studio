# HTTP API and MCP

**English** · [Deutsch](API.de.md) · [Setup](README.md)

Use the Pico's IPv4 address on the LAN or `http://192.168.4.1` on its hotspot. Port 80 carries plain HTTP. Use a trusted network without public forwarding. Keep the display, MCP and administrator keys separate. The hotspot password only joins Wi-Fi.

## Send a scene

Run in the directory containing the extracted `Privat/` folder. This example reads the status, then replaces the current display with scrolling text. It leaves brightness unchanged.

```sh
PICO=http://192.168.4.1
DISPLAY_KEY="$(cat Privat/display.key)"
curl -H "Authorization: Bearer $DISPLAY_KEY" "$PICO/api/status"
curl -H "Authorization: Bearer $DISPLAY_KEY" -H "Content-Type: application/json" \
  --data '{"mode":"scroll","text":"HELLO PIXELLED!","color":"FF7025","font":"mini","ms":65}' \
  "$PICO/api/scene"
unset DISPLAY_KEY
```

The root page is public. Display calls accept a display key or, in password mode, a password-derived token or active session. Locked mode disables direct display operations. Send JSON with Content-Length. The header limit is 2048 bytes and the body limit is 4096 bytes for the Studio API. Only `POST /mcp` allows 6144 bytes including the JSON-RPC envelope and metadata. Up to three connections can send headers concurrently. Once headers are complete, body reads, dispatch and response writes share a single lock. A slow body can still delay subsequent requests. The eight-second timeout includes queueing. On overload respect HTTP 503 and Retry-After. Check input for 400 and credentials for 401.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | Versions, slot and trial state, mode, brightness, error, free heap in bytes, motion, USB maintenance and Wi-Fi. Radio readings can be null. |
| POST | `/api/scene` | Replace the scene and return status. |
| POST | `/api/brightness` | Send `{"brightness":10}` to adjust the global value without restarting the scene. |
| POST | `/api/start` | Save an eligible LED scene for startup. Full Python requires signed expert access. |
| POST | `/api/session` | Password mode only. Exchange the derived login token for a random session. Up to four sessions, valid for up to 12 hours or until reboot. |
| POST | `/api/logout` | Revoke the supplied session. A session cannot create a new session or grant admin access. |
| GET | `/api/challenge` | Requires the display key. A new challenge replaces the previous one. |

`brightness` ranges from 0 to the configured `limit`. After three seconds without another change the Pico saves the new value. `pending_save` indicates a pending write. `applied` includes the optional Python frame cap. These values are raw levels, not percentages. No automatic power limiting is implemented.

| Scene mode | Parameters |
|---|---|
| `text` | Centered `text` must fit. Use `classic` or `mini` for `font` and six hex digits RRGGBB for `color`. |
| `scroll` | Up to 80 characters after normalization. `ms` is 16–500 per pixel, default 70. |
| `pixels` | `rgb` contains six hex digits per LED, in rows from top left. The library handles physical wiring. |
| `led` | Use the [LED editor](README.md#first-animation) to generate validated drawing operations. |
| `off` | Stops the scene and preserves the global setting. |

Supported text includes A–Z, 0–9, spaces and `:!?<>-+./%=°ÄÖÜ`. Lowercase is converted to uppercase and ß to SS.

## Animations

Send each JSON example to `POST /api/scene`. Use 2–24 centered frames. Each frame must fit the configured matrix and have equal-width rows. A dot means black. Map up to 32 individual printable ASCII symbols, excluding dots and spaces, to RGB colors. Frame duration is 16–2000 ms, default 120. Looping defaults to true.

```json
{"mode":"animation","palette":{"R":"ff3045","W":"fff1cb"},"frames":[[".R.","WWW"],["R..","WWW"],[".R.","WWW"],["..R","WWW"]],"ms":160,"loop":true}
```

For HTTP only, `packed` replaces `frames` with run-length encoded full frames. A positive integer repeats the next symbol. Digits cannot be palette keys. For 512 LEDs the following example moves one pixel between opposite corners.

```json
{"mode":"animation","packed":["R511.","511.R"],"palette":{"R":"FF6633"},"ms":300}
```

```json
{"mode":"effect","effect":"bounce","rows":[".G.","GGG","G.G"],"palette":{"G":"30EE84"},"dx":1,"dy":1,"x":2,"y":3,"ms":120}
```

- `snow` and `stars` accept `density` from 1 to 64, default 24, and `color`.
- `pulse`, `fly` and `bounce` accept a default sprite with `color` or a custom one with `rows` and `palette`. The top-left position `x,y` must keep the sprite on screen. The default is centered.
- For `fly` and `bounce`, `dx,dy` are integer steps from −3 to 3. At least one axis must allow movement. Positive means right or down.
- Send `{"mode":"stop"}`, `{"mode":"resume"}` or `{"mode":"speed","ms":80}` to control playback. Check `motion` in the status response. For frame sequences, `motion.cached` is true if all frames are cached as RGB data in RAM and false if the Pico redraws them from source data during playback. For effects this field is null. Scenes run locally until replaced. Save a startup scene to persist it.

## Direct MCP

[Configure Bionic or Strata](README.md#ai-clients). Connect a native client to `http://PICO-IP/mcp` over Streamable HTTP. Use `Authorization: Bearer <MCP key>` and `Content-Type: application/json`. The wizard or local expert client generates a separate key when enabled. The computer keeps `Privat/mcp-<ID>.key`. The Pico stores the digest and permissions in `pl.mcp`. Disabling preserves the key. Rotating invalidates it. Each call checks current permissions.

The Pico supports JSON responses to POST, with HTTP 202 for accepted notifications. It has no persistent event stream. Authenticated GET and DELETE return 405. A client may send GET and tools/list together. HTTP 403 can indicate a browser Origin header, 404 a disabled endpoint and 401 an invalid key. During library trials only status is available. The [server implementation](pico/plmcp.py) lists the protocol versions and schemas.

| Tool | Example arguments |
|---|---|
| `panel_status` | `{}` returns versions, slot, mode, free memory in bytes and brightness settings. |
| `panel_text` | `{"text":"HELLO","scroll":true,"color":"40E9BB","font":"mini","ms":70}` |
| `panel_art` | `{"rows":[".R.R.","RRRRR",".RRR.","..R.."],"palette":{"R":"FF5420"}}` |
| `panel_brightness` | `{"brightness":7}` changes the global setting within the manual limit. |
| `panel_off` | `{}` turns off the LEDs and leaves Wi-Fi on. |
| `panel_animation` | Use the frame example without `mode`. Use `frames`, not `packed`. |
| `panel_effect` | `{"effect":"pulse","color":"FF2550","ms":90}` |
| `panel_stop` | `{}` pauses. `{"resume":true}` resumes. |
| `panel_speed` | `{"ms":140}` |

The [MCP guide](MCP.md) includes examples for all 29 tools and explains layers, storage slots and schedules. Pause and speed controls apply to the original animations and effects.

Use the separate brightness tool. Tools cannot execute Python, change the maximum, save startup content, update libraries or manage credentials.

The optional [legacy stdio adapter](pixelled_mcp.py) uses the display API with its own tools. The Pico's MCP allowlist does not apply to that route. For a local client install `mcp==1.29.0` in a virtual environment and start the script with `PIXELLED_IP` and `PIXELLED_TOKEN` set to the board address and display key. Prefer the direct endpoint for per-tool permissions.

## Signed administration

Start the [local client](README.md#expert-mode) only when needed. It checks Host, Origin and the custom header for changes. The local-only endpoints `/local/mcp-test` and `/local/mcp-key` check connectivity and retrieve the private key respectively. Local `/admin/zip` accepts library archives up to 4,000,000 bytes. It does not send an entire ZIP to the Pico.

See [Panel.sign and Panel.upload](studio.py). Each POST needs a fresh challenge. The client decodes the admin key from hex and signs the nonce, LF, request path, LF and exact body bytes with HMAC-SHA256. It sends the hex digest as `X-Signature` alongside display authorization. Challenges expire after 30 seconds. Keep admin credentials private. Signing does not encrypt data.

| POST path on the Pico | Body or action |
|---|---|
| `/admin/restart` | Signed POST with an empty body. When `can_restart` is true, the Pico replies with `{"restarting":true}` and restarts in the same slot. A pending USB maintenance boot, library upload or trial blocks the restart. |
| `/admin/maintenance` | Empty body schedules one paused boot. Send `cancel` to revoke. |
| `/admin/mcp` | Enable or disable, select tools and optionally supply a replacement key digest. |
| `/admin/limit` | `{"limit":32}` sets the manual cap from 1 to 255. |
| `/admin/status`, `/admin/scene`, `/admin/brightness` | Expert operations independent of ordinary user login. |
| `/admin/run` | Trusted UTF-8 Python implementing `draw(m, frame, state)`, up to 4096 bytes. |
| `/admin/save`, `/admin/clear` | Save or remove startup content. |
| `/admin/begin` | Library manifest of module names, lengths and SHA-256 digests. |
| `/admin/chunk/<name>/<offset>` | Up to 3072 bytes for an allowed module. |
| `/admin/launch`, `/admin/confirm`, `/admin/fallback` | Start trial, accept trial or reject it. Outside a trial fallback selects the base library. |

## Performance since Studio 0.2.0

`GET /api/status` and `panel_status` expose the same performance fields. Send this example to `/api/scene` or omit `mode` and call `panel_effect`.

```json
{"mode":"effect","effect":"stars","ms":16}
```

| Field | Meaning |
|---|---|
| `fps` | Measured scene submissions per second. Initially `null`, 0 on static or paused scenes. Brightness changes do not count. |
| `frame_ms` | Requested interval in ms. 0 indicates a static or paused scene. 16 requests a 60 FPS cadence using a mix of 16 and 17 ms intervals. |
| `viper` | Pixelled accelerated core available. Individual operations can still use Python. |
| `parallel_mix` | Concurrent composition and DMA output enabled. |
| `free` | Current free heap in bytes. |

The same 16 ms minimum applies to scrolling, LED programs, expert callbacks and `panel_speed`. After changing speed allow at least one second and two frame intervals for a fresh reading.

## Diagnostics since 0.2.1

In 0.2.1, `/api/status` and `panel_status` report `build: null` for the stable release. In station mode, API status and diagnostics include the readback `wifi.pm_none`. True means power saving is disabled, false means enabled and null means unknown. Studio requests the setting on each connection. This field is absent in AP mode.

`GET /api/diagnostics` requires display access. Expert mode signs `POST /admin/diagnostics`. MCP requires a separate grant for `panel_diagnostics`. Status includes application uptime in `uptime_s`.

Schema 1 includes ten completed requests in `recent` (oldest first), the slowest in `worst` and ten `events` (uptime in seconds, kind, value). See `columns` for row order. Timings start at HTTP handler entry and cover explicit garbage collection, header and body reads, queueing for the shared lock, processing and writing through the last drain including JSON encoding. A read timeout marked `idle` means no data was read. A read timeout marked `header` means the header was incomplete. TCP setup and client receipt are outside the measurement. HTTP 0 means no response code was set. Rejections and MCP errors count. Successful diagnostics and challenge reads are excluded.

The main loop checks Wi-Fi readiness. In hotspot mode this means an active access point with an IP. Signal or client count and free RAM are sampled about every five seconds. `max_loop_ms` includes intentional waits. Records live only in RAM until restart and contain no addresses, keys, request text or images.

The `X-Pixelled-Trace` response header matches successful API and MCP data responses to `seq` within one boot.

Studio includes a trace ID and the JSON field `limit_B` with HTTP 413. For declared lengths up to 12,288 bytes the Pico discards the remaining body in chunks of at most 512 bytes for up to two seconds, subject to the overall deadline. Larger or incomplete requests can still lose the error response. Rejected calls never reach tool dispatch.

`snapshot_tx` starts as `null`. It records the latest snapshot response with trace number `seq`, HTTP body size `body_B`, bytes counted after successful local `drain()` calls in `drained_B` and attempted write count `writes`. Both sizes include the JSON-RPC envelope and exclude HTTP headers. Possible `state` values are `writing`, `drained`, `closed`, `failed` and `close_error`. Even `closed` only confirms local completion. Clients must verify receipt independently.

`min_mode` and `min_effect` describe the active display at the lowest free RAM sample since boot. For frame animations, `min_frames` and `min_cached` record the frame count and RGB cache flag. Otherwise they are `null`. The `min_at` format is unchanged. The previous scene may still be active while reading a replacement. This context does not establish causality.

`early_gc` counts additional main-loop collections below 12 KiB free, at most once every two seconds. `ram_min_B.early_gc` samples immediately afterwards and `ram_min_B.snapshot` after the local snapshot write.

`rejected_413` counts size rejections. `last_413` includes `body_B` (declared length), `received_B` and `drain` (ok, timeout, closed, limit). `last_fault` records the latest transport, memory or overload fault. `ram_min_B` adds per-stage minima to the periodic samples. `min_at` records uptime, stage, request kind and sequence number at the overall minimum. Pre-GC samples can include reclaimable objects. Compare `post_gc` and `body_gc` for the same scene.

## Output color profile

`/api/status` and `panel_status` report `color_profile` as `gamma18-sat110` or `linear`. Studio defaults to **gamma 1.8 and 110% saturation** on RGB panels running Pixelled 1.2.0. Studio corrects the output after layer blending and before global brightness. The preview, saved scenes and MCP snapshots retain their original RGB values. RGBW panels and Pixelled 1.1.0 keep linear output. Send ordinary RGB values. Studio multiplies HSV saturation by 1.10, clamps it to 100%, then applies `round(255 × (channel / 255)^1.8)` per channel with half-up rounding. `panel_snapshot` returns values before correction and global brightness.
