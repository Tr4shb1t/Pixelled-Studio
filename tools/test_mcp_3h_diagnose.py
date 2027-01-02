#!/usr/bin/env python3
"""Pixelled Studio 0.2.1 · WLAN-Vergleich · macOS · im Ordner Privat starten.
python3 test_mcp_3h.py --ping IP  (auch mit Studio 0.2.0)
python3 test_mcp_3h.py --check IP
caffeinate -di python3 test_mcp_3h.py --snapshots IP  (120 Bilder)
caffeinate -di python3 test_mcp_3h.py IP
Nur im eigenen vertrauenswürdigen WLAN nutzen. Der Pico muss als Station
verbunden sein. Keine Admin-Rechte, keine Änderungen an gespeicherten Motiven.
"""
import argparse
import csv
import hashlib
import http.client
from ipaddress import IPv4Address, IPv4Network
import json
import math
from datetime import datetime
from pathlib import Path
import re
import socket
import statistics
import subprocess
import sys
import time

HOST, PORT = None, 80
LAN = tuple(map(IPv4Network, ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")))
VERSION = "2025-11-25"
STEP, ROUNDS, DELAY = 60, 180, .040
REQUIRED = {"panel_status","panel_info","panel_effect","panel_animation","panel_snapshot",
            "panel_program","panel_clock","panel_ticker","panel_weather","panel_sprite","panel_layers"}
COLUMNS = ("time elapsed_s minute scene event interface link subnet result phase http "
           "request_B expected_B received_B tcp_ms send_ms headers_ms body_ms total_ms "
           "late_ms ping_ms duplicates mode fps free_B clients brightness limit device_error frame_match "
           "wifi_mode rssi_dbm pm_none trace pico_kind pico_error pico_uptime_s pico_losses pico_slow pico_errors pico_loop_ms "
           "pico_min_free_B pico_min_stage pico_min_trace pico_post_gc_B pico_413 pico_total_ms pico_queue_ms pico_gc_ms pico_read_ms pico_work_ms pico_write_ms "
           "pico_early_gc snap_trace snap_body_B snap_drained_B snap_writes snap_state "
           "pico_min_mode pico_min_effect pico_min_frames pico_min_cached").split()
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


def parse_ping(data):
    # Count one first reply per sequence. DUPs do not repair a lost request.
    first={}
    extra=0
    for seq,ms in re.findall(rb"icmp_seq=(\d+)[^\n]*?time[=<]([\d.]+)\s*ms",data):
        if seq in first:
            extra+=1
        else:
            first[seq]=float(ms)
    return list(first.values()),extra


def ping(source,target,n=2):
    cmd=["/sbin/ping","-n","-c",str(n),"-t",str(n+2),"-S",source,target]
    try:
        run=subprocess.run(cmd,capture_output=True,timeout=n+4,env={"LC_ALL":"C"})
        data=run.stdout
        if run.returncode not in (0,2) and not data:
            return "Fehler","",""
    except subprocess.TimeoutExpired as e:
        data=e.stdout or b""
        if not data:
            return "Timeout","",""
    except OSError:
        return "Fehler","",""
    samples,dups=parse_ping(data)
    return "%d/%d"%(len(samples),n),statistics.median(samples) if samples else "",dups


def gateway_for(iface,ip):
    gateway=private_ip(local(["/usr/sbin/ipconfig","getoption",iface,"router"]).strip())
    cfg=local(["/sbin/ifconfig",iface])
    need(gateway not in (HOST,ip) and any(a==ip and same_lan(ip,gateway,m.lower())
         for a,m in re.findall(r"\binet\s+([\d.]+)\s+netmask\s+(\S+)",cfg)),
         "Kein separates lokales Gateway")
    return gateway


def arp_sample():
    match=re.search(r"\bat\s+([0-9a-f:]+)\s+on\s",local(["/usr/sbin/arp","-n",HOST]),re.I)
    return match.group(1).lower() if match else None


def ping_only():
    iface,state,ip=route()
    need(ip and state=="active" and iface==wifi_device(),"Pico-Route über das WLAN prüfen.")
    print("Nur Ping und lokaler ARP-Cache ·",iface,"· keine Schlüssel · ca. 25 Sekunden",flush=True)
    before=arp_sample()
    for title in ("Pico","Router"):
        need(route()==(iface,state,ip),"Netzweg geändert. Bitte erneut prüfen.")
        try:
            target=HOST if title=="Pico" else gateway_for(iface,ip)
        except (Fault,ValueError):
            print("Kein separates WLAN-Gateway für den Vergleich verfügbar.")
            continue
        count,ms,dups=ping(ip,target,12)
        if dups=="":
            raise Fault(title+" · "+count)
        label="%.1f ms"%ms if ms!="" else "–"
        print(title,"·",count,"beantwortet ·",dups,"Duplikate · Median der ersten Antworten",label,flush=True)
        if title=="Pico":
            after=arp_sample()
            print("ARP-Eintrag vorher/nachher ·",("gleich" if before==after else "gewechselt")
                  if before and after else "kein Vergleich möglich")
    return 0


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


def scene(index):
    cycle, slot = divmod(index,10)
    ticker = ("panel_ticker",dict(layer=2,x=0,y=11,width=32,ms=90,color="FF7638",
                 text="TEST NEWS +++ PIXELLED RUNDE %03d +++ "%(index+1)))
    if slot in (1,3,6,8):
        count = 5 if slot < 5 else 6
        w = 32 if ((slot in (1,6)) != bool(cycle%2)) else 30
        # Every third cycle add valid JSON whitespace to the narrower frames
        # so the two requests have equal wire length for a given frame count.
        label = "%dx16-%dF"%(w,count)
        if cycle%3==2 and w==30:
            label+="-pad"
        return label, "animation", [("panel_animation",animation(w,count))]
    if slot in (0,2,5,7):
        # Same predecessor for each pair. A failed transfer cannot be mistaken
        # for the other animation just because their frames look alike.
        kind = "stars" if slot < 5 else "snow"
        return kind,"effect",[("panel_effect",dict(effect=kind,ms=16,density=32))]
    if slot==4:
        cond,temp = [("snow",-4),("rain",7),("cloud",12),("sun",21)][cycle%4]
        ticker[1]["text"]="TESTWETTER +++ "+ticker[1]["text"]
        return "Wetter","layers",[("panel_weather",dict(x=6,y=2,celsius=temp,condition=cond)),ticker]
    if cycle%2==0:
        return "Uhr","layers",[
            ("panel_clock",dict(x=6,y=0,time=datetime.now().strftime("%H:%M:%S"))),ticker,
            ("panel_sprite",dict(layer=3,y=6,rows=[".Y.","YYY",".Y."],palette={"Y":"FFDB68"},
                                 dx=1,dy=0,ms=90))]
    return "Orbit","led",[("panel_program",dict(ms=90,ops=[
        ["circle",None,["frame",54,"%",27,"-","abs",2,"+"],[7],[2],[1],[54],[210],[255]],
        ["line",None,[0],[12],[31],[12],[78],[40],[158]],
        ["dot",None,["frame",32,"%"],[14],[254],[95],[55]]]))]


class Test:
    def __init__(self, file):
        self.file=file
        self.writer=csv.DictWriter(file,fieldnames=COLUMNS)
        self.writer.writeheader()
        self.start=clock()
        self.target=ROUNDS
        self.tx={}
        self.snapshot_trace=self.snapshot_length=None
        self.rid=1000  # Fixed-width IDs for request length comparisons.
        self.number=self.good=self.bad=self.missed=self.drops=0
        self.title="Start"
        self.last=None
        self.iface=wifi_device()
        self.signals=[]
        self.verified=False
        self.times=[]
        self.free=[]
        self.groups={}
        self.display=self.key=None
        self.failed_at=None
        self.last_op="Start"
        self.last_report=set()
        self.previous_uptime=None
        self.restarts=self.losses=0
        self.previous_losses=None

    def log(self, event, result, **values):
        interface,link,ip = self.last or ("-","unknown","")
        self.writer.writerow(dict(time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
            elapsed_s=round(clock()-self.start,3),minute=self.number,scene=self.title,event=event,
            interface=interface,link=link,subnet=int(bool(ip)),result=result,**values))
        self.file.flush()

    def say(self, msg):
        print(datetime.now().strftime("%H:%M:%S"),msg,flush=True)

    def network(self):
        net=route()
        iface,link,ip=net
        ok=bool(ip and ip!=HOST and link=="active" and iface==self.iface)
        if net!=self.last:
            self.verified=False
            self.last=net
            self.log("route","OK" if ok else "ROUTE_LOST")
            if not ok:
                self.drops+=1
            self.say("Netzweg %s · %s · Pico-Subnetz %s"%(iface,link,"OK" if ok else "fehlt/geändert"))
        need(ok, "Mac und Pico müssen direkt im selben WLAN-Subnetz sein. Route über "+self.iface+" prüfen.")
        return ip

    def wait(self,deadline):
        # Inspect the Mac locally without keeping the access point busy.
        while True:
            left=deadline-clock()
            if left<=0:
                return
            sleep(min(5,left))
            if deadline-clock()>0.5:
                try:
                    self.network()
                except Fault:
                    pass

    def request(self,event,method=None,params=None,probe=False,timeout=10):
        self.last_op=event
        info={}
        phase="route"
        start=clock()
        result="abgebrochen"
        logging_probe=False
        try:
            ip=self.network()
            if not probe and not self.verified:
                # Check the unauthenticated Pixelled response before sending
                # keys on startup and after a route change. This does not
                # authenticate a server on an untrusted network.
                logging_probe=True
                self.request("pico_probe",probe=True,timeout=4)
                logging_probe=False
                self.last_op=event
                ip=self.network()
                need(self.verified,"WLAN-Wechsel während der Vorprüfung")
            body=b""
            headers=["Host: "+HOST,"Connection: close","Accept: application/json, text/event-stream"]
            if method:
                self.rid+=1
                packet=dict(jsonrpc="2.0",method=method,params=params or {})
                if method!="notifications/initialized":
                    packet["id"]=self.rid
                body=json.dumps(packet,separators=(",",":")).encode()
                if event=="panel_animation" and self.title.endswith("-pad"):
                    body+=b" "*(32*len(params["arguments"]["frames"]))
                headers+=["Content-Type: application/json","Content-Length: "+str(len(body))]
                if method!="initialize":
                    headers.append("MCP-Protocol-Version: "+VERSION)
            if not probe:
                headers.append("Authorization: Bearer "+(self.key if method else self.display))
            info["request_B"]=len(body)
            need(len(body)<=6144,"Anfrage über 6144 Byte")
            req=("POST /mcp" if method else "GET /api/status")+" HTTP/1.1\r\n"
            if event=="diag_report":
                req="GET /api/diagnostics HTTP/1.1\r\n"
            data=(req+"\r\n".join(headers)+"\r\n\r\n").encode()+body
            phase="tcp"
            start=t=clock()
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                if sys.platform=="darwin":
                    # Darwin IP_BOUND_IF. Keep local traffic off the USB uplink.
                    s.setsockopt(socket.IPPROTO_IP,getattr(socket,"IP_BOUND_IF",25),
                                 socket.if_nametoindex(self.iface))
                s.bind((ip,0))
                s.connect((HOST,PORT))
                info["tcp_ms"]=round((clock()-t)*1000,1)
                phase="send"
                t=clock()
                if method:
                    sleep(DELAY)
                s.sendall(data)
                info["send_ms"]=round((clock()-t)*1000,1)
                phase="headers"
                t=clock()
                with http.client.HTTPResponse(s) as resp:
                    resp.begin()
                    realm=resp.getheader("WWW-Authenticate","")
                    info.update(http=resp.status,headers_ms=round((clock()-t)*1000,1))
                    trace=resp.getheader("X-Pixelled-Trace","")
                    if re.fullmatch("[0-9]{1,8}",trace):
                        info["trace"]=int(trace)
                    length=resp.length
                    info["expected_B"]=length if length is not None else "EOF"
                    if event in ("panel_snapshot","diag_snapshot") and resp.status==200:
                        self.snapshot_length=length
                        self.snapshot_trace=info.get("trace")
                        need(length is not None and 0<length<=32768 and self.snapshot_trace,
                             "Snapshot ohne gültige Länge oder Trace-ID")
                    phase="body"
                    t=clock()
                    raw=bytearray()
                    info["received_B"]=0
                    while length is None or len(raw)<length:
                        s.settimeout(max(.05,timeout-(clock()-t)))
                        chunk=resp.read1(4096)
                        if not chunk:
                            break
                        raw.extend(chunk)
                        info["received_B"]=len(raw)
                        need(len(raw)<=32768,"Antwort zu groß")
                        need(clock()-t<=timeout,"Antwortzeit überschritten")
                    info["body_ms"]=round((clock()-t)*1000,1)
                    need(length is None or len(raw)==length,"Antwort unvollständig")
            phase="http"
            expected=401 if probe else (202 if method=="notifications/initialized" else 200)
            need(info["http"]==expected,"HTTP %d"%info["http"])
            if probe:
                need(realm=='Bearer realm="Pixelled"',"Keine Pixelled-Antwort. IP vom Display prüfen.")
                self.verified=True
            obj={}
            if expected==200:
                phase="json"
                obj=json.loads(raw)
                need(isinstance(obj,dict),"JSON-Format")
                if method:
                    phase="rpc"
                    if "error" in obj:
                        code=obj["error"].get("code")
                        raise Fault("RPC %s"%(code if type(code)==int else "?"))
                    need(obj.get("id")==self.rid and obj.get("jsonrpc")=="2.0","RPC-ID")
                    obj=obj["result"]
                    if method=="tools/call":
                        need(not obj.get("isError"),"Werkzeug abgelehnt")
                        text=obj["content"][0]["text"]
                        if params["name"] in ("panel_status","panel_info","panel_snapshot","panel_layers"):
                            phase="content"
                            obj=json.loads(text)
                        else:
                            need(text=="OK","Bestätigung fehlt")
                            obj={}
            if event in ("api","api_start","panel_status","diag_status"):
                phase="status"
                need("free" in obj and "mode" in obj,"Status unvollständig")
                need(type(obj["free"]) in (int,type(None)) and type(obj.get("fps")) in (int,float,type(None)),
                     "Messwerte ungültig")
                need(not obj.get("trial") and not obj.get("maintenance"),"Testslot oder Wartung aktiv")
                if event in ("api_start","api"):
                    wifi=obj.get("wifi") or {}
                    need(wifi.get("mode")=="station","Pico läuft nicht im WLAN-Clientmodus")
                    need(obj.get("studio")=="0.2.1" and obj.get("build") is None,
                         "Bitte Studio 0.2.1 installieren und neu starten")
                    info["pm_none"]="?" if type(wifi.get("pm_none")) is not bool else int(wifi["pm_none"])
                    need(wifi.get("pm_none") is True,"PM_NONE am Pico nicht bestätigt")
                    signal=wifi.get("rssi")
                    info["wifi_mode"]="station"
                    if type(signal)==int and -120<=signal<0:
                        info["rssi_dbm"]=signal
                        if self.number:
                            self.signals.append(signal)
                info.update(mode=obj["mode"] if obj["mode"] in ("animation","effect","layers","led","text",
                    "off","pixels","python","scroll","play","schedule","playlist","transition") else "other",
                    fps=obj.get("fps"),free_B=obj["free"],clients=(obj.get("wifi") or {}).get("clients"),
                    brightness=obj.get("brightness"),limit=obj.get("limit"),device_error=int(bool(obj.get("error"))))
                if self.number and isinstance(obj["free"],int):
                    self.free.append(obj["free"])
            phase="done"
            result="OK"
            return obj
        except Fault as e:
            result=str(e)
            raise
        except Exception as e:
            result=type(e).__name__
            if isinstance(e,OSError) and e.errno:
                result+="(%d)"%e.errno
            raise Fault(phase+" · "+result) from None
        finally:
            ms=round((clock()-start)*1000,1)
            if method and self.number and result=="OK" and not event.startswith("diag"):
                self.times.append(ms)
            if not logging_probe:
                self.log(event,result,phase=phase,total_ms=ms,**info)

    def tool(self,name,args=None,event=None,timeout=10):
        return self.request(event or name,"tools/call",dict(name=name,arguments=args or {}),timeout=timeout)

    def capture(self):
        # The diagnostic GET is excluded from the Pico ring. Do not retry
        # writes or guess a match if a request has fallen out of the ring.
        report=self.request("diag_report",timeout=6)
        need(report.get("schema")==1 and isinstance(report.get("recent"),list),
             "Studio 0.2.1 mit Diagnose benötigt")
        fields=("uptime_s","link_losses","slow_1s","errors","max_loop_ms","min_free_B")
        values=[report.get(k) for k in fields]
        need(all(type(v) is int or v is None for v in values),"Diagnosewerte ungültig")
        low=report.get("min_at") or [0,"","",0]
        post=report.get("ram_min_B",{}).get("post_gc")
        count=report.get("rejected_413")
        need(report.get("mcp_limit_B")==6144 and type(count) is int and
             (post is None or type(post) is int) and type(low) is list and len(low)==4 and
             type(low[3]) is int and low[1] in ("","loop","pre_gc","post_gc","header","body","body_gc",
             "json","tool","result","work","send","report","early_gc","snapshot"),"Diagnose prüfen")
        tx=report.get("snapshot_tx")
        early=report.get("early_gc")
        need(type(early) is int and early>=0 and "snapshot_tx" in report and
             (tx is None or (type(tx) is dict and tx.get("state") in
              ("writing","drained","closed","failed","close_error") and
              all(type(tx.get(k)) is int and 0<=tx[k]<=99999999
                  for k in ("seq","body_B","drained_B","writes")))), "Sendediagnose prüfen")
        mode, effect = report.get("min_mode"), report.get("min_effect")
        frames, cached = report.get("min_frames"), report.get("min_cached")
        need(mode in (None,"off","text","scroll","pixels","animation","effect","python","led",
                      "layers","play","playlist","transition","schedule") and
             effect in (None,"snow","stars","pulse","fly","bounce") and
             (frames is None or type(frames) is int and 2 <= frames <= 24) and
             (cached is None or type(cached) is bool),"RAM-Kontext prüfen")
        self.tx=tx or {}
        self.log("pico","OK",pico_min_mode=mode,pico_min_effect=effect,
                 pico_min_frames=frames,pico_min_cached=cached,pico_early_gc=early,snap_trace=self.tx.get("seq"),
                 snap_body_B=self.tx.get("body_B"),snap_drained_B=self.tx.get("drained_B"),
                 snap_writes=self.tx.get("writes"),snap_state=self.tx.get("state"),pico_min_stage=low[1],pico_min_trace=low[3],pico_post_gc_B=post,pico_413=count,
                 pico_uptime_s=values[0],pico_losses=values[1],pico_slow=values[2],
                 pico_errors=values[3],pico_loop_ms=values[4],pico_min_free_B=values[5])
        if (type(values[0]) is int and self.previous_uptime is not None
                and values[0]<self.previous_uptime):
            self.last_report.clear()
            self.restarts+=1
            self.previous_losses=0
            self.log("uptime","RESTART")
        if type(values[1]) is int:
            if self.previous_losses is not None:
                self.losses+=max(0,values[1]-self.previous_losses)
            self.previous_losses=values[1]
        self.previous_uptime=values[0]
        seen=set()
        for r in report["recent"][-10:]:
            if (not isinstance(r,list) or len(r)!=12 or
                not all(type(r[k]) is int for k in (0,2,3,4,5,6,7,8,9,11))):
                raise Fault("Unerwartete Messreihe")
            identity=(r[0],r[11])
            seen.add(identity)
            if identity in self.last_report:
                continue
            # The intentional unauthenticated preflight receives HTTP 401.
            result="HTTP_401" if r[2]==401 else "ERROR" if r[10] else "OK"
            kind=r[1] if isinstance(r[1],str) and re.fullmatch("[a-z_]{1,30}",r[1]) else "unknown"
            err=r[10] if isinstance(r[10],str) and re.fullmatch("[a-z_]{0,30}",r[10]) else "unknown"
            self.log("pico_trace",result,trace=r[11],http=r[2],pico_kind=kind,pico_error=err,
                     pico_uptime_s=r[0],request_B=r[3],pico_total_ms=r[4],pico_queue_ms=r[5],
                     pico_gc_ms=r[6],pico_read_ms=r[7],pico_work_ms=r[8],pico_write_ms=r[9])

        self.last_report=seen

    def check(self,folder,snapshots=False):
        self.display=read_key(folder/"display.key")
        st=self.request("api_start")
        need(not st.get("trial") and not st.get("maintenance"),"Testslot oder Wartung aktiv")
        self.say("Pico im WLAN · PM_NONE OK · Signal am Pico "+self.signal_label(st))
        cfg=st.get("mcp") or {}
        need(cfg.get("enabled") and not cfg.get("invalid"),"MCP im Expertenmodus prüfen")
        kid=cfg.get("key_id","")
        need(re.fullmatch("[0-9a-f]{16}",kid),"MCP-Schlüssel-ID fehlt")
        self.key=read_key(folder/("mcp-"+kid+".key"))
        need(hashlib.sha256(self.key.encode()).hexdigest()[:16]==kid,"MCP-Schlüssel passt nicht")
        required={"panel_status","panel_info","panel_effect","panel_animation","panel_snapshot"} if snapshots else REQUIRED
        missing=required-set(cfg.get("tools",[]))
        need(not missing,"In Studio unter MCP freigeben: "+", ".join(sorted(missing)))
        init=self.request("initialize","initialize",dict(protocolVersion=VERSION,capabilities={},
                     clientInfo=dict(name="Pixelled-Diagnose",version="1.0")))
        need(init["serverInfo"]["name"]=="pixelled-studio" and init["protocolVersion"]==VERSION,
             "MCP-Version oder Server unerwartet")
        self.request("initialized","notifications/initialized")
        panel=self.tool("panel_info")
        need((panel["width"],panel["height"],panel["channels"])==(32,16,3),"Erwartet 32 × 16 RGB")
        self.tool("panel_status")
        self.capture()
        self.say("Pico-Diagnose OK")
        self.say("Studio %s · Pixelled %s · Slot %s · Helligkeit %s/%s · MCP OK" %
                 tuple(st[k] for k in ("studio","version","slot","brightness","limit")))

    @staticmethod
    def signal_label(st):
        value=(st.get("wifi") or {}).get("rssi")
        return "%d dBm"%value if type(value)==int and -120<=value<0 else "unbekannt"

    def router_ping(self,ip):
        # Optional comparison only with the DHCP gateway of this WLAN.
        # No default route or internet access is required.
        try:
            gateway=gateway_for(self.iface,ip)
        except (Fault,ValueError):
            self.log("diag_router","SKIPPED")
            return "ohne Messung"
        count,ms,dups=ping(ip,gateway)
        self.log("diag_router",count,ping_ms=ms,duplicates=dups)
        return count+" · DUP "+str(dups)

    def snapshot(self,frames,diag=False):
        snap=self.tool("panel_snapshot",event="diag_snapshot" if diag else "panel_snapshot",timeout=4)
        match=next((i+1 for i,f in enumerate(frames) if snap.get("rgb","").lower()==f),0)
        self.log("diag_pixels" if diag else "pixels","OK" if match else "DIFFERENT",frame_match=match)
        return match

    def diagnose(self,frames):
        # No writes or reconnect loops. A later positive reply indicates recovery.
        try:
            ip=self.network()
        except Fault:
            self.log("diag","NO_ROUTE")
            return
        count,ms,dups=ping(ip,HOST)
        self.log("diag_ping",count,ping_ms=ms,duplicates=dups)
        notes=["Pico-Ping "+count+" · DUP "+str(dups)]
        for label,check in [
            ("HTTP",lambda:self.request("diag_http",probe=True,timeout=3)),
            ("MCP",lambda:self.request("diag_mcp","ping",timeout=3)),
            ("Status",lambda:self.tool("panel_status",event="diag_status",timeout=3))]:
            try:
                check()
                notes.append(label+" OK")
            except Fault as e:
                notes.append(label+" "+str(e))
        if frames:
            try:
                notes.append("Bild passt" if self.snapshot(frames,True) else "Bild abweichend")
            except Fault as e:
                notes.append("Bild "+str(e))
        try:
            notes.append("Router-Ping "+self.router_ping(self.network()))
        except Fault:
            self.log("diag_router","NO_ROUTE")
        self.say(" · ".join(notes))

    def run_snapshots(self):
        self.target=120
        self.say("120 Bildabfragen · Anzeige wird ersetzt · keine Flash-Änderungen · Ctrl+C beendet")
        streak=0
        for group in range(12):
            w=30 if group%2==0 else 32
            self.title="%dx16-6F"%w
            self.number=group*10+1
            args=animation(w,6)
            if w==32:
                args["palette"]["A"]="48EB9F"
            frames=expected_frames(args)
            self.tool("panel_effect",dict(effect="snow",ms=16,density=32))
            self.wait(clock()+.5)
            self.tool("panel_animation",args)
            self.wait(clock()+3.5)
            st=self.request("api")
            need(st["mode"]=="animation" and not st.get("error"),"Animation prüfen")
            stats=self.groups.setdefault(self.title,[0,0])
            for j in range(10):
                self.number=group*10+j+1
                self.log("round","START")
                stats[1]+=1
                try:
                    need(self.snapshot(frames),"Bild weicht ab")
                    self.capture()
                    need(self.tx.get("seq")==self.snapshot_trace,"Snapshot-Trace abweichend")
                    need(self.tx["body_B"]==self.tx["drained_B"]==self.snapshot_length
                         and self.tx["state"] in ("closed","drained") and self.tx["writes"]>0,
                         "Snapshot-Sendestatus abweichend")
                    self.good+=1
                    stats[0]+=1
                    streak=0
                    self.log("round","OK")
                except Fault as e:
                    self.bad+=1
                    streak+=1
                    self.log("round",str(e))
                    self.say("Bild %d · %s · %s"%(self.number,self.last_op,e))
                    try:
                        if self.verified and self.last_op!="diag_report":
                            self.capture()
                    except Fault:
                        pass
                    self.diagnose(frames)
                    if streak>=3:
                        raise Fault("Drei aufeinanderfolgende Fehler")
                self.wait(clock()+.30)
            self.say("%3d/120 · %s · bisher %d OK · %d Fehler"%(self.number,self.title,self.good,self.bad))
        return True

    def run(self):
        self.say("180 Minuten · Anzeige wird ersetzt · Abbruch mit Ctrl+C")
        origin=clock()
        for i in range(ROUNDS):
            due=origin+i*STEP
            self.wait(due)
            self.number=i+1
            self.title,mode,tasks=scene(i)
            if clock()-due>=STEP:
                self.missed+=1
                self.log("round","SKIPPED")
                continue
            frames=expected_frames(tasks[0][1]) if mode=="animation" else None
            self.log("round","START",late_ms=round((clock()-due)*1000,1))
            before=len(self.times)
            group=self.groups.setdefault(self.title,[0,0])
            group[1]+=1
            try:
                for name,args in tasks:
                    self.tool(name,args)
                self.wait(clock()+3.5)
                st=self.request("api")
                need(st["mode"]==mode, "Modus weicht ab")
                need(not st.get("error"),"Gerät meldet Fehler")
                if frames:
                    need(self.snapshot(frames),"Bild weicht ab")
                if mode=="layers":
                    layers=self.tool("panel_layers",{"action":"list"}).get("layers")
                    need(layers==[name[6:] for name,_ in tasks]+[None]*(3-len(tasks)),"Ebenen weichen ab")
                self.capture()
                if self.failed_at is not None:
                    self.say("Erste vollständige Runde nach %.1f s seit Fehlererkennung"%(clock()-self.failed_at))
                    self.failed_at=None
                self.good+=1
                group[0]+=1
                self.log("round","OK")
                ram=st.get("free")
                self.say("%3d/180 · %-10s · %s FPS · %s KiB frei · Signal %s · MCP max %.0f ms" %
                         (i+1,self.title,st.get("fps"),round(ram/1024,1) if ram is not None else "?",
                          self.signal_label(st),max(self.times[before:])))
            except Fault as e:
                self.bad+=1
                self.failed_at=self.failed_at or clock()
                self.log("round",str(e))
                self.say("%3d/180 · %s · %s · %s · Test läuft weiter"%(i+1,self.title,self.last_op,e))
                try:
                    if self.last_op!="diag_report" and self.verified:
                        self.capture()
                except Fault:
                    pass
                self.diagnose(frames)
                if str(e) in ("Testslot oder Wartung aktiv","Pico läuft nicht im WLAN-Clientmodus"):
                    raise
        self.wait(origin+ROUNDS*STEP)
        try:
            self.request("api")
            self.capture()
        except Fault as e:
            self.say("Abschlussstatus fehlgeschlagen: "+str(e))
            self.log("end_status","FAILED")
            self.diagnose(None)
            return False
        return True

    def summary(self,state):
        self.log("end",state)
        if self.number==0:
            print(state)
            print("Protokoll:",self.file.name)
            return
        print("\n%s · %d/%d OK · %d fehlerhaft · %d verpasst · Netzweg-Auffälligkeiten %d" %
              (state,self.good,self.target,self.bad,self.missed,self.drops))
        print("Pico · erkannte Neustarts %d · gemeldete WLAN-Abbrüche seit Vorprüfung %d" %
              (self.restarts,self.losses))
        if self.times:
            values=sorted(self.times)
            print("MCP erfolgreich %d · Median %.0f ms · P95 %.0f ms · max. %.0f ms" %
                  (len(values),statistics.median(values),values[math.ceil(.95*len(values))-1],values[-1]))
        if self.free:
            print("Freier RAM min. %.1f KiB"%(min(self.free)/1024))
        if self.signals:
            print("Signal am Pico · min. %d · Median %.1f · max. %d dBm"%
                  (min(self.signals),statistics.median(self.signals),max(self.signals)))
        for name,(ok,n) in sorted(self.groups.items()):
            print("  %-12s %d/%d OK"%(name,ok,n))
        print("Protokoll:",self.file.name)


def main():
    global HOST
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip",nargs="?",help="Aktuelle private IPv4-Adresse vom Panel")
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--ping",action="store_true",help="Nur Ping-Vergleich ohne Zugangsdaten")
    modes.add_argument("--snapshots",action="store_true",help="120 Bildabfragen mit 30 und 32 Spalten, ersetzt die Anzeige")
    modes.add_argument("--check",action="store_true",help="Nur Verbindung prüfen, keine Anzeige ändern")
    args=parser.parse_args()
    if sys.platform!="darwin":
        print("Dieses Programm ist für macOS vorgesehen.")
        return 2
    try:
        HOST=private_ip(args.ip or input("WLAN-IP vom Pico-Display eingeben: "))
        if args.ping:
            return ping_only()
    except Fault as e:
        print(e)
        return 2
    except (EOFError,KeyboardInterrupt):
        return 130
    prefix="Pixelled-0.2.1-Snapshots-" if args.snapshots else "Pixelled-0.2.1-Check-" if args.check else "Pixelled-0.2.1-3h-"
    path=Path(__file__).resolve().with_name(datetime.now().strftime(prefix+"%Y%m%d-%H%M%S-%f.csv"))
    print("Protokoll:",path,flush=True)
    with path.open("x",encoding="utf-8",newline="") as file:
        try:
            test=Test(file)
        except Fault as e:
            print(e)
            return 2
        state="Vorprüfung fehlgeschlagen"
        try:
            test.check(Path.cwd(),args.snapshots)
            if args.check:
                state="Vorprüfung OK"
                return 0
            state="Test unterbrochen"
            end_ok=test.run_snapshots() if args.snapshots else test.run()
            state="Beendet" if end_ok else "Beendet ohne Abschlussstatus"
            return int(bool(test.bad or test.missed or test.drops or test.restarts or test.losses or not end_ok))
        except KeyboardInterrupt:
            state="Manuell beendet"
            return 130
        except Fault as e:
            print(test.last_op,"·",e)
            if test.number==0:
                print("Pico-IP, WLAN, Ordner Privat und MCP-Freigaben prüfen. Keine Anzeige geändert.")
            return 2
        except Exception as e:
            print("Lokaler Fehler bei",test.last_op,type(e).__name__)
            return 2
        finally:
            test.summary(state)


if __name__=="__main__":
    sys.exit(main())
