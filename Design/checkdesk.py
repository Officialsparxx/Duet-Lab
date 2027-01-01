"""Local functional tests. No browser profile or live FL session is involved."""
from deposit import DESK,QA
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys

def check(file,full=False,all_audio=False,player_only=False):
    issues=[]
    with sync_playwright()as lib:
        browser=lib.chromium.launch(headless=True)
        ctx=browser.new_context(viewport={'width':1390,'height':907},accept_downloads=True)
        page=ctx.new_page()
        page.on('pageerror',lambda err:issues.append(str(err)))
        page.on('requestfailed',lambda req:issues.append((req.url,req.failure)))
        page.on('console',lambda msg: issues.append(msg.text[:240]) if msg.type=='error' else None)
        page.goto(file.as_uri(),wait_until='load',timeout=70000)
        page.set_default_timeout(16000)
        try:
            page.wait_for_function('activeWave && activeWave.buffer.length>0')
            page.screenshot(path=QA/'browser.png')
            assert page.locator('.entry').count()==36
            assert page.locator('#title').text_content()=='Low Tide'
            if player_only:
                assert page.locator('#root, #wav, #preset').count()==0
            elif full:
                href=Path.from_uri(page.locator('#root').evaluate('el=>el.href'))
                assert href.is_file() and href.parent.parent==DESK/'C keys'
                assert 'Low Tide - C MIDI ' in href.name
            page.click('#play')
            page.wait_for_function("currentNode&&ctx.state==='running'&&ctx.currentTime-currentNode.since>.025")
            page.click('#pin')
            page.keyboard.press('ArrowDown')
            page.wait_for_function("currentNode&&chosen.title==='Slushy'&&model.id===chosen.id")
            page.keyboard.press('f')
            assert page.locator('#likedCount').text_content()=='1'
            page.keyboard.press('a')
            page.wait_for_function('currentNode&&model.id===pinned.id')
            page.keyboard.press('b')
            page.wait_for_function('currentNode&&model.id===chosen.id')
            page.click('[data-mode="wheel"]')
            page.wait_for_function("currentNode&&model.mode==='wheel'")
            page.click('#match')
            page.click('#play')
            page.click('[data-tab="all"]')
            assert page.locator('.entry').count()==987
            page.fill('#query','abandoned pool')
            assert page.locator('.entry').count()==1
            page.click('.entry .go')
            page.wait_for_function("activeWave&&chosen.title==='Abandoned Pool'")
            assert page.locator('#input option').count()==2
            if full or player_only:
                page.select_option('#input','1')
                page.wait_for_function("currentNode && stage==='raw' && parts(model).row.title==='Wet Cement'")
                page.click('[data-stage="rack"]')
                page.wait_for_function("currentNode && stage==='rack' && parts(model).row.title==='Wet Cement'")
                if not player_only:
                    assert page.locator('#root').is_hidden()
                    href=Path.from_uri(page.locator('#wav').evaluate('el=>el.href'))
                    assert href==DESK/'Studio/Matched/Rack/Wet Cement.wav' and href.is_file()
                page.click('[data-stage="synth"]')
                page.wait_for_function("currentNode && stage==='synth'")
                page.click('[data-tab="rack"]')
                assert page.locator('.entry').count()==99
                page.click('.entry:nth-child(3) .go')
                page.wait_for_function("currentNode&&stage==='rack'&&chosen.isRack")
                page.click('[data-stage="raw"]')
                page.wait_for_function("currentNode&&stage==='raw'")
                page.screenshot(path=QA/'browser-rack.png')
                page.click('#related button:first-child')
                page.wait_for_function("currentNode && stage==='synth' && !chosen.isRack")
            page.click('[data-tab="all"]')
            page.select_option('#family','Cycles')
            assert page.locator('.entry').count()==9
            page.click('.entry:first-child .go')
            page.click('[data-mode="repeat"]')
            page.wait_for_function("currentNode && model.mode==='repeat'")
            page.click('#star')
            with page.expect_download()as dl:page.click('#export')
            body=dl.value.path().read_text(encoding='utf8')
            assert 'Slushy' in body and 'Cycles' in body
            page.click('#star')
            page.set_input_files('#files',{'name':'picks.txt','mimeType':'text/plain','buffer':body.encode('utf-8')})
            page.wait_for_function("tab==='faves' && results.length===2")
            page.keyboard.press('Escape')
            page.reload()
            page.wait_for_function('activeWave && favorites.size===2')
            page.click('#help')
            assert page.locator('#guide').is_visible()
            page.keyboard.press('Escape')
            page.click('#pin')
            for w,h in [(1280,720),(1030,707),(390,844)]:
                page.set_viewport_size({'width':w,'height':h})
                page.wait_for_timeout(180)
                assert page.evaluate("document.body.scrollWidth<=innerWidth && el('deck').scrollWidth<=el('deck').clientWidth+1"),w
                page.screenshot(path=QA/('browser-%s.png'%w),full_page=True)
            if all_audio:
                page.set_default_timeout(400000)
                for start in range(0,1086,60):
                    n=page.evaluate("""async start=>{let n=0; for(const c of all.slice(start,start+60)){
                      for(const k of c.isRack?['raw','rack']:Object.keys(c.notes)){
                        const wave=await getBuffer(c,k);
                        if(!wave || !wave.buffer || wave.buffer.length<1000 || !Number.isFinite(wave.peak) || wave.peak<.0001)throw Error(c.title+' '+k);
                        n++
                      }
                    }return n}""",start)
                    print('Decoded group',start,n,flush=True)
            assert not issues,issues
            print('PASS',file.name,'starred presets, keyboard, comparison, filters, download, import, persistence and layouts',flush=True)
        finally:
            print('Page',page.locator('#status').text_content(),'errors',issues[:4])
            browser.close()

if __name__=='__main__':
    test='--mock'in sys.argv
    check(QA/'mock.html' if test else DESK/'Play Wildcards.html',not test,'--audio'in sys.argv,
          player_only='--player-only' in sys.argv)
