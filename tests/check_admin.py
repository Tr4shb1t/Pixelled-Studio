"""Exercise studio.py against a disposable MicroPython loopback instance only."""
from pathlib import Path
import os
import sys
import tempfile
import threading
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import studio


def check():
    panel = studio.Panel("127.0.0.1",os.environ["PL_TEST_TOKEN"],os.environ["PL_TEST_ADMIN"],18808)
    with tempfile.TemporaryDirectory() as d, studio.HTTPServer(("127.0.0.1",0),studio.Handler) as server:
        server.panel=panel
        studio.PRIVATE=Path(d)
        studio.HOST="127.0.0.1:"+str(server.server_port)
        origin="http://"+studio.HOST
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            with httpx.Client(base_url=origin,headers={"X-Studio":"1","Origin":origin},trust_env=False) as c:
                assert 'data-admin="1"' in c.get("/").text
                assert c.get("http://127.0.0.1:18808/").content==(studio.ROOT/"web/studio.html").read_bytes()
                assert c.post("/local/mcp-key",headers={"Origin":"http://example.org"}).status_code==403
                assert c.get("/local/mcp-key").status_code==404
                initial=c.get("/api/status").json()
                assert initial["mcp_url"]=="http://127.0.0.1/mcp"
                data={"enabled":True,"tools":["panel_status"],"rotate":True}
                result=c.post("/admin/mcp",json=data).json()
                assert result["mcp"]["enabled"]
                assert c.post("/local/mcp-test").json()["names"]==["panel_status"]
                key=c.post("/local/mcp-key").json()["token"]
                assert len(key)==64 and key not in c.get("/api/status").text
                res=panel.rpc(key,1,"tools/call",{"name":"panel_status","arguments":{}})
                assert not res["isError"]
                assert initial["mode"]==c.get("/api/status").json()["mode"]
                data.update(enabled=False,rotate=False)
                assert not c.post("/admin/mcp",json=data).json()["mcp"]["enabled"]
                assert c.post("/local/mcp-key").status_code==400
        finally:
            server.shutdown()
            t.join()
        print("OK: compressed UI, admin page, origin check, MCP configuration, key, self-test and status")


if __name__=="__main__":
    check()
