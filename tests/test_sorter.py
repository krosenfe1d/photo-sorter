"""End-to-end tests for photo-sorter.html.

Serves the page on localhost, replaces the folder picker with a folder in the browser's
private file system (OPFS) holding six generated PNGs, and drives it with headless Chromium.

    pip install playwright && playwright install chromium
    python tests/test_sorter.py
"""
import asyncio, functools, http.server, os, socketserver, sys, threading
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
handler = functools.partial(Quiet, directory=ROOT)
server = socketserver.TCPServer(('localhost', 0), handler)
PORT = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

# Six PNGs of different widths (so sizes identify them), the picker mocked, confirm() always OK (its text kept in `asked`).
SETUP = """
async () => {
  const root = await navigator.storage.getDirectory();
  for await (const [n] of root.entries()) await root.removeEntry(n, {recursive:true});
  const d = await root.getDirectoryHandle('pp-photos', {create:true});
  const c = document.createElement('canvas'); c.width=60; c.height=40; const x=c.getContext('2d');
  for (let i=1;i<=6;i++){ x.fillStyle=`hsl(${i*50},70%,50%)`; c.width=10*i; x.fillStyle=`hsl(${i*50},70%,50%)`; x.fillRect(0,0,10*i,40);
    const b = await new Promise(r=>c.toBlob(r,'image/png'));
    const f = await d.getFileHandle(`pp-photo-0${i}.png`,{create:true}); const w=await f.createWritable(); await w.write(b); await w.close(); }
  window.showDirectoryPicker = async () => d;
  window.confirm = m => (window.asked = m, true);
}"""
# Folder contents as "name:size" (and "deleted/[...]" for the subfolder).
LIST = """async () => { const d = await (await navigator.storage.getDirectory()).getDirectoryHandle('pp-photos');
 const out=[]; for await (const [n,h] of d.entries()) { if (h.kind==='file') { const f=await h.getFile(); out.push(n+':'+f.size);} else { const s=[]; for await (const [m] of h.entries()) s.push(m); out.push(n+'/['+s.join(',')+']'); } } return out.sort(); }"""

