"""CYW43 API double. Verify configuration, startup order and mode isolation."""
from pathlib import Path
import importlib.util
import sys
import types
from unittest.mock import patch
import unittest


class Radio:
    def __init__(self, mode):
        self.mode = mode
        self.enabled = False
        self.params = {}
        self.connection = None
        self.stations = 0

    def active(self, value=None):
        if value is not None:
            if value and self.mode == 1:
                assert self.params.get("key") and self.params.get("security") == WLAN.SEC_WPA_WPA2
            self.enabled = value
        return self.enabled

    def config(self, param=None, **kw):
        assert self.mode == 1 and not self.enabled
        if kw:
            self.params.update(kw)
        if param:
            return self.params[param]

    def connect(self, ssid, password):
        assert self.mode == 0 and self.enabled
        self.connection = (ssid, password)

    def isconnected(self):
        return bool(self.stations if self.mode == 1 else self.connection)

    def ifconfig(self):
        return ("192.168.4.1" if self.enabled else "0.0.0.0",)


class WLAN:
    IF_STA, IF_AP = 0, 1
    SEC_WPA_WPA2 = 0x400006

    def __new__(cls, itf=0):
        return cls.radio[itf]


class WifiTests(unittest.TestCase):
    def setUp(self):
        WLAN.radio = [Radio(0), Radio(1)]
        self.sta, self.ap = WLAN.radio
        self.cfg = types.SimpleNamespace(WIFI_MODE="ap", AP_SSID="Pixelled-TEST",
                                         AP_PASSWORD="TestPassword123")
        self.old = types.SimpleNamespace(SSID="TestLAN", PASSWORD="LocalTestKey")
        path = Path(__file__).resolve().parents[1] / "pico" / "plwifi.py"
        spec = importlib.util.spec_from_file_location("plwifi",path)
        self.wifi = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"network":types.SimpleNamespace(WLAN=WLAN)}):
            spec.loader.exec_module(self.wifi)

    def test_hotspot_starts_without_clients_and_remains_available(self):
        self.sta.enabled = True
        wlan, hotspot = self.wifi.start(self.cfg)
        self.assertTrue(hotspot and wlan is self.ap and wlan.active())
        self.assertFalse(self.sta.active())
        self.assertIsNone(self.sta.connection)
        self.assertEqual(self.ap.params,dict(ssid=self.cfg.AP_SSID,key=self.cfg.AP_PASSWORD,
                                           security=WLAN.SEC_WPA_WPA2,channel=6))
        for clients in (0,1,2,0):
            wlan.stations = clients
            self.assertTrue(self.wifi.ready(wlan,hotspot))

    def test_switch_back_to_legacy_station(self):
        self.wifi.start(self.cfg)
        wlan, hotspot = self.wifi.start(self.old)
        self.assertFalse(hotspot or self.ap.active())
        self.assertTrue(self.wifi.ready(wlan,hotspot))
        self.assertEqual(self.sta.connection,(self.old.SSID,self.old.PASSWORD))

    def test_minimum_and_radio(self):
        import time
        self.cfg.AP_PASSWORD="12345678"
        wlan,hotspot=self.wifi.start(self.cfg)
        with patch.object(time,"ticks_ms",side_effect=[0,100,3100,5000],create=True), \
             patch.object(time,"ticks_diff",side_effect=lambda a,b:a-b,create=True):
            wlan.status=lambda name: [None]*wlan.stations
            snapshot=self.wifi.monitor(wlan,hotspot)
            self.assertEqual(snapshot(),{"mode":"ap","clients":0})
            wlan.stations=2
            self.assertEqual(snapshot()["clients"],0)
            self.assertEqual(snapshot()["clients"],2)
            self.sta.status=lambda name:-62
            self.assertEqual(self.wifi.monitor(self.sta,False)(), {"mode":"station","rssi":-62})

    def test_change_password(self):
        self.wifi.start(self.cfg)
        self.cfg.AP_PASSWORD = "AnotherPassword123"
        self.wifi.start(self.cfg)
        self.assertEqual(self.ap.params["key"], self.cfg.AP_PASSWORD)

    def test_no_open_hotspot_on_bad_config(self):
        for password in ("", "123", "1234567", "a"*64, "a"*12+"\n", "b"*12+"ä"):
            self.cfg.AP_PASSWORD = password
            with self.assertRaises(ValueError):
                self.wifi.start(self.cfg)
            self.assertFalse(self.ap.active() or self.sta.active())

    def test_no_fallback(self):
        self.cfg.WIFI_MODE = "unknown"
        with self.assertRaises(ValueError):
            self.wifi.start(self.cfg)
        self.assertFalse(self.ap.active() or self.sta.active())
        with patch.object(self.ap,"config",return_value=0):
            self.cfg.WIFI_MODE = "ap"
            with self.assertRaises(ValueError):
                self.wifi.start(self.cfg)
        self.assertFalse(self.ap.active() or self.sta.active())
