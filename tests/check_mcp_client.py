"""Run against tests/loopback.py in a disposable directory, never a real Pico."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import sys
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import mcp_local
from studio import Panel


async def run(private):
    panel = Panel("127.0.0.1",os.environ["PL_TEST_TOKEN"],os.environ["PL_TEST_ADMIN"],18808)
    names = ["panel_status","panel_text","panel_art","panel_brightness","panel_off","panel_animation","panel_effect","panel_stop","panel_speed"]
    def configure(tools,rotate=False,enabled=True):
        return mcp_local.apply(panel,private,json.dumps({"enabled":enabled,"tools":tools,"rotate":rotate}))
    print("Start",panel.request("/api/status"))
    assert configure(names,True)["mcp"]["enabled"]
    key = mcp_local.access(panel,private)
    print("Self test",mcp_local.test(panel,private))
    url = "http://127.0.0.1:18808/mcp"
    headers = {"Authorization":"Bearer "+key}
    async with httpx.AsyncClient(headers=headers,trust_env=False,timeout=10) as client:
        async with streamable_http_client(url,http_client=client) as (r,w,_):
            async with ClientSession(r,w) as session:
                print("Init",(await session.initialize()).protocolVersion)
                assert [t.name for t in (await session.list_tools()).tools]==names
                for name,args in [("panel_status",{}),("panel_text",{"text":"Grüße aus Strata!"}),
                                  ("panel_art",{"palette":{"R":"ff3045"},"rows":[".R.R.","RRRRR",".RRR.","..R.."]}),
                                  ("panel_brightness",{"brightness":7}),
                                  ("panel_animation",{"frames":[["R.."],[".R."],["..R"]],"palette":{"R":"ff7722"}}),
                                  ("panel_stop",{}),("panel_speed",{"ms":90}),("panel_stop",{"resume":True}),
                                  *(("panel_effect",{"effect":k}) for k in ("snow","stars","pulse","fly","bounce")),
                                  ("panel_effect",{"effect":"fly","rows":["GGG",".G."],"palette":{"G":"30ff50"}}),
                                  ("panel_status",{}),("panel_off",{})]:
                    result=await session.call_tool(name,args)
                    print(name,result.content[0].text)
                    assert not result.isError
                assert (await session.call_tool("panel_brightness",{"brightness":222})).isError
                configure(["panel_status"])
                assert len((await session.list_tools()).tools)==1
    configure(names,True)
    with httpx.Client(trust_env=False) as c:
        assert c.get(url,headers=headers).status_code==401
        key=mcp_local.access(panel,private)
        headers["Authorization"]="Bearer "+key
        assert c.get(url,headers=headers).status_code==405
        assert c.get(url,headers=dict(headers,Origin="https://example.org")).status_code==403
        configure(names,False,False)
        assert c.get(url,headers=headers).status_code==404
    print("All checks passed. MCP disabled.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(run(Path(d)))
