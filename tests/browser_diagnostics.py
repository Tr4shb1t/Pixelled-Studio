"""Offline diagnostic UI on both access paths. Run after build.py."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser_live import html, mock

report=dict(schema=1,uptime_s=120,wifi=dict(mode="station",rssi=-56,pm_none=True),ready=True,
            min_mode="animation",min_frames=8,min_cached=True,min_effect=None,
            link_losses=1,free_B=52400,min_free_B=51800,max_loop_ms=570,
            snapshot_tx=dict(seq=5,body_B=3216,drained_B=3216,writes=1,state="closed"),early_gc=3,
            mcp_limit_B=6144,ram_min_B={"post_gc":51800},min_at=[2,"post_gc","http",1],
            rejected_413=1,last_413=dict(at_s=60,seq=8,body_B=6145,received_B=6145,drain="ok"),
            last_fault=dict(at_s=62,seq=9,kind="mcp",phase="read",error="short_body",received_B=12,body_B=312),
            requests=12,errors=1,slow_1s=1,peak_clients_http=2,
            recent=[[i*10,"panel_animation",200,3554,112,3,7,82,18,2,"",i] for i in range(1,11)],
            events=[[120,"link_up",0],[119,"loop_gap",570],[118,"clients",2]])
report["worst"]=[5,"panel_snapshot",200,283,1500,800,8,90,65,537,"",1]
script=mock.replace("return {studio:", "return {uptime_s:120,wifi:{mode:'station',rssi:-56},studio:")+"""
const previous=window.fetch;
window.reportCalls=0;
window.fetch=async (path,options)=>{
 if(path!='/api/diagnostics')return previous(path,options);
 window.reportCalls++;
 if(!options.headers['X-Studio']||(!document.documentElement.dataset.admin.endsWith('1')&&options.headers.Authorization!=='Bearer dummy'))throw Error();
 if(window.reportCalls===2)throw Error('offline');
 return {ok:true,json:async()=>(REPORT)}
};
""".replace("REPORT",json.dumps(report))
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for expert,width in [(False,390),(True,1270)]:
        page=browser.new_page(viewport={"width":width,"height":920})
        page.set_default_timeout(4000)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        doc=html.replace('data-admin="0"', 'data-admin="1"', 1) if expert else html
        page.route("http://studio.test/",lambda r:r.fulfill(body=doc,content_type="text/html"))
        page.add_init_script(script)
        page.goto("http://studio.test/")
        if not expert:
            page.evaluate("token='dummy'; request('/api/status')")
        page.wait_for_function("connected && !busy")
        assert page.evaluate("reportCalls===0")
        assert "-56 dBm" in page.inner_text("#diagSummary")
        page.click("#diag summary")
        page.wait_for_selector("#diagBody")
        assert "Energiesparen aus" in page.inner_text("#diagSummary")
        assert page.locator("#diagRows tr").count()==10
        assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
        assert all(v in page.inner_text("#diagLimits") for v in ("animation · 8 Bilder · RGB-Cache aktiv","3216 / 3216 B","lokal geschlossen","6144 B","6145 / 6145 B","vollständig verworfen","nach GC 51800 B","12 / 312 B"))
        assert "1500 ms" in page.inner_text("#diagWorst")
        with page.expect_download() as e:
            page.click("#diagExport")
        assert json.loads(Path(e.value.path()).read_bytes())==report
        page.click("#diagRefresh")
        page.wait_for_selector("#diagNote.problem")
        assert page.evaluate("reportCalls===2 && !busy && connected && !!diagData")
        page.click("#diagRefresh")
        page.wait_for_function("reportCalls===3 && !busy")
        assert not errors,errors
        print("Diagnostics and JSON export OK",width,"expert" if expert else "direct")
        page.close()
    browser.close()
