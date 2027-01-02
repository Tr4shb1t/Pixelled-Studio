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
        if self.mode == 0:
            assert param=="pm" or kw==dict(pm=WLAN.PM_NONE)
            self.params.update(kw)
            return self.params.get("pm",0xa11142)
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
    PM_NONE = 0x10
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
            self.assertEqual(self.wifi.monitor(self.sta,False)(), {"mode":"station","rssi":-62,"pm_none":False})

    def test_station_pm_readback(self):
        wlan,hotspot=self.wifi.start(self.old)
        self.assertIs(self.wifi.pm_none(wlan),False)
        self.assertIs(self.wifi.pm_none(wlan,True),True)
        self.assertEqual(wlan.params,dict(pm=WLAN.PM_NONE))
        wlan.params["pm"]=0xa11140
        self.assertIs(self.wifi.pm_none(wlan),True)
        with patch.object(wlan,"config",return_value=0xa11142):
            self.assertIs(self.wifi.pm_none(wlan,True),False)

    def test_pm_unsupported(self):
        wlan,hotspot=self.wifi.start(self.old)
        with patch.object(wlan,"config",side_effect=OSError()):
            self.assertIsNone(self.wifi.pm_none(wlan,True))
            self.assertIsNone(self.wifi.pm_none(wlan))
        self.assertTrue(self.wifi.ready(wlan,hotspot))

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

    def test_boot_and_reconnect(self):
        """Use the actual main loop with a simulated loss and recovery."""
        import asyncio
        import contextlib
        import io
        import runpy
        from unittest.mock import Mock, AsyncMock
        from types import SimpleNamespace as Record
        path = Path(__file__).resolve().parents[1] / "pico" / "main.py"
        for ap in (False, True):
            with self.subTest(ap=ap):
                cfg = Record(TOKEN="", ADMIN="", PIN=0, LIMIT=64, SHOW_IP=False, AP_SSID="test")
                radio = Mock()
                radio.ifconfig.return_value = ("192.0.2.1",)
                wifi = Mock()
                wifi.start.return_value = (radio, ap)
                wifi.ready.side_effect = [False, True, True, False, True, True]
                wifi.pm_none.return_value = True
                app = Mock(build=None)
                app.display.tick.return_value = 10
                slot = Record(slot="base", pending=False, reboot=False)
                http = Record(sessions=False,client=None)
                class Done(Exception):
                    pass
                timer = AsyncMock(side_effect=[None]*5+[Done()])
                modules = dict(machine=Record(reset_cause=lambda:1,WDT_RESET=2),plsettings=cfg,
                    plstore=Record(Slots=lambda:slot,read=lambda _:None,atomic=None,remove=lambda _:None),
                    plwifi=wifi,plapp=Record(App=lambda *args:app),
                    plhttp=Record(Http=lambda *args:http),pixelled=Record(__version__="1.2.0"))
                with patch.dict(sys.modules,modules),patch.object(sys,"path",sys.path.copy()):
                    run = runpy.run_path(str(path))["run"]
                    run.__globals__.update(time=Record(ticks_ms=lambda:0,ticks_diff=lambda a,b:a-b),
                        gc=Record(mem_free=lambda:81920,collect=lambda:None),
                        asyncio=Record(start_server=AsyncMock(),sleep_ms=timer))
                    output=io.StringIO()
                    with contextlib.redirect_stdout(output),self.assertRaises(Done):
                        asyncio.run(run())
                self.assertIsNone(app.build)
                self.assertIn("Studio 0.2.1 | http://",output.getvalue())
                self.assertEqual(wifi.pm_none.call_count,0 if ap else 2)
                self.assertEqual(output.getvalue().count("WLAN PM_NONE OK"),0 if ap else 2)
