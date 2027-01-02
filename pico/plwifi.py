"""Exclusive station or access point for the Pico W CYW43 driver."""
import network


def start(cfg):
    mode = getattr(cfg, "WIFI_MODE", "station")
    if mode not in ("station", "ap"):
        raise ValueError("WIFI_MODE")
    sta = network.WLAN(network.WLAN.IF_STA)
    ap = network.WLAN(network.WLAN.IF_AP)
    # A MicroPython soft reset can leave the radio running in the old mode.
    if ap.active():
        ap.active(False)
    if sta.active():
        sta.active(False)
    if hasattr(network, "hostname"):
        network.hostname(getattr(cfg, "HOST", "pixelled"))
    if mode == "station":
        sta.active(True)
        sta.connect(cfg.SSID, cfg.PASSWORD)
        return sta, False

    ssid, password = cfg.AP_SSID, cfg.AP_PASSWORD
    if not ssid.strip() or len(ssid.encode()) > 32 or any(ord(c) < 32 or ord(c) == 127 for c in ssid):
        raise ValueError("Hotspot-Name ungueltig")
    if not (8 <= len(password) <= 63 and password == password.strip()
            and all(32 <= ord(c) <= 126 for c in password)):
        raise ValueError("Hotspot-Passwort ungueltig")
    # Configure the key before activation. Never fall back to an open network.
    auth = network.WLAN.SEC_WPA_WPA2
    ap.config(ssid=ssid, key=password, security=auth, channel=6)
    if ap.config("security") != auth:
        raise ValueError("Hotspot-Schutz nicht verfuegbar")
    ap.active(True)
    return ap, True


def ready(wlan, hotspot):
    # AP.isconnected() reports connected clients, not whether the AP is up.
    if hotspot:
        return wlan.active() and wlan.ifconfig()[0] != "0.0.0.0"
    return wlan.isconnected()


def pm_none(wlan, apply=False):
    # CYW43 may normalize the timing fields above the low mode nibble.
    try:
        off = network.WLAN.PM_NONE
        if apply:
            wlan.config(pm=off)
        actual = wlan.config("pm")
        if type(actual) is int:
            return (actual & 15) == (off & 15)
    except (OSError, ValueError, TypeError, AttributeError, NotImplementedError):
        pass
    return None


def monitor(wlan, hotspot):
    from time import ticks_ms, ticks_diff
    value = {"mode": "ap" if hotspot else "station"}
    last = None

    def snapshot(refresh=False):
        nonlocal last
        now = ticks_ms()
        if refresh or last is None or ticks_diff(now, last) >= 3000:
            last = now
            if not hotspot:
                value["pm_none"] = pm_none(wlan)
            try:
                if hotspot:
                    value["clients"] = len(wlan.status("stations"))
                else:
                    n = wlan.status("rssi")
                    value["rssi"] = n if type(n) is int and -120 <= n < 0 else None
            except (OSError, ValueError, TypeError, AttributeError):
                value["clients" if hotspot else "rssi"] = None
        return value
    return snapshot
