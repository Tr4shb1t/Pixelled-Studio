"""Build the standalone offline setup file. Requires Pixelled 1.2.0 and mpy-cross 1.29.0."""
import argparse
import hashlib
import base64
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parent
versions=json.loads((root/"versions.json").read_text())
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--mpy-cross",default="mpy-cross")
parser.add_argument("--pixelled",type=Path,required=True)
parser.add_argument("--out",type=Path,default=Path("Pixelled-Studio-Setup-"+versions["setup"]+("-"+versions["build"] if versions.get("build") else "")+".html"))
parser.add_argument("--catalog",action="store_true",help="Stage public packages and register a tested version pair")
args=parser.parse_args()
if args.catalog and versions.get("build"):
    sys.exit("Release candidates cannot be added to the stable catalogue")
sys.path.insert(0,str(args.pixelled.resolve()))
from pixelled import fonts, __version__
if __version__!=versions["pixelled"]:
    sys.exit("Wrong Pixelled version")
if "v"+versions["micropython"] not in subprocess.check_output([args.mpy_cross,"--version"],text=True):
    sys.exit("Wrong mpy-cross version")
def read(path):
    return (root/path).read_text(encoding="utf-8")
for path in ("web/template.html","pico/main.py","pico/plmcp.py","pico/plapp.py","mcp_local.py"):
    if versions["studio"] not in read(path):
        sys.exit("Please update Studio version in "+path)
html=read("web/template.html")
for name in "diagnostics.html diagnostics.css diagnostics.js editor.html mcp.html editor.js mcp.js extras.css animation.html animation.js animation.css led.js login.js password.js".split():
    marker="@@"+name.upper().replace(".","_")+"@@"
    assert html.count(marker)==1
    html=html.replace(marker,read(("vendor/" if name=="password.js" else "web/")+name))
html=html.replace("@@WASM@@",base64.b64encode((root/"vendor/display.wasm").read_bytes()).decode())
data={}
for f in ("classic","mini"):
    data[f]={}
    for c in fonts._KEYS:
        w,h,b=fonts.glyph(c,f)
        data[f][c]=[w,*b]
html=html.replace("@@FONTS@@",json.dumps(data,ensure_ascii=False,separators=(",",":")))
html=html.replace("@@EXAMPLE@@",read("examples/orbit.py").strip())
html+="\n<!--\n"+read("THIRD_PARTY_LICENSE.txt")+"\n"+read("vendor/noble-LICENSE.txt")+"\n"+read("vendor/mbedtls-LICENSE.txt")+"\n-->\n"
demo=html
for key,value in dict(W=32,H=16,PIN=0,LED="RGB",SALT="",ACCESS="key").items():
    demo=demo.replace("@@"+key+"@@",str(value))
assert "@@" not in demo
(root/"web/studio.html").write_bytes(demo.encode())
(root/"pico/studio.gz").write_bytes(gzip.compress(demo.encode(),mtime=0))
assets={}
def add(name,data):
    assets[name]=base64.b64encode(data).decode("ascii")
add("Privat/web/studio.html",html.encode())
for name in ["studio.py","mcp_local.py","test_pico.py","MCP.de.md","MCP.md"]:
    add("Privat/"+name,(root/name).read_bytes())
add("Privat/test_mcp_3h.py",(root/"tools/test_mcp_3h_diagnose.py").read_bytes())
add("Privat/test_mcp_gross.py",(root/"tools/test_mcp_gross.py").read_bytes())
add("Privat/Farbtempo.py",(root/"examples/color_timing.py").read_bytes())
add("Privat/Farbkontrolle.py",(root/"examples/color_check.py").read_bytes())
add("Privat/Diagnose.md",(root/"docs/diagnostics-test.md").read_bytes())
add("Pico/main.py",(root/"pico/main.py").read_bytes())
add("LICENSE-MbedTLS.txt",(root/"vendor/mbedtls-LICENSE.txt").read_bytes())
add("LICENSE-noble.txt",(root/"vendor/noble-LICENSE.txt").read_bytes())
add("LICENSE-Pixelled.txt",(args.pixelled/"LICENSE").read_bytes())
for name in "__init__ _fast _native _ops _output _pio core fonts graphics matrix stripe".split():
    path=args.pixelled/"pico_w_mpy"/"pixelled"/(name+".mpy")
    add("Pico/pixelled/"+path.name,path.read_bytes())
with tempfile.TemporaryDirectory() as tmp:
    for src in sorted((root/"pico").glob("pl*.py")):
        assert src.name!="plsettings.py"
        obj=Path(tmp)/(src.stem+".mpy")
        arch=["-march=armv6m"] if src.stem=="plcolor" else []
        subprocess.run([args.mpy_cross,*arch,"-s",src.name,"-o",str(obj),str(src)],check=True)
        add("Pico/studio/"+obj.name,obj.read_bytes())
def catalogue(folder):
    folder.mkdir(exist_ok=True,parents=True)
    packages={}
    index=folder/"stable.json"
    stable=root/"updates"/"stable.json"
    previous=json.loads(stable.read_bytes())["releases"] if stable.exists() else []
    entry={k:v for k,v in versions.items() if k!="setup"}
    for kind in ("studio","pixelled"):
        files={k:v for k,v in assets.items() if (k.startswith("Pico/pixelled/") or k=="LICENSE-Pixelled.txt")== (kind=="pixelled")}
        data=json.dumps(dict(kind=kind,version=versions[kind],files=files),sort_keys=True,separators=(",",":")).encode()
        digest=hashlib.sha256(data).hexdigest()
        if len(data)>900000:
            sys.exit("Oversized catalogue package")
        packages[digest]=data
        entry[kind+"Hash"]=digest
    for old in previous:
        for kind in ("studio","pixelled"):
            if old[kind]==entry[kind] and old[kind+"Hash"]!=entry[kind+"Hash"]:
                sys.exit("Published package changed. Increment "+kind+" version.")
    releases=[entry]+[e for e in previous if e!=entry]
    for digest, data in packages.items():
        (folder/(digest+".json")).write_bytes(data)
    index.write_text(json.dumps(dict(schema=1,setup=versions["setup"],releases=releases),indent=2)+"\n")
# Keep test builds separate from the published compatibility list.
catalogue(root/"dist/updates")
if args.catalog:
    catalogue(root/"updates")
logic="\n".join(read("setup/"+f+".js") for f in ("archive","wizard","hotspot","updates","package"))
logic="/*\n"+read("vendor/qr-LICENSE.txt")+"\n*/\n"+read("vendor/qr.js")+"\n"+logic
result=read("setup/index.html").replace("@@LOGIC@@",logic).replace("@@CSS@@",read("setup/style.css")).replace("@@ASSETS@@",json.dumps(assets,separators=(",",":")))
result=result.replace("@@STUDIO_LICENSE@@",json.dumps(read("LICENSE")))
result=result.replace("@@VERSIONS@@",json.dumps(versions,separators=(",",":")))
assert result.count("</script>")==1
args.out.write_text(result,encoding="utf-8")
print(args.out, args.out.stat().st_size,"bytes")