ok=[]
def check(name, got, want): ok.append(got==want); print(('PASS ' if got==want else 'FAIL ')+name, '' if got==want else f'got {got!r} want {want!r}')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(f'http://localhost:{PORT}/photo-sorter.html'); await pg.evaluate(SETUP)
        await pg.click('#open'); await pg.wait_for_timeout(300)
        c=pg.locator('.card'); L=lambda: pg.evaluate("[...document.querySelectorAll('.card div')].map(d=>d.textContent.match(/\\d\\d/)[0])")   # first 2-digit number in each name
        S=lambda: pg.evaluate("[...document.querySelectorAll('.card')].map((c,i)=>c.classList.contains('selected')?i+1:0).filter(Boolean)")
        F=lambda: pg.evaluate(LIST)
        # What a drag out to another app carries ("type:name"), and what card i's image reads as (size in bytes).
        D=lambda i: pg.evaluate("i=>{const dt=new DataTransfer(); document.querySelectorAll('.card')[i].dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:dt})); return dt.getData('DownloadURL').split(':').slice(0,2).join(':')}", i)
        R=lambda i: pg.evaluate("async i=>(await fetch(document.querySelectorAll('.card')[i].url).then(r=>r.blob()).catch(e=>e)).size", i)
        start=await F()
        check('Name box empty on open', await pg.input_value('#newname'), '')
        check('empty box (keep names) enables rename', await pg.is_enabled('#rename'), True)
        check('drag out carries file name', await D(2), 'application/octet-stream:pp-photo-03.png')
        await c.nth(0).click(); await c.nth(2).click(); check('plain click', await S(), [3])
        await c.nth(4).click(modifiers=['Meta']); check('cmd-click', await S(), [3,5])
        await c.nth(1).click(); await c.nth(3).click(modifiers=['Shift']); check('shift-click', await S(), [2,3,4])
        check('delete on with selection', await pg.is_enabled('#del'), True)
        await pg.keyboard.press('Escape'); check('esc clears', await S(), []); check('delete off after Esc', await pg.is_enabled('#del'), False)
        await c.nth(5).drag_to(c.nth(2), target_position={'x':10,'y':40}); await pg.wait_for_timeout(100); check('drop left side', await L(), ['01','02','06','03','04','05'])
        await c.nth(0).drag_to(c.nth(3), target_position={'x':190,'y':40}); await pg.wait_for_timeout(100); check('drop right side', await L(), ['02','06','03','01','04','05'])
        check('files untouched by reorder', await F(), start)
        await pg.keyboard.press('Control+z'); await pg.wait_for_timeout(100); check('undo reorder', await L(), ['01','02','06','03','04','05'])
        await c.nth(1).click(); await pg.keyboard.press('Delete'); await pg.wait_for_timeout(300)
        check('delete', await L(), ['01','06','03','04','05']); check('deleted folder', (await F())[0], 'deleted/[pp-photo-02.png]')
        await pg.click('#rename'); await pg.wait_for_timeout(300)
        check('renumber', await L(), ['01','02','03','04','05'])
        check('rename preview lists old → new', (await pg.evaluate('asked')).split('\n')[:4], ['Rename 5 photo(s)?','','pp-photo-01.png  →  01-pp-photo-01.png','pp-photo-06.png  →  02-pp-photo-06.png'])
        check('rename off when names match', await pg.is_enabled('#rename'), False)
        check('renumbered files', [f.split(':')[1] for f in await F() if not f.startswith('deleted')], ['134','206','171','190','211'])
        check('drag out after renumber', await D(1), 'application/octet-stream:02-pp-photo-06.png')
        check('image reads after renumber', await R(1), 206)
        await c.nth(1).dblclick(); check('viewer after renumber', await pg.evaluate("(i=>i.decode().then(()=>i.naturalWidth,()=>0))(document.querySelector('#viewer img'))"), 60); await pg.keyboard.press('Escape')
        await pg.click('#undo'); await pg.wait_for_timeout(300); check('undo renumber', await L(), ['01','06','03','04','05'])
        await pg.click('#undo'); await pg.wait_for_timeout(300); check('undo delete', await L(), ['01','02','06','03','04','05'])
        await pg.click('#undo'); await pg.wait_for_timeout(300); check('undo reorder', await L(), ['01','02','03','04','05','06'])
        check('files restored', [x for x in await F() if not x.startswith('deleted')], start)
        check('undo disabled', await pg.is_enabled('#undo'), False)
        await pg.fill('#newname','a/b'); check('bad name blocked', await pg.is_enabled('#rename'), False)
        await pg.fill('#newname','x'); check('typed name enables rename', await pg.is_enabled('#rename'), True)
        await c.nth(2).dblclick(); check('viewer opens', await pg.is_visible('#viewer'), True)
        await pg.keyboard.press('ArrowRight'); check('viewer flips', await pg.inner_text('#viewer span'), '4 of 6 · pp-photo-04.png')
        await pg.keyboard.press('Escape'); check('viewer Esc', await pg.is_visible('#viewer'), False)
        await c.nth(0).dblclick(); await pg.mouse.click(5,5); check('viewer click closes', await pg.is_visible('#viewer'), False)
        await c.nth(0).click(); await pg.click('#help-btn'); check('help opens', await pg.is_visible('#help'), True)
        await pg.keyboard.press('Escape'); check('help closes', await pg.is_visible('#help'), False)
        check('Esc closing help keeps selection', await S(), [1])
        await pg.evaluate("""async()=>{const d=await (await navigator.storage.getDirectory()).getDirectoryHandle('pp-photos'); await d.removeEntry('pp-photo-03.png');}""")
        await pg.click('#refresh'); await pg.wait_for_timeout(300); check('refresh', await L(), ['01','02','04','05','06'])
        check('name kept on refresh', await pg.input_value('#newname'), 'x')
        await pg.fill('#size','400'); w=await pg.evaluate("document.querySelector('.card').offsetWidth"); check('size slider', w>=400, True)
        nums=await pg.evaluate("[...document.querySelectorAll('.card')].map(d=>getComputedStyle(d,'::before').content)")
        check('numbers follow order (CSS counter)', nums[:3], ['counter(n)']*3)
        await c.nth(4).drag_to(c.nth(0), target_position={'x':10,'y':40}); await pg.wait_for_timeout(100)
        await c.nth(1).dblclick(); check('viewer number after move', await pg.inner_text('#viewer span'), '2 of 5 · pp-photo-01.png')
        await pg.keyboard.press('ArrowLeft'); check('viewer flips back', await pg.inner_text('#viewer span'), '1 of 5 · pp-photo-06.png')
        await pg.keyboard.press('ArrowLeft'); check('viewer stops at first', await pg.inner_text('#viewer span'), '1 of 5 · pp-photo-06.png')
        await pg.keyboard.press('Escape')
        # Number always in front as NN-; empty box keeps each name minus a leading 1–3 digit "NN-" from an earlier rename.
        T=lambda box,name: pg.evaluate("([b,n])=>{document.getElementById('newname').value=b; return targetName({fileName:n},0)}", [box,name])
        for box,name,want in [('','kitchen.jpg','01-kitchen.jpg'), ('','03-Bedroom 2.jpg','01-Bedroom 2.jpg'), ('','Bedroom 2.jpg','01-Bedroom 2.jpg'),
                              ('','001-deck.jpg','01-deck.jpg'), ('','1. view.jpg','01-1. view.jpg'), ('','2023-07-12 beach.jpg','01-2023-07-12 beach.jpg'),
                              ('','20230712_143000.jpg','01-20230712_143000.jpg'), ('','IMG_4821.jpg','01-IMG_4821.jpg'),
                              ('beach house','03-x.jpeg','01-beach house.jpeg'), ('a$&b','x.jpg','01-a$&b.jpg')]:
            check(f'name {box!r} on {name}', await T(box,name), want)
        check('long confirm list capped', await pg.evaluate("shortList([...Array(20).keys()].map(String)).split('\\n').slice(-2)"), ['14','…and 5 more'])
        # Keep names for real: numbers go in front; renaming again replaces them instead of stacking them.
        await pg.fill('#newname',''); await pg.click('#rename'); await pg.wait_for_timeout(300)
        N=lambda: pg.evaluate("[...document.querySelectorAll('.card')].map(c=>c.fileName)")
        check('keep names rename', await N(), ['01-pp-photo-06.png','02-pp-photo-01.png','03-pp-photo-02.png','04-pp-photo-04.png','05-pp-photo-05.png'])
        check('keep names on disk', [f.split(':')[0] for f in await F() if not f.startswith('deleted')], sorted(await N()))
        await c.nth(4).drag_to(c.nth(0), target_position={'x':10,'y':40}); await pg.wait_for_timeout(100)
        await pg.click('#rename'); await pg.wait_for_timeout(300)
        check('renaming again replaces old numbers', await N(), ['01-pp-photo-05.png','02-pp-photo-06.png','03-pp-photo-01.png','04-pp-photo-02.png','05-pp-photo-04.png'])
        check('rename off when names match (keep names)', await pg.is_enabled('#rename'), False)
        await pg.fill('#newname','beach house'); await pg.click('#rename'); await pg.wait_for_timeout(300)
        check('typed name for every photo', await N(), ['01-beach house.png','02-beach house.png','03-beach house.png','04-beach house.png','05-beach house.png'])
        check('typed name on disk', [f.split(':')[0] for f in await F() if not f.startswith('deleted')], await N())
        for _ in range(4): await pg.click('#undo'); await pg.wait_for_timeout(300)
        check('undo keep-names renames', await N(), ['pp-photo-06.png','pp-photo-01.png','pp-photo-02.png','pp-photo-04.png','pp-photo-05.png'])
        check('no leftover drop markers', await pg.locator('.before, .after').count(), 0)
        check('no page errors', errs, [])
        print(f'{sum(ok)}/{len(ok)} passed'); await b.close()
    return all(ok)

if __name__ == '__main__': sys.exit(0 if asyncio.run(main()) else 1)
