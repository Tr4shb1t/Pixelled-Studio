"""Restart control on an isolated origin. Never contacts a physical panel."""
import os
from playwright.sync_api import sync_playwright
from browser_live import html, mock

script = mock + """
const standard = window.fetch;
window.tryCount=0;
window.pollCount=0;
window.ready=true;
window.fetch=async (path,options)=>{
 if(path==='/admin/restart'){
  if(options.method!=='POST'||options.headers['X-Studio']!=='1'||options.body!=='')throw Error('restart request');
  tryCount++;
  ready=false;
  return {ok:true,json:async()=>({restarting:true})}
 }
 if(!ready){
  pollCount++;
  if(pollCount===1)throw Error('restarting');
  if(pollCount===2)return {ok:true,json:async()=>({restarting:true})};
  ready=true
 }
 const result=await standard(path,options);
 const read=result.json;
 result.json=async()=>({...await read(), can_restart:true, uptime_s:4, trial:false});
 return result
}
"""

def simulate(browser,expert,width):
    p=browser.new_page(viewport={"width":width,"height":920})
    p.set_default_timeout(6000)
    errors=[]
    p.on("pageerror",lambda e: errors.append(str(e)))
    doc=html.replace('data-admin="0"', 'data-admin="1"', 1) if expert else html
    p.route("http://studio.test/",lambda r:r.fulfill(body=doc,content_type="text/html"))
    p.add_init_script(script)
    p.goto("http://studio.test/")
    if not expert:
        p.evaluate("token='dummy'; request('/api/status')")
    p.wait_for_function("connected && !busy")
    button=p.locator("#restart")
    assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
    if not expert:
        assert button.is_hidden()
        p.evaluate("$('restart').onclick()")
        assert p.evaluate("!tryCount")
    else:
        assert button.is_visible() and button.is_enabled()
        p.evaluate("radioStatus({})")
        assert button.is_hidden()
        for state in ("can_restart:false","can_restart:true,trial:true","can_restart:true,maintenance:true"):
            p.evaluate("radioStatus({"+state+"})")
            assert button.is_disabled()
        p.evaluate("radioStatus({can_restart:true})")
        prompts=[]
        def prompt(dialog):
            prompts.append(dialog.message)
            if len(prompts)==1:
                dialog.dismiss()
            else:
                dialog.accept()
        p.on("dialog",prompt)
        button.click()
        assert p.evaluate("!tryCount && !waiting")
        button.click()
        p.wait_for_function("waiting && !connected && !busy")
        assert len(prompts)==2 and "Diagnose" in prompts[1]
        assert button.is_disabled() and p.locator("#maintenance").is_disabled()
        p.evaluate("$('restart').onclick()")
        p.evaluate("request('/admin/restart','')")
        assert p.evaluate("tryCount===1")
        # Only status is retried while the panel is unavailable.
        p.wait_for_function("connected && !waiting && !busy && pollCount>=3",timeout=12500)
        assert button.is_enabled() and p.evaluate("tryCount===1")
        assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
    assert not errors,errors
    print("Restart OK",width,"expert" if expert else "direct")
    p.close()

if __name__=="__main__":
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        simulate(browser,False,390)
        simulate(browser,True,1270)
        simulate(browser,True,390)
        browser.close()
