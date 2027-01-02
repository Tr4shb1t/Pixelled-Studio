#!/usr/bin/env python3
"""Pixelled Studio 0.2.1 | macOS, Python 3.10+ | nur im vertrauten WLAN.
Im neuen Privat-Ordner starten. Studio-Live, Automation und Dauertest vorher beenden.
Standardlauf liest nur. --animation ersetzt die Anzeige im RAM.
--upload schreibt zwei Bilder auf freien Platz 7. Kein Löschen, kein Überschreiben.
Einen eventuell noch offenen Teil-Upload zuvor abschließen. Studio hat nur einen
gemeinsamen temporären Upload. Die Ergebnisse enthalten keine Nutzdaten oder Schlüssel.
"""
import argparse
import hashlib
import http.client
from ipaddress import IPv4Address, IPv4Network
import json
import math
from datetime import datetime
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

HOST, PORT = None, 80
LAN = tuple(map(IPv4Network, ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")))
VERSION = "2025-11-25"
DELAY = .040
LIMIT = 6144
clock = time.monotonic
sleep = time.sleep

class Fault(Exception):
    """Only predefined labels or numeric codes, never a response or credentials."""


def need(ok, message):
    if not ok:
        raise Fault(message)


def local(argv, timeout=1.5):
    try:
        proc = subprocess.run(argv, capture_output=True, timeout=timeout, env={"LC_ALL":"C"})
        return proc.stdout.decode("ascii", "ignore")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def private_ip(value):
    try:
        addr = IPv4Address(value.strip())
    except ValueError:
        raise Fault("Bitte nur die vier Zahlen der IPv4-Adresse mit Punkten eingeben.") from None
    need(any(addr in block for block in LAN), "Bitte die private WLAN-IP des Pico verwenden.")
    return str(addr)


def wifi_device():
    ports = local(["/usr/sbin/networksetup","-listallhardwareports"], 5)
    lines=ports.splitlines()
    for i,line in enumerate(lines[:-1]):
        if re.search(r"Wi[- ]?Fi|AirPort|WLAN", line, re.I):
            matched = re.search(r":\s*(en\d+)\s*$",lines[i+1])
            if matched:
                return matched.group(1)
    raise Fault("WLAN-Schnittstelle des Mac nicht gefunden. WLAN einschalten und erneut starten.")


def same_lan(source, target, mask):
    if mask.startswith("0x"):
        mask = str(IPv4Address(int(mask,16)))
    net = IPv4Network((source,mask),strict=False)
    addr = IPv4Address(target)
    return addr in net and addr not in (net.network_address,net.broadcast_address,IPv4Address(source))


def route():
    # Purely local inspection. Never save interface addresses or SSIDs.
    r = local(["/sbin/route","-n","get",HOST])
    m = re.search(r"interface:\s*([a-zA-Z0-9._-]+)", r)
    if not m:
        return "-", "unknown", ""
    iface = m.group(1)
    cfg = local(["/sbin/ifconfig",iface])
    link = re.search(r"status:\s*(active|inactive)", cfg)
    state = link.group(1) if link else "unknown"
    for addr,mask in re.findall(r"\binet\s+([\d.]+)\s+netmask\s+(\S+)",cfg):
        try:
            if same_lan(addr,HOST,mask.lower()):
                return iface,state,addr
        except ValueError:
            continue
    return iface,state,""


def read_key(path):
    try:
        key = path.read_text(encoding="ascii").strip()
        need(re.fullmatch("[0-9a-fA-F]{64}",key), "Schlüsselformat prüfen")
        return key
    except (OSError, UnicodeError):
        raise Fault("Passende lokale Schlüsseldatei fehlt. Im aktuellen Ordner Privat starten.") from None


def animation(w, count):
    # Identical logical frames in both sizes. For 32 columns add black borders.
    frames, palette = [], {"A":"41CDFF","B":"FF9652","C":"8262F4"}
    for t in range(count):
        img = [["."]*30 for _ in range(16)]
        for x in range(30):
            y = round(8 + 4*math.sin(2*math.pi*(x/15-t/count)))
            img[y][x] = "A"
            img[y+1][x] = "C"
            if (x + t) % 8 == 1:
                img[2][x] = "B"
        # Separate marker identifies the group even after an uncertain ACK.
        for x in range(1, count+1):
            img[14][x] = "B"
        border = "." if w == 32 else ""
        frames.append([border+"".join(row)+border for row in img])
    return dict(frames=frames,palette=palette,ms=180,loop=True)


def expected_frames(args):
    pal = dict(args["palette"], **{".":"000000"})
    return ["".join(pal[c] for row in f for c in row.center(32,".")).lower()
            for f in args["frames"]]


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def packet(rid, name, args, extra=0):
    params = dict(name=name, arguments=args)
    base = dict(jsonrpc="2.0", id=rid, method="tools/call", params=params)
    if not extra:
        return compact(base)
    # Valid, inert MCP metadata. Its length mimics the earlier status call,
    # its contents do not attempt to reproduce Codex's private metadata.
    normal = len(compact(base))
    params["_meta"] = {"pixelled.test/padding": ""}
    n = normal + extra - len(compact(base))
    need(n >= 0, "Fülllänge zu klein")
    params["_meta"]["pixelled.test/padding"] = "x" * n
    data = compact(base)
    need(len(data) == normal + extra, "Fülllänge falsch")
    return data


def plan():
    extra = 1132 - len(packet(1000, "panel_status", {}))
    first = expected_frames(animation(32, 2))[0]
    upload = dict(slot=7, index=0, count=2, ms=410, replace=False, rgb=first)
    block = dict(upload, block=0, rgb=first[:768])
    full_size = len(packet(1000, "panel_upload", upload))
    return dict(extra=extra, full=full_size, full_meta=full_size+extra,
                block_meta=len(packet(1000, "panel_upload", block, extra)),
                **{"animation_%dx16_5" % w:len(packet(1000,"panel_animation",animation(w,5),extra))
                   for w in (30,32)})


def running():
    # Match the user's Python test, including launches through caffeinate.
    try:
        p = subprocess.run(["/usr/bin/pgrep", "-f",
            r"[Pp]ython[^ ]* .*test_mcp_3h[^ /]*\.py([[:space:]]|$)"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        raise Fault("Prozessprüfung fehlgeschlagen") from None
    need(p.returncode == 1, "Dreistundentest läuft noch oder Prozessprüfung fehlgeschlagen")


def number(value):
    return value if type(value) in (int,float) and math.isfinite(value) else None


def label(value):
    return value if type(value) is str and re.fullmatch("[a-z_]{0,32}", value) else "unknown"


class Session:
    def __init__(self, path, upload=False, animate=False):
        self.path = path
        self.out = dict(test="Pixelled-0.2.1-MCP-size", version=1, time=datetime.now().astimezone().isoformat(),
                        limit_B=LIMIT, delay_ms=round(DELAY*1000), simulated_sizes=plan(),
                        animation=animate, upload=upload, calls=[], verdict="läuft")
        self.rid = 1000
        self.start = clock()
        self.before = None
        self.net = None
        self.display = self.key = None
        self.misses = self.incomplete = self.oversize = self.recoveries = 0

    def save(self):
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        tmp.replace(self.path)

    def wire(self, row, endpoint, data=b"", token=None, timeout=10):
        start = clock()
        row.update(phase="Netzweg", body_B=len(data), received_B=0)
        try:
            need(route()==self.net, "WLAN-Netzweg geändert")
            mcp = endpoint=="/mcp"
            headers=[("POST " if mcp else "GET ")+endpoint+" HTTP/1.1",
                     "Host: "+HOST, "Connection: close", "Accept: application/json, text/event-stream"]
            if token:
                headers.append("Authorization: Bearer "+token)
            if mcp:
                headers+=["Content-Type: application/json","Content-Length: "+str(len(data))]
                if row["name"]!="initialize":
                    headers.append("MCP-Protocol-Version: "+VERSION)
            raw=("\r\n".join(headers)+"\r\n\r\n").encode("ascii")+data
            row["header_B"]=len(raw)-len(data)
            row["phase"]="TCP"
            start=clock()
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                if sys.platform=="darwin":
                    s.setsockopt(socket.IPPROTO_IP,getattr(socket,"IP_BOUND_IF",25),
                                 socket.if_nametoindex(self.net[0]))
                s.bind((self.net[2],0))
                s.connect((HOST,PORT))
                row["tcp_ms"]=round((clock()-start)*1000,1)
                row["phase"]="Senden"
                if mcp:
                    sleep(DELAY)
                s.sendall(raw)
                row["phase"]="Header"
                sent=clock()
                with http.client.HTTPResponse(s) as resp:
                    resp.begin()
                    row.update(http=resp.status, wait_ms=round((clock()-sent)*1000,1), expected_B=resp.length)
                    if token is None:
                        need(resp.status==401 and resp.getheader("WWW-Authenticate")=='Bearer realm="Pixelled"',
                             "Keine passende Pico-Antwort")
                    seq=resp.getheader("X-Pixelled-Trace","")
                    if re.fullmatch("[0-9]{1,8}",seq):
                        row["trace"]=int(seq)
                    row["phase"]="Antwort"
                    buf=bytearray()
                    while resp.length is None or resp.length>0:
                        left=timeout-(clock()-sent)
                        need(left>0,"Zeitlimit")
                        s.settimeout(left)
                        part=resp.read1(4096)
                        if not part:
                            break
                        buf.extend(part)
                        row["received_B"]=len(buf)
                        need(len(buf)<=32768,"Antwort zu groß")
                    need(row["expected_B"] is None or len(buf)==row["expected_B"],"Antwort unvollständig")
            row["phase"]="JSON"
            obj=json.loads(buf) if buf else {}
            need(isinstance(obj,dict),"JSON-Format")
            row["phase"]="fertig"
            return obj
        except Fault as e:
            row["issue"]=str(e)
        except (OSError,http.client.HTTPException,ValueError,EOFError) as e:
            row["issue"]=type(e).__name__
        finally:
            row["ms"]=round((clock()-start)*1000,1)
        return None

    def strict(self,name,endpoint,code,token,data=b""):
        row=dict(name=name)
        self.out["calls"].append(row)
        obj=self.wire(row,endpoint,data,token)
        self.save()
        need(obj is not None and row.get("http")==code,
             name+" fehlgeschlagen · "+row.get("issue","HTTP "+str(row.get("http","?"))))
        return obj

    def diagnosis(self):
        row={"name":"diagnose"}
        report=self.wire(row,"/api/diagnostics",token=self.display,timeout=6)
        if not (report and row.get("http")==200 and report.get("schema")==1):
            self.out["calls"].append(row)
            self.save()
            raise Fault("Diagnose fehlt · "+row.get("issue","HTTP "+str(row.get("http","?"))))
        metrics={k:number(report.get(k)) for k in ("uptime_s","requests","link_losses","errors",
            "slow_1s","free_B","min_free_B","max_loop_ms","peak_clients_http")}
        need(report.get("mcp_limit_B")==LIMIT,"Diagnose fehlt")
        metrics["rejected_413"]=number(report.get("rejected_413"))
        metrics["ram_min_B"]={k:number(v) for k,v in report.get("ram_min_B",{}).items()
                              if k in ("loop","pre_gc","post_gc","header","body","body_gc","json","tool","result","work","send","report","early_gc","snapshot")}
        low=report.get("min_at")
        if type(low) is list and len(low)==4:
            metrics["min_at"]=[number(low[0]),label(low[1]),label(low[2]),number(low[3])]
        for field in ("last_413","last_fault"):
            item=report.get(field)
            if type(item) is dict:
                metrics[field]={k:number(item.get(k)) for k in ("at_s","seq","body_B","received_B")}
                metrics[field].update({k:label(item[k]) for k in ("kind","phase","error","drain") if k in item})
        metrics["rssi"]=number((report.get("wifi") or {}).get("rssi"))
        traces=[]
        for r in report.get("recent",[]):
            need(type(r) is list and len(r)==12,"Diagnoseformat prüfen")
            traces.append(dict(zip(("at_s","kind","http","body_B","total_ms","queue_ms",
                    "gc_ms","read_ms","work_ms","write_ms","error","seq"),
                    (label(x) if i in (1,10) else number(x) for i,x in enumerate(r)))))
        return metrics,traces

    def check(self,folder):
        iface=wifi_device()
        self.net=route()
        need(self.net[0]==iface and self.net[1]=="active" and self.net[2],
             "Mac und Pico müssen direkt im selben WLAN sein")
        self.display=read_key(folder/"display.key")
        self.strict("probe","/api/status",401,None)
        st=self.strict("api","/api/status",200,self.display)
        need(st.get("studio")=="0.2.1" and st.get("build") is None,"Studio 0.2.1 benötigt")
        need(not any(st.get(k) for k in ("error","maintenance","trial")),"Gerätestatus prüfen")
        wifi=st.get("wifi") or {}
        need(wifi.get("mode")=="station" and wifi.get("pm_none") is True,"Station mit PM_NONE benötigt")
        mcp=st.get("mcp") or {}
        kid=mcp.get("key_id","")
        need(mcp.get("enabled") and re.fullmatch("[a-f0-9]{16}",kid),"MCP-Konfiguration prüfen")
        self.key=read_key(folder/("mcp-"+kid+".key"))
        need(hashlib.sha256(self.key.encode("ascii")).hexdigest()[:16]==kid,"MCP-Schlüssel passt nicht")
        tools={"panel_status","panel_info"}
        if self.out["upload"]:
            tools.update(["panel_upload","panel_store"])
        if self.out["animation"]:
            tools.update(["panel_animation","panel_snapshot"])
        missing=tools-set(mcp.get("tools",[]))
        need(not missing,"Fehlende MCP-Freigaben · "+", ".join(sorted(missing)))
        init=dict(jsonrpc="2.0",id=1,method="initialize",params=dict(protocolVersion=VERSION,
                 capabilities={},clientInfo=dict(name="Pixelled-Size",version="1")))
        hello=self.strict("initialize","/mcp",200,self.key,compact(init))
        need(hello.get("id")==1 and hello.get("result",{}).get("protocolVersion")==VERSION,"MCP-Version")
        self.strict("initialized","/mcp",202,self.key,compact(dict(jsonrpc="2.0",method="notifications/initialized")))
        self.before=self.diagnosis()
        self.out["start"]=self.before[0]
        info=self.call("Panel","panel_info",{})
        need((info.get("width"),info.get("height"),info.get("channels"),info.get("block_pixels"),
              info.get("body_bytes"))==(32,16,3,128,LIMIT),"Erwartet 32 × 16 RGB, Blöcke mit 128 Pixeln und 6144 Byte")
        print("0.2.1 · WLAN PM_NONE · MCP bereit · 32 × 16 RGB · Live-Status bitte aus lassen",flush=True)

    def match(self,row):
        try:
            after=self.diagnosis()
        except Fault:
            row["diagnosis_retry"]=True
            # At most one extra diagnostic read. Never retry a write.
            sleep(1)
            after=self.diagnosis()
        stats,entries=after
        prev,old=self.before
        row["device"]=stats
        self.before=after
        self.out["end"]=stats
        need(stats["uptime_s"]>=prev["uptime_s"] and stats["requests"]>=prev["requests"],
             "Pico-Neustart oder Zähler zurückgesetzt")
        need(stats["link_losses"]==prev["link_losses"],"Pico meldet WLAN-Unterbrechung")
        new=[r for r in entries if r["seq"] not in {o["seq"] for o in old}]
        if "trace" in row:
            hits=[r for r in new if r["seq"]==row["trace"]]
            source="trace"
        else:
            hits=[r for r in new if r["body_B"]==row["body_B"] and r["kind"] in (row["name"],"mcp")]
            source="size"
        if len(hits)==1:
            row.update(pico=hits[0],match=source)
        else:
            row["match"]="none"

    def call(self,case,name,args,extra=0,allow_reject=False):
        self.rid+=1
        data=packet(self.rid,name,args,extra)
        oversize=len(data)>LIMIT
        need(oversize==allow_reject and len(data)<=8192,"Unerwartete Testgröße")
        row=dict(name=name,case=case,elapsed_s=round(clock()-self.start,2),metadata_extra_B=extra,
                 target_http=413 if oversize else 200)
        self.out["calls"].append(row)
        obj=self.wire(row,"/mcp",data,self.key)
        self.save()
        sleep(.18)
        try:
            self.match(row)
        finally:
            self.save()
        pico=row.get("pico",{})
        http=row.get("http")
        got=pico.get("http")
        print("%-22s %4d B · Mac %s · Pico %s · %g ms"%
              (case,len(data),http or "–",got or "–",row["ms"]),flush=True)
        if oversize:
            self.oversize+=1
            if row.get("issue") or not obj or not obj.get("error") or obj.get("limit_B")!=LIMIT or http!=413 or row["expected_B"]!=row["received_B"]:
                row["rejection_body"]="unconfirmed"
                self.incomplete+=1
            else:
                row["rejection_body"]="received"
            info=row["device"].get("last_413") or {}
            ok=(got==413 and pico.get("body_B")==len(data) and http in (413,None)
                and info.get("seq")==pico["seq"] and info.get("drain")=="ok"
                and info.get("received_B")==info.get("body_B")==len(data))
            row["confirmed"]=ok
            if not ok:
                self.misses+=1
            self.save()
            print("  Ablehnung am Pico "+("bestätigt" if ok else "nicht sicher zugeordnet")+
                  (" · Fehlerantwort am Mac unvollständig oder fehlend" if row["rejection_body"]=="unconfirmed" else ""),flush=True)
            sleep(.25)
            self.status("Erholung")
            self.recoveries+=1
            need(ok,"413 fehlt oder ist nicht eindeutig. Keine weiteren großen Anfragen.")
            return None
        need(obj is not None and http==200,case+" · "+row.get("issue","HTTP "+str(http)))
        need(obj.get("id")==self.rid and obj.get("jsonrpc")=="2.0","MCP-Antwort passt nicht")
        if "error" in obj:
            row["rpc_code"]=number(obj["error"].get("code"))
            raise Fault(case+" · RPC-Fehler")
        result=obj.get("result") or {}
        need(not result.get("isError"),case+" · Werkzeug abgelehnt")
        text=result["content"][0]["text"]
        value={} if text=="OK" else json.loads(text)
        need(isinstance(value,dict),case+" · Ergebnisformat")
        need(got==200 and pico.get("body_B")==len(data) and pico.get("kind")==name and not pico.get("error"),
             case+" · Pico-Diagnose stimmt nicht mit dem Aufruf überein")
        self.last_call=row
        if name=="panel_snapshot":
            need(row.get("expected_B")==row["received_B"],"Snapshot-Längenangabe fehlt oder weicht ab")
        row["confirmed"]=True
        self.save()
        return value

    def status(self,case,extra=0,over=False):
        st=self.call(case,"panel_status",{},extra,over)
        if not over:
            need(st.get("build") is None and not st.get("trial"),"Unerwarteter Status")
            self.last_call["free_B"]=number(st.get("free"))
            self.save()

    def boundaries(self):
        p=self.out["simulated_sizes"]
        print("Lesetest · JSON-Größe einschließlich MCP-Metadaten · HTTP 413 oberhalb 6144 B erwartet")
        self.status("Kompakt")
        compact_size=len(packet(1000,"panel_status",{}))
        for title,n in [("Metadaten-Vergleich",1132),("Blockgröße",p["block_meta"]),
                        ("Vollbild kompakt",p["full"]),("Altes Limit",4096),("Altes Limit + 1",4097),
                        ("Animation mit Meta",4160),("Vollbild mit Meta",p["full_meta"]),
                        ("Knapp unter Limit",LIMIT-1),("Genau am Limit",LIMIT),
                        ("Ein Byte zu viel",LIMIT+1),("Übergröße",7168)]:
            self.status(title,n-compact_size,n>LIMIT)
        self.status("Kontrolle am Limit",LIMIT-compact_size)
        print("Größenvergleich abgeschlossen. Bisher nur Lesezugriffe.",flush=True)

    def animation_test(self):
        print("Animationstest · Anzeige wird im RAM ersetzt",flush=True)
        a,b=animation(30,5),animation(32,5)
        # Mark the wider scene in a different color to prove it was accepted.
        b["palette"]["A"]="48EB9F"
        # Keep the same extra metadata for both widths, on either side of the old limit.
        add=4000-len(packet(1000,"panel_animation",a))
        c=animation(32,5)
        for title,args,extra in [("30x16 mit Meta",a,add),("32x16 mit Meta",b,add),
                                 ("32x16 kompakt",c,0)]:
            self.call(title,"panel_animation",args,extra)
            sleep(.65)
            frame=self.call("Bildvergleich","panel_snapshot",{})
            good=frame.get("rgb","").lower() in expected_frames(args)
            self.last_call["frame_match"]=good
            need(good,"Snapshot weicht ab")
        print("Drei Bildvergleiche OK · Wellenanimation bleibt sichtbar",flush=True)

    def upload_test(self):
        print("Uploadtest · ausschließlich auf freien Platz 7 · replace=false",flush=True)
        def slots():
            lst=self.call("Motivliste","panel_store",{"action":"list"}).get("slots")
            need(type(lst) is list and all(type(i) is dict and type(i.get("slot")) is int for i in lst),
                 "Speicherliste unvollständig")
            return {i["slot"]:(i.get("frames"),i.get("ms")) for i in lst}
        initial=slots()
        need(7 not in initial,"Platz 7 belegt. Kein Upload gestartet.")
        f=expected_frames(animation(32,2))
        a=dict(slot=7,index=0,count=2,ms=410,replace=False,rgb=f[0])
        extra=self.out["simulated_sizes"]["extra"]
        first=self.call("Upload mit Meta","panel_upload",a,extra)
        need(first==dict(slot=7,stored=False,received=1,count=2),"Vollbild nicht bestätigt")
        need(slots()==initial,"Speicherliste hat sich vor Abschluss geändert.")
        for i in range(4):
            args=dict(a,index=1,block=i,rgb=f[1][768*i:768*(i+1)])
            response=self.call("Upload Block %d/4"%(i+1),"panel_upload",args,extra)
            need(response==dict(slot=7,stored=i==3,received=2 if i==3 else 1,count=2),
                 "Block nicht bestätigt")
        need(slots()=={**initial,7:(2,410)},"Gespeicherte Animation nicht bestätigt")
        self.out["stored_slot"]=7
        print("Platz 7 bestätigt · 2 Bilder à 410 ms · keine Wiedergabe gestartet",flush=True)

    def final_probe(self):
        # A failed exchange gets one last read-only connectivity check.
        # Never change interface or retry a failed write.
        if self.before is None or self.net!=route():
            return
        try:
            self.strict("Abschluss-API","/api/status",200,self.display)
            print("Status-API nach Abbruch erreichbar.")
            self.rid+=1
            r={"name":"Abschluss-MCP"}
            self.out["calls"].append(r)
            res=self.wire(r,"/mcp",packet(self.rid,"panel_status",{}),self.key,timeout=4)
            r["confirmed"]=bool(res and r.get("http")==200 and res.get("id")==self.rid and
                              res.get("result") and not res["result"].get("isError"))
            print("MCP-Status nach Abbruch", "erreichbar." if r["confirmed"] else "nicht bestätigt.")
            self.out["after_abort"]=self.diagnosis()[0]
        except Exception:
            print("Abschlusskontrolle unvollständig.")

    def run(self,folder,check=False):
        self.check(folder)
        if check:
            self.status("Vorprüfung")
            return
        self.boundaries()
        if self.incomplete and (self.out["animation"] or self.out["upload"]):
            raise Fault("Fehlerantwort unvollständig. Anzeige und Motivspeicher bleiben unverändert.")
        if self.out["animation"]:
            self.animation_test()
        if self.out["upload"]:
            self.upload_test()
        self.status("Abschluss")
        print("HTTP 413 am Pico %d/%d · Fehlerantwort am Mac nicht vollständig bestätigt %d · anschließender Status OK %d/%d"%
              (self.oversize-self.misses,self.oversize,self.incomplete,self.recoveries,self.oversize))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip",help="WLAN-IP des Pico")
    parser.add_argument("--check",action="store_true",help="Nur Vorprüfung")
    parser.add_argument("--animation",action="store_true",help="Zusätzlich die Anzeige durch die Wellenanimation ersetzen")
    parser.add_argument("--upload",action="store_true",help="Zusätzlich Platz 7 beschreiben, nur wenn frei. Startet einen neuen Teil-Upload.")
    args=parser.parse_args()
    if args.check and (args.animation or args.upload):
        parser.error("--check einzeln verwenden")
    if sys.platform!="darwin":
        print("Dieses Programm ist für macOS vorgesehen.")
        return 2
    global HOST
    try:
        HOST=private_ip(args.ip)
        running()
        path=Path(__file__).resolve().with_name(datetime.now().strftime("Pixelled-Groesse-0.2.1-%Y%m%d-%H%M%S-%f.json"))
        path.touch(mode=0o600,exist_ok=False)
        session=Session(path,args.upload,args.animation)
    except Fault as e:
        print(e)
        return 2
    except OSError:
        print("Protokoll neben dem Skript nicht anlegbar.")
        return 2
    try:
        session.run(Path.cwd(),args.check)
        state="Vorprüfung OK" if args.check else ("Grenze bestätigt · Übertragungsauffälligkeit" if session.incomplete else "Test OK")
        code=int(bool(session.incomplete))
    except Fault as e:
        state="Abbruch · "+str(e)
        session.final_probe()
        code=2
    except KeyboardInterrupt:
        state="Manuell beendet"
        code=130
    except Exception as e:
        state="Abbruch · "+type(e).__name__
        code=2
    session.out.update(verdict=state,expected_rejections=session.oversize,unconfirmed=session.misses,
                       incomplete_rejections=session.incomplete,successful_recoveries=session.recoveries)
    print(state)
    try:
        session.save()
    except OSError:
        print("Protokoll konnte nicht abgeschlossen werden.")
        return 2
    print("JSON-Protokoll neben dem Skript ·",path.name)
    return code


if __name__=="__main__":
    sys.exit(main())
