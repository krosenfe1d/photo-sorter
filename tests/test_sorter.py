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
URL = f'http://localhost:{server.server_address[1]}/photo-sorter.html'
threading.Thread(target=server.serve_forever, daemon=True).start()

# Six PNGs 10, 20 … 60 px wide (so sizes identify them), the picker mocked, confirm() always OK (its text kept in `asked`).
# Slide animations made near-instant (they would take most of the run). For the checks: busy() (is "Busy" showing?),
# `transitions` (slide animations still running), and probeLock(): at the next file move, notes in lockSeen whether the
# page is locked (toolbar and photos inert, "Busy", a ⌘Z and a click on empty space ignored) and the names on the cards.
SETUP = """
async () => {
  const root = await navigator.storage.getDirectory();
  for await (const [n] of root.entries()) await root.removeEntry(n, {recursive:true});
  const d = await root.getDirectoryHandle('pp-photos', {create:true}), c = document.createElement('canvas'); c.height = 40;
  for (let i=1; i<=6; i++) { c.width = 10*i; const x = c.getContext('2d'); x.fillStyle = `hsl(${i*50},70%,50%)`; x.fillRect(0,0,10*i,40);
    const w = await (await d.getFileHandle(`pp-photo-0${i}.png`,{create:true})).createWritable(); await w.write(await new Promise(r => c.toBlob(r,'image/png'))); await w.close(); }
  window.showDirectoryPicker = async () => d;
  window.confirm = m => (window.asked = m, true);
  window.busy = () => getComputedStyle($('open'),'::after').content === '"Busy"';
  document.head.insertAdjacentHTML('beforeend', '<style>::view-transition-group(*), ::view-transition-old(*), ::view-transition-new(*) { animation-duration: 1ms !important; }</style>');
  const start = document.startViewTransition.bind(document); window.transitions = 0;
  document.startViewTransition = f => { const t = start(f); transitions++; t.finished.finally(() => transitions--); return t; };
  window.probeLock = () => { const move = FileSystemFileHandle.prototype.move;
    FileSystemFileHandle.prototype.move = function (...a) { FileSystemFileHandle.prototype.move = move;
      const steps = undos.length, selected = selectedCards().length;
      document.dispatchEvent(new KeyboardEvent('keydown', {key:'z', metaKey:true, bubbles:true})); document.body.click();
      window.lockSeen = [[header.inert, grid.inert, busy(), undos.length === steps && selectedCards().length === selected], cards().map(c => c.dataset.name)];
      return move.apply(this, a); }; };
}"""
# The folder's photos as [name, size] pairs, and the names in its deleted/ subfolder.
FILES = "async () => { const out = []; for await (const h of dir.values()) if (h.kind === 'file') out.push([h.name, (await h.getFile()).size]); return out; }"
DELETED = "async () => { const out = [], d = await dir.getDirectoryHandle('deleted').catch(() => null); if (d) for await (const n of d.keys()) out.push(n); return out.sort(); }"

ok = []
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.set_default_timeout(5000)
        c = pg.locator('.card')
        L = lambda: pg.evaluate("cards().map(c => c.dataset.name.match(/\\d\\d/)?.[0])")   # first 2-digit number in each name
        N = lambda: pg.evaluate("cards().map(c => c.dataset.name)")
        MOVED = lambda: pg.evaluate("movedCards().map(c => c.dataset.name.match(/\\d\\d/)?.[0])")   # photos marked as moved
        S = lambda: pg.evaluate("cards().map((c, i) => c.classList.contains('selected') ? i+1 : 0).filter(Boolean)")
        async def files(): return sorted(await pg.evaluate(FILES))
        async def names_on_disk(): return [n for n, _ in await files()]
        async def sizes(): return [s for _, s in await files()]
        deleted = lambda: pg.evaluate(DELETED)
        # What a drag out to another app carries ("type:name"), and what card i's full photo reads as (size in bytes).
        D = lambda i: pg.evaluate("i => { const dt = new DataTransfer(); cards()[i].dispatchEvent(new DragEvent('dragstart', {bubbles:true, dataTransfer:dt})); return dt.getData('DownloadURL').split(':').slice(0,2).join(':') }", i)
        R = lambda i: pg.evaluate("async i => (await fetch(cards()[i].dataset.full).then(r => r.blob()).catch(e => e)).size", i)

        async def settle(): await pg.wait_for_function('!grid.inert && !transitions')   # file changes done, photos slid into place
        async def check(name, got, want):
            """`got` is a value or, for the result of an action, a function: called until it gives `want` (up to 3 s), then the page settles."""
            if callable(got):
                for _ in range(60):
                    if (value := await got()) == want: break
                    await pg.wait_for_timeout(50)
                await settle(); got = value
            ok.append(got == want); print(('PASS ' if got == want else 'FAIL ') + name, '' if got == want else f'got {got!r} want {want!r}')
        async def fresh():   # a new page on a new folder of the six photos, all loaded
            await pg.set_viewport_size({'width':1280, 'height':720})
            await pg.goto(URL); await pg.evaluate(SETUP); await pg.click('#open')
            await pg.wait_for_function("cards().length && cards().every(c => c.firstChild.src)")

        # Selecting
        await pg.goto(URL); await check('Name box and Size off before a folder is chosen', await pg.evaluate("[$('name').disabled, $('size').disabled]"), [True, True])
        await fresh(); start = await files()
        await check('…on once it is', await pg.evaluate("[$('name').disabled, $('size').disabled]"), [False, False])
        await check('refresh on after open', await pg.is_enabled('#refresh'), True)
        await check('folder button and tab show the folder name', await pg.evaluate("[$('open').textContent, $('open').title, document.title]"), ['pp-photos', 'Choose another folder…', 'Photo Sorter – pp-photos'])
        await check('caption shows file name', await pg.evaluate("getComputedStyle(cards()[0],'::after').content"), '"pp-photo-01.png"')
        await check('caption wraps a long name without spaces (phone names) instead of cutting it off', await pg.evaluate("getComputedStyle(cards()[0],'::after').overflowWrap"), 'anywhere')
        await check('Name box empty on open', await pg.input_value('#name'), '')
        await check('empty box (keep names) enables rename', await pg.is_enabled('#relabel'), True)
        await check('drag out carries file name', await D(2), 'application/octet-stream:pp-photo-03.png')
        await c.nth(0).click(); await c.nth(2).click(); await check('plain click', await S(), [3])
        await c.nth(4).click(modifiers=['Meta']); await check('cmd-click', await S(), [3,5])
        await c.nth(1).click(); await c.nth(3).click(modifiers=['Shift']); await check('shift-click', await S(), [2,3,4])
        await check('delete on with selection', await pg.is_enabled('#del'), True)
        await pg.keyboard.press('Escape'); await check('esc clears', await S(), []); await check('delete off after Esc', await pg.is_enabled('#del'), False)
        await c.nth(0).click(); await pg.mouse.click(1100, 25); await check('click in toolbar keeps selection', await S(), [1])
        await pg.mouse.click(8, 200); await check('click beside photos clears', await S(), [])
        await c.nth(0).click(); await pg.mouse.click(640, 700); await check('click below photos clears', await S(), [])
        await c.nth(0).click(); await pg.click('#help-btn'); await pg.mouse.click(8, 200)
        await check('click closing help closes it', await pg.is_visible('#help'), False); await check('click closing help keeps selection', await S(), [1])
        await pg.mouse.click(8, 200); await check('next click clears', await S(), [])

        # Reorder, delete and relabel, then undo and redo all of it, with the files checked on disk
        await c.nth(5).drag_to(c.nth(2), target_position={'x':10,'y':40}); await check('drop left side', L, ['01','02','06','03','04','05'])
        await c.nth(0).drag_to(c.nth(3), target_position={'x':190,'y':40}); await check('drop right side', L, ['02','06','03','01','04','05'])
        await check('moved photos marked (the dragged ones, not their neighbours)', await MOVED(), ['06','01'])
        await check('files untouched by reorder', await files(), start)
        await pg.keyboard.press('Control+z'); await check('undo reorder', L, ['01','02','06','03','04','05'])
        await check('…its mark gone', await MOVED(), ['06'])
        await c.nth(1).click(); await pg.keyboard.press('Delete'); await check('delete', L, ['01','06','03','04','05'])
        await check('deleted folder', await deleted(), ['pp-photo-02.png'])
        await pg.click('#relabel'); await check('renumber', L, ['01','02','03','04','05'])
        await check('rename preview lists old → new', (await pg.evaluate('asked')).split('\n')[:4], ['Relabel 5 photo(s)?','','pp-photo-01.png  →  [01] pp-photo-01.png','pp-photo-06.png  →  [02] pp-photo-06.png'])
        await check('rename off when names match', await pg.is_enabled('#relabel'), False)
        await check('relabel clears the moved marks', await MOVED(), [])
        await check('renumbered files', await sizes(), [134,206,171,190,211])
        await check('drag out after renumber', await D(1), 'application/octet-stream:[02] pp-photo-06.png')
        await check('image reads after renumber', await R(1), 206)
        await c.nth(1).dblclick(); await check('viewer after renumber', await pg.evaluate("(i => i.decode().then(() => i.naturalWidth, () => 0))(viewer.querySelector('img'))"), 60); await pg.keyboard.press('Escape')
        await pg.click('#undo'); await check('undo renumber', L, ['01','06','03','04','05'])
        await check('…its moved mark back', await MOVED(), ['06'])
        await pg.click('#undo'); await check('undo delete', L, ['01','02','06','03','04','05'])
        await pg.click('#undo'); await check('undo reorder', L, ['01','02','03','04','05','06'])
        await check('…no marks', await MOVED(), [])
        await check('files restored', await files(), start)
        await check('undo disabled', await pg.is_enabled('#undo'), False)
        await check('redo enabled after undo', await pg.is_enabled('#redo'), True)
        await pg.keyboard.press('Control+Shift+z'); await check('redo reorder (Ctrl+Shift+Z)', L, ['01','02','06','03','04','05'])
        await check('…its mark back', await MOVED(), ['06'])
        await check('files untouched by redo reorder', await files(), start)
        await pg.click('#redo'); await check('redo delete', L, ['01','06','03','04','05'])
        await check('redo delete on disk', await deleted(), ['pp-photo-02.png'])
        await pg.keyboard.press('Control+y'); await check('redo renumber (Ctrl+Y)', L, ['01','02','03','04','05'])
        await check('…marks cleared again', await MOVED(), [])
        await check('redo renumber on disk', await sizes(), [134,206,171,190,211])
        await check('image reads after redo', await R(1), 206)
        await check('redo disabled at newest', await pg.is_enabled('#redo'), False)
        for _ in range(3): await pg.click('#undo'); await settle()
        await check('undo after redo', await L(), ['01','02','03','04','05','06']); await check('files restored again', await files(), start)
        await c.nth(5).drag_to(c.nth(2), target_position={'x':10,'y':40})
        await check('new change clears redo', lambda: pg.is_enabled('#redo'), False)
        await pg.keyboard.press('Control+z'); await check('undo that change', L, ['01','02','03','04','05','06'])
        await c.nth(1).drag_to(c.nth(2), target_position={'x':10,'y':40}); await settle()
        await check('drop where it already is: nothing to undo, redo kept', await pg.evaluate("[undos.length, redos.length]"), [0, 1])
        # Option/Alt-click moves the selection before or after a photo (the side clicked); the marker shows where while it's held.
        MARK = lambda: pg.evaluate("cards().flatMap((c, i) => ['before','after'].filter(k => c.classList.contains('drop-' + k)).map(k => k + ' ' + (i+1)))")
        await c.nth(0).click(); await c.nth(1).click(modifiers=['Shift']); await pg.keyboard.down('Alt')
        await c.nth(4).hover(position={'x':190,'y':40}); await check('Option/Alt held: marker after the photo under the pointer', await MARK(), ['after 5'])
        await c.nth(1).hover(position={'x':190,'y':40}); await check('…none on a selected photo', await MARK(), [])
        await c.nth(4).click(position={'x':190,'y':40}); await check('Option/Alt-click right side moves the selection after it', L, ['03','04','05','01','02','06'])
        await check('…selection kept', await S(), [4,5])
        await check('…marked as moved', await MOVED(), ['01','02'])
        await pg.keyboard.up('Alt'); await check('Option/Alt let go: marker gone', MARK, [])
        await c.nth(0).click(position={'x':10,'y':40}, modifiers=['Alt']); await check('Option/Alt-click left side moves it before', L, ['01','02','03','04','05','06'])
        await check('…moved back into name order: no marks left', await MOVED(), [])
        await pg.keyboard.press('Control+z'); await check('…undone', L, ['03','04','05','01','02','06'])
        await check('…marks back', await MOVED(), ['01','02'])

        # Name box, viewer, help, refresh
        await fresh()
        blocked = []
        for ch in '/\\:*?"<>|': await pg.fill('#name', f'a{ch}b'); blocked.append(not await pg.is_enabled('#relabel'))
        await check("a name with characters Mac or Windows file names can't have is blocked", blocked, [True]*9)
        await check('…and the box shows it', await pg.evaluate("$('name').matches(':invalid')"), True)
        await check('Name at most 200 characters (file names have a limit)', await pg.evaluate("$('name').maxLength"), 200)
        await pg.fill('#name', 'beach house, 2nd floor'); await check('ordinary name accepted', await pg.evaluate("$('name').matches(':invalid')"), False)
        await pg.fill('#name','x'); await check('typed name enables rename', await pg.is_enabled('#relabel'), True)
        await c.nth(2).dblclick(); await check('viewer opens', await pg.is_visible('#viewer'), True)
        await pg.keyboard.press('ArrowRight'); await check('viewer flips', await pg.inner_text('#viewer span'), '4 of 6 · pp-photo-04.png')
        await pg.keyboard.press('Escape'); await check('viewer Esc', await pg.is_visible('#viewer'), False)
        await c.nth(0).dblclick(); await pg.mouse.click(5,5); await check('viewer click closes', await pg.is_visible('#viewer'), False)
        await c.nth(1).click(); await pg.keyboard.press('Space'); await check('Space views the selected photo', await pg.inner_text('#viewer span'), '2 of 6 · pp-photo-02.png')
        await pg.keyboard.press('Space'); await check('Space closes the viewer', await pg.is_visible('#viewer'), False)
        await pg.keyboard.press('Enter'); await check('Enter views it too', await pg.is_visible('#viewer'), True); await pg.keyboard.press('Escape')
        await c.nth(0).click(); await pg.click('#help-btn'); await check('help opens', await pg.is_visible('#help'), True)
        await pg.keyboard.press('Escape'); await check('help closes', await pg.is_visible('#help'), False)
        await check('Esc closing help keeps selection', await S(), [1])
        await pg.evaluate("dir.removeEntry('pp-photo-03.png')")
        await pg.click('#refresh'); await check('refresh', L, ['01','02','04','05','06'])
        await check('name kept on refresh', await pg.input_value('#name'), 'x')

        # Photos Chrome can't display are left out, with a message under the buttons saying how many and which kinds;
        # other files silently. It stays after loading until × or the next ↻. AVIF is shown (70 px wide, made with macOS sips).
        await pg.evaluate("""async () => { const put = async (n, data) => { const w = await (await dir.getFileHandle(n, {create:true})).createWritable(); await w.write(data); await w.close(); };
          await put('t.avif', await (await fetch('tests/t.avif')).blob()); for (const n of ['x.HEIC','y.heic','z.tif','notes.txt','._t.jpg','._z.heic']) await put(n, 'x'); }""")
        NOTE = lambda: pg.evaluate("$('note').hidden ? null : $('note').querySelector('span').textContent.split('\\n')[0]")
        await pg.click('#refresh')
        await check('AVIF shown', lambda: pg.evaluate("cards().filter(c => c.dataset.name === 't.avif').map(c => c.firstChild.naturalWidth)"), [70])
        await check('message counts unreadable photos by kind, still shown once loaded', await NOTE(), "3 photo(s) not shown (HEIC, TIF): Chrome can't display that format.")
        await check('message is a line of the toolbar', await pg.evaluate("[$('note').parentNode === header, $('note').offsetWidth > header.clientWidth - 40]"), [True, True])
        await pg.click('#note button'); await check('× closes the message', await NOTE(), None)
        await pg.click('#refresh'); await check('↻ shows it again', NOTE, "3 photo(s) not shown (HEIC, TIF): Chrome can't display that format.")
        await check('macOS "._" files left out, not counted either', await pg.evaluate("cards().filter(c => c.dataset.name.startsWith('._')).length"), 0)
        await pg.evaluate("Promise.all(['t.avif','x.HEIC','y.heic','z.tif','notes.txt','._t.jpg','._z.heic'].map(n => dir.removeEntry(n)))")
        await pg.click('#refresh'); await check('only the photos left', L, ['01','02','04','05','06'])
        await check('no message when every photo shows', await NOTE(), None)

        # Cards show at once, photos follow: hold every file read, refresh twice (the second takes over), then let them through.
        await pg.evaluate("""() => { const get = FileSystemFileHandle.prototype.getFile, gate = new Promise(r => window.release = r);
          FileSystemFileHandle.prototype.getFile = async function () { await gate; return get.call(this); }; window.restoreGet = () => FileSystemFileHandle.prototype.getFile = get; }""")
        await pg.click('#refresh')
        await check('cards before photos', lambda: pg.evaluate("cards().map(c => c.firstChild.hasAttribute('src'))"), [False]*5)
        await check('Busy shows while loading, page not locked', await pg.evaluate("[busy(), grid.inert]"), [True, False])
        await pg.evaluate('window.before = made'); await pg.click('#refresh'); await pg.wait_for_function('made !== before')
        await pg.evaluate("restoreGet(); release()")
        await check('photos arrive after cards (refresh during loading)', lambda: pg.evaluate("Promise.all(cards().map(c => c.firstChild.decode().then(() => c.firstChild.naturalWidth, () => 0)))"), [10,20,40,50,60])
        await check('Busy gone when loaded', await pg.evaluate("busy()"), False)

        # Size slider, shortcuts with the slider focused, viewer numbers after a move
        await pg.fill('#size','400'); await check('size slider', await pg.evaluate("cards()[0].offsetWidth") >= 400, True)
        await c.nth(4).drag_to(c.nth(0), target_position={'x':10,'y':40}); await settle()
        await pg.focus('#size'); await pg.keyboard.press('Control+z'); await check('shortcuts work with focus on slider', L, ['01','02','04','05','06'])
        await pg.keyboard.press('Control+y'); await settle()
        await c.nth(1).dblclick(); await check('viewer number after move', await pg.inner_text('#viewer span'), '2 of 5 · pp-photo-01.png')
        await pg.keyboard.press('ArrowLeft'); await check('viewer flips back', await pg.inner_text('#viewer span'), '1 of 5 · pp-photo-06.png')
        await pg.keyboard.press('ArrowLeft'); await check('viewer stops at first', await pg.inner_text('#viewer span'), '1 of 5 · pp-photo-06.png')
        await pg.keyboard.press('Escape')

        # Only cards on screen take part in the slide animation (all of them froze the page at 1200 photos); names cleared after.
        await pg.set_viewport_size({'width':1280,'height':300})
        await pg.evaluate("""() => { const start = document.startViewTransition; window.named = [];
          document.startViewTransition = f => { named.push(cards().filter(c => c.style.viewTransitionName).length); return start(f); }; }""")
        before = await L(); await pg.evaluate("() => { const cs = cards(); selectOnly(cs[4]); moveSelected(cs[0], false); }"); await settle()
        await check('move animates only cards on screen', [0 < n < 5 for n in await pg.evaluate('named')], [True])
        await check('animation names cleared', await pg.evaluate("cards().filter(c => c.style.viewTransitionName).length"), 0)
        await pg.keyboard.press('Control+z'); await check('undo that move', L, before)

        # Undo/redo scroll to the photos they affect and select them, clear of the toolbar however tall (also with a message
        # under the buttons): move photo 1 to the end, look at the bottom, undo (lands at the top, off screen), then redo
        # (back at the end, off screen again).
        await pg.set_viewport_size({'width':1280,'height':720}); await pg.fill('#size','500')
        SEEN = lambda: pg.evaluate("""() => { const c = document.querySelector('.card.selected'), r = c?.getBoundingClientRect();
          return c ? [c.dataset.name, selectedCards().length, r.top >= header.getBoundingClientRect().bottom && r.bottom <= innerHeight] : null; }""")
        for note in ['', ' (message showing)']:
            await pg.evaluate("n => { $('note').hidden = !n; $('note').querySelector('span').textContent = 'one\\ntwo\\nthree'; }", bool(note))
            first = await pg.evaluate("cards()[0].dataset.name")
            await pg.evaluate("() => { const cs = cards(); selectOnly(cs[0]); moveSelected(cs.at(-1), true); }"); await settle()
            await pg.evaluate("selectOnly(null); scrollTo(0, document.body.scrollHeight)")
            await pg.keyboard.press('Control+z'); await check('undo scrolls to and selects the moved photo' + note, SEEN, [first, 1, True])
            await pg.evaluate("selectOnly(null); scrollTo(0, 0)")
            await pg.keyboard.press('Control+y'); await check('redo scrolls to and selects it too' + note, SEEN, [first, 1, True])
            await pg.keyboard.press('Control+z'); await settle()
        # Dragging just below the toolbar scrolls up, with the message still making the toolbar taller: slowly where the
        # edge zone starts, ten times faster at the edge (20 and 200 px per dragover).
        await check('drag just below a tall toolbar scrolls up, faster nearer the edge', await pg.evaluate("""() => [69, 0].map(y => { scrollTo(0, 300);
          document.dispatchEvent(new DragEvent('dragover', {clientY: header.offsetHeight + y, bubbles: true, dataTransfer: new DataTransfer()})); return Math.round(300 - scrollY); })"""), [20, 200])

        # Number always in front as "[NN] "; empty box keeps each name minus a "[digits] " an earlier relabel put in front (any width).
        # Other leading numbers are kept: dates, "3-bedroom", "1. view", and old-style "01-" names.
        T = lambda box, name: pg.evaluate("([b, n]) => targetName({dataset:{name:n}}, 0, b)", [box, name])
        for box, name, want in [('','kitchen.jpg','[01] kitchen.jpg'), ('','[03] Bedroom 2.jpg','[01] Bedroom 2.jpg'), ('','Bedroom 2.jpg','[01] Bedroom 2.jpg'),
                                ('','[001] deck.jpg','[01] deck.jpg'), ('','[0863] kitchen.jpg','[01] kitchen.jpg'), ('','[0001] 2023-07-12 beach.jpg','[01] 2023-07-12 beach.jpg'),
                                ('','1. view.jpg','[01] 1. view.jpg'), ('','2023-07-12 beach.jpg','[01] 2023-07-12 beach.jpg'), ('','3-bedroom.jpg','[01] 3-bedroom.jpg'),
                                ('','01-kitchen.jpg','[01] 01-kitchen.jpg'), ('','[1]x.jpg','[01] [1]x.jpg'),
                                ('','20230712_143000.jpg','[01] 20230712_143000.jpg'), ('','IMG_4821.jpg','[01] IMG_4821.jpg'),
                                ('','.tmp-[02] deck.jpg','[01] deck.jpg'), ('','.tmp-deck.jpg','[01] deck.jpg'), ('','.tmp-.tmp-deck.jpg','[01] deck.jpg'),
                                ('beach house','[03] x.jpeg','[01] beach house.jpeg'), ('a$&b','x.jpg','[01] a$&b.jpg')]:
            await check(f'name {box!r} on {name}', await T(box, name), want)
        # Thumbnails just fill the largest card (Size max 500, 3:2) at this screen's density (1 here); small photos keep their size.
        TH = lambda w, h: pg.evaluate("async ([w, h]) => { const c = new OffscreenCanvas(w, h); c.getContext('2d').fillRect(0,0,w,h); const t = await thumbnail(await c.convertToBlob()); const b = await createImageBitmap(t); return [t.type, b.width, b.height]; }", [w, h])
        await check('thumbnail of landscape photo', await TH(4000,3000), ['image/webp',500,375])
        await check('thumbnail of portrait photo', await TH(3000,4000), ['image/webp',500,667])
        await check('thumbnail of panorama keeps card height', await TH(6000,1000), ['image/webp',2000,333])
        await check('small photo not enlarged', await TH(300,200), ['image/webp',300,200])
        # A phone photo stored sideways with an EXIF "rotate 90°" tag: the thumbnail must come out upright (portrait, black on top).
        await check('rotated phone photo upright', await pg.evaluate("""async () => {
          const src = new OffscreenCanvas(300,200), sx = src.getContext('2d'); sx.fillStyle = '#fff'; sx.fillRect(0,0,300,200); sx.fillStyle = '#000'; sx.fillRect(0,0,150,200);
          const jpg = new Uint8Array(await (await src.convertToBlob({type:'image/jpeg', quality:0.95})).arrayBuffer());
          const exif = [0x45,0x78,0x69,0x66,0,0, 0x4d,0x4d,0,0x2a,0,0,0,8, 0,1, 0x01,0x12,0,3,0,0,0,1,0,6,0,0, 0,0,0,0], len = exif.length+2;
          const t = await thumbnail(new Blob([jpg.slice(0,2), new Uint8Array([0xff,0xe1,len>>8,len&255,...exif]), jpg.slice(2)], {type:'image/jpeg'}));
          const b = await createImageBitmap(t), c = new OffscreenCanvas(b.width, b.height), x = c.getContext('2d'); x.drawImage(b,0,0);
          return [t.type, b.width, b.height, x.getImageData(100,20,1,1).data[0] < 50, x.getImageData(100,280,1,1).data[0] > 200]; }"""), ['image/jpeg',200,300,True,True])
        await check('long confirm list capped', await pg.evaluate("shortList([...Array(20).keys()].map(String)).split('\\n').slice(-2)"), ['14','…and 5 more'])

        # Keep names for real: numbers go in front, in screen order; renaming again replaces them instead of stacking them.
        await fresh()
        await c.nth(5).drag_to(c.nth(0), target_position={'x':10,'y':40}); await settle()
        await pg.click('#relabel')
        await check('keep names rename', N, ['[01] pp-photo-06.png','[02] pp-photo-01.png','[03] pp-photo-02.png','[04] pp-photo-03.png','[05] pp-photo-04.png','[06] pp-photo-05.png'])
        await check('keep names on disk', await names_on_disk(), sorted(await N()))
        await c.nth(5).drag_to(c.nth(0), target_position={'x':10,'y':40}); await settle()
        await pg.click('#relabel')
        await check('renaming again replaces old numbers', N, ['[01] pp-photo-05.png','[02] pp-photo-06.png','[03] pp-photo-01.png','[04] pp-photo-02.png','[05] pp-photo-03.png','[06] pp-photo-04.png'])
        await check('rename off when names match (keep names)', await pg.is_enabled('#relabel'), False)
        await pg.keyboard.press('Escape'); await pg.locator('#name').press_sequentially('beach house'); await pg.press('#name','Enter')   # real key presses, as typed
        await check('typed name for every photo (none selected; Enter in the Name box relabels)', N, [f'[0{i}] beach house.png' for i in range(1, 7)])
        await check('typed name on disk', await names_on_disk(), await N())
        for _ in range(5): await pg.click('#undo'); await settle()
        await check('undo keep-names renames', await N(), [f'pp-photo-0{i}.png' for i in range(1, 7)])

        # With photos selected, a typed name goes to them only; every photo still gets its number. The box's hint says
        # which, and it empties after a relabel so the next photos selected don't get the same name by mistake.
        await fresh(); HINT = lambda: pg.get_attribute('#name', 'placeholder')
        await check('hint: replaces all', await HINT(), 'keep name or enter to replace all')
        await c.nth(1).click(); await c.nth(3).click(modifiers=['Meta'])
        await check('…selected', await HINT(), 'keep name or enter to replace selected')
        await pg.fill('#name','beach'); await pg.click('#relabel')
        await check('typed name for the selected photos only', N, ['[01] pp-photo-01.png','[02] beach.png','[03] pp-photo-03.png','[04] beach.png','[05] pp-photo-05.png','[06] pp-photo-06.png'])
        await check('…on disk', await names_on_disk(), await N())
        await check('…box emptied, nothing left to relabel', [await pg.input_value('#name'), await pg.is_enabled('#relabel')], ['', False])
        await pg.click('#undo'); await settle(); await check('…undone', N, [f'pp-photo-0{i}.png' for i in range(1, 7)])

        # …also when another photo is about to step aside onto the leftover's name: no photo is overwritten.
        await fresh(); before = sorted(await sizes())
        await pg.evaluate("""async () => { for (const [from, to] of [['01', '.tmp-[01] house.png'], ['02', '[01] house.png'], ['03', '[02] house.png']])
          await (await dir.getFileHandle(`pp-photo-${from}.png`)).move(to); }""")
        await pg.click('#open'); await check('leftover next to clashing names', lambda: pg.evaluate("cards()[0].dataset.name"), '.tmp-[01] house.png')
        await pg.click('#relabel'); await check('…relabel repairs it', lambda: pg.evaluate("[...cards().map(c => c.dataset.name)].sort()"), ['[01] house.png','[02] house.png','[03] house.png','[04] pp-photo-04.png','[05] pp-photo-05.png','[06] pp-photo-06.png'])
        await settle(); await check('…on disk, and no photo lost', [await names_on_disk(), sorted(await sizes())], [await N(), before])

        # While a relabel runs the page is locked (noted at its first file move): toolbar and photos inert, "Busy" shown,
        # and a ⌘Z or a click on empty space is ignored. The cards still show their old names then (new names roll out
        # as each file gets one). Unlocked after.
        await fresh(); await c.nth(0).click(); await pg.fill('#name','busy')
        await pg.evaluate('probeLock()'); await pg.click('#relabel')
        await check('page locked during relabel, keys and clicks ignored', lambda: pg.evaluate('window.lockSeen?.[0]'), [True]*4)
        await check('names not changed up front', await pg.evaluate("lockSeen[1].some(n => n.includes('busy'))"), False)
        await check('unlocked after relabel', await pg.evaluate("[grid.inert, busy()]") + [await pg.is_enabled('#undo'), await pg.is_enabled('#del')], [False, False, True, True])
        await pg.click('#undo'); await check('undo busy relabel', N, [f'pp-photo-0{i}.png' for i in range(1, 7)])

        # Relabeling onto names other photos still have (a typed name, then a reorder) loses no photo. Mac and Windows don't
        # tell "House" from "house", so a change of capitals only also steps aside first (6 renames → 12 moves).
        await fresh(); before = sorted(await sizes())
        await pg.fill('#name','house'); await pg.click('#relabel'); await check('relabel to a typed name', N, [f'[0{i}] house.png' for i in range(1, 7)])
        await pg.evaluate("""() => { const cs = cards(); selectOnly(cs.at(-1)); moveSelected(cs[0], false); selectOnly(null);
          const move = FileSystemFileHandle.prototype.move; window.moves = 0; FileSystemFileHandle.prototype.move = function (...a) { moves++; return move.apply(this, a); }; }"""); await settle()
        await pg.click('#relabel'); await check('relabel with clashes: each steps aside first', lambda: pg.evaluate('moves'), 12)
        await check('…on disk, no photo lost', [await names_on_disk(), sorted(await sizes())], [[f'[0{i}] house.png' for i in range(1, 7)], before])
        await pg.evaluate('moves = 0'); await pg.fill('#name','House'); await pg.click('#relabel'); await check('capitals only: each steps aside first too', lambda: pg.evaluate('moves'), 12)
        await check('…on disk, no photo lost', [await names_on_disk(), sorted(await sizes())], [[f'[0{i}] House.png' for i in range(1, 7)], before])
        for _ in range(4): await pg.click('#undo'); await settle()
        await check('undo relabels and move', await N(), [f'pp-photo-0{i}.png' for i in range(1, 7)])

        # A photo that can't be read is left there, grey; loading carries on (every photo failing here), "Busy" ends,
        # and a line under the buttons says how many.
        await fresh(); await pg.evaluate("() => { window.alerts = []; window.alert = m => alerts.push(m); FileSystemFileHandle.prototype.getFile = async () => { throw new DOMException('no access', 'NotAllowedError'); }; }")
        MESSAGE = "$('note').hidden ? null : $('note').querySelector('span').textContent"
        await pg.click('#refresh'); await check("photos that can't be read: kept, said under the buttons, Busy ends", lambda: pg.evaluate(f"[{MESSAGE}, alerts, cards().length, busy()]"), ["6 photo(s) couldn't be read. pp-photo-01.png: no access", [], 6, False])
        VIEWER = "[viewer.querySelector('span').textContent, viewer.querySelector('img').hidden]"
        await c.nth(0).dblclick(); await check("viewer says a photo can't be read, shows no image", await pg.evaluate(VIEWER), ["1 of 6 · pp-photo-01.png (can't be read)", True])
        await pg.keyboard.press('Escape'); await check('…and nothing to drag out', await D(0), '')
        # × clears the message: a later one shows on its own.
        await check('× clears the message', await pg.evaluate("() => { addNote('a'); $('note').querySelector('button').click(); addNote('b'); return $('note').querySelector('span').textContent; }"), 'b')
        # An empty folder says so; one with only photos Chrome can't show says just that.
        await pg.evaluate("async () => { const ns = []; for await (const n of dir.keys()) ns.push(n); for (const n of ns) await dir.removeEntry(n, {recursive: true}); }")
        await pg.click('#refresh'); await check('empty folder said', lambda: pg.evaluate(MESSAGE), 'No photos in this folder (JPEG, PNG, WebP, AVIF or GIF).')
        await pg.evaluate("async () => { const w = await (await dir.getFileHandle('x.HEIC', {create: true})).createWritable(); await w.write('x'); await w.close(); }")
        await pg.click('#refresh'); await check('…only HEIC: just that message', lambda: pg.evaluate(f"(m => m && [m.split('\\n')[0], m.includes('No photos')])({MESSAGE})"), ["1 photo(s) not shown (HEIC): Chrome can't display that format.", False])
        # A file that isn't a photo after all (a broken download, say): grey, said like one that can't be read.
        await fresh(); await pg.evaluate("async () => { const w = await (await dir.getFileHandle('broken.jpg', {create: true})).createWritable(); await w.write('not a photo'); await w.close(); }")
        await pg.click('#open'); await check('broken photo: grey, said, Busy ends', lambda: pg.evaluate(f"(m => m && [m.split(':')[0], cards()[0].firstChild.hasAttribute('src'), busy()])({MESSAGE})"),
                                                ["1 photo(s) couldn't be read. broken.jpg", False, False])
        await c.nth(0).dblclick(); await check("…the viewer says it can't be read", await pg.evaluate(VIEWER), ["1 of 7 · broken.jpg (can't be read)", True])
        await pg.keyboard.press('Escape')
        # A photo changed outside this page (rotated in Preview, say): opening it reads it again, so the viewer and the
        # thumbnail show the new version.
        await pg.evaluate("""async () => { const cv = new OffscreenCanvas(40, 80); cv.getContext('2d').fillRect(0, 0, 40, 80);
          const w = await (await dir.getFileHandle('pp-photo-03.png')).createWritable(); await w.write(await cv.convertToBlob()); await w.close(); }""")
        await c.nth(3).dblclick(); await check('photo changed since read: the viewer shows the new version', lambda: pg.evaluate(
            "(i => [viewer.querySelector('span').textContent, i.naturalWidth, i.naturalHeight])(viewer.querySelector('img'))"), ['4 of 7 · pp-photo-03.png', 40, 80])
        await check('…and so does its thumbnail', lambda: pg.evaluate("(i => [i.naturalWidth, i.naturalHeight])(cards()[3].firstChild)"), [40, 80])
        await pg.keyboard.press('Escape')

        # If a file move fails (the folder was changed outside this page), the change stops there, the error names the photo,
        # and the folder is read again: the screen shows what's on disk, undo starts afresh. Here photo 2 was deleted in Finder.
        await fresh(); await pg.evaluate("() => { window.alerts = []; window.alert = m => alerts.push(m); return dir.removeEntry('pp-photo-02.png'); }")
        await pg.fill('#name', 'house'); await pg.click('#relabel')
        await check('a move fails: the error names the photo, the folder is read again', lambda: pg.evaluate("alerts.length && !grid.inert && [alerts[0].split(':')[0], cards().length]"), ['pp-photo-02.png', 5])
        await check('…the screen shows the disk, nothing to undo, unlocked', [sorted(await N()), await pg.evaluate('[undos.length, grid.inert]')], [await names_on_disk(), [0, False]])
        # A file that can't be moved at all (open in another app on Windows, say) when it has to step aside: no other photo
        # moves onto its name (a move would replace it), so no photo is lost; relabeling again once it's free finishes.
        await fresh(); before = sorted(await sizes())
        await pg.fill('#name','house'); await pg.click('#relabel'); await check('relabeled', N, [f'[0{i}] house.png' for i in range(1, 7)])
        await pg.evaluate("""() => { window.alerts = []; window.alert = m => alerts.push(m); const move = window.realMove = FileSystemFileHandle.prototype.move;
          FileSystemFileHandle.prototype.move = async function (...a) { if (this.name === '[03] house.png') throw new DOMException('in use', 'NoModificationAllowedError'); return move.apply(this, a); };
          const cs = cards(); selectOnly(cs.at(-1)); moveSelected(cs[0], false); }"""); await settle()
        await pg.click('#relabel'); await check('file in use: the error names it', lambda: pg.evaluate("alerts.length && !grid.inert && alerts[0].split('\\n')[0]"), '[03] house.png: in use')
        await check('…no photo lost', [sorted(await N()), await names_on_disk(), sorted(await sizes())], [await names_on_disk(), sorted(await N()), before])
        await check('…the order on screen kept, also for files left at temporary names', N, ['.tmp-[06] house.png','.tmp-[01] house.png','.tmp-[02] house.png','[03] house.png','.tmp-[04] house.png','.tmp-[05] house.png'])
        await pg.evaluate('window.first = grid.firstChild'); await pg.click('#refresh'); await pg.wait_for_function('grid.firstChild !== first')
        await check('…and again on ↻', await N(), ['.tmp-[06] house.png','.tmp-[01] house.png','.tmp-[02] house.png','[03] house.png','.tmp-[04] house.png','.tmp-[05] house.png'])
        await pg.evaluate('() => { FileSystemFileHandle.prototype.move = realMove; }'); await pg.click('#relabel')
        await check('…relabeling again finishes', lambda: pg.evaluate("cards().map(c => c.dataset.name).sort()"), [f'[0{i}] house.png' for i in range(1, 7)])
        await check('…on disk, no photo lost', [await names_on_disk(), sorted(await sizes())], [[f'[0{i}] house.png' for i in range(1, 7)], before])
        # A file added in Finder meanwhile (not on screen) under a name an undone delete or a relabel needs is never replaced:
        # the change stops, names it, and the folder is read again.
        await fresh(); await pg.evaluate("() => { window.alerts = []; window.alert = m => alerts.push(m); }")
        ADD = "async name => { const w = await (await dir.getFileHandle(name, {create: true})).createWritable(); await w.write('added'); await w.close(); }"
        await c.nth(1).click(); await pg.keyboard.press('Delete'); await check('deleted', L, ['01','03','04','05','06'])
        await pg.evaluate(ADD, 'pp-photo-02.png'); await pg.click('#undo')
        await check('undoing a delete onto a name taken meanwhile: refused, named', lambda: pg.evaluate("alerts.length && !grid.inert && alerts[0].split('\\n')[0]"),
                    'pp-photo-02.png: a file with this name was added to the folder meanwhile')
        await check('…both files kept', [dict(await files())['pp-photo-02.png'], await deleted()], [5, ['pp-photo-02.png']])
        before = await files(); await pg.evaluate(ADD, '[02] pp-photo-03.png'); await pg.evaluate('alerts.length = 0'); await pg.click('#relabel')
        await check('a relabel onto a name taken meanwhile: refused before anything moves', lambda: pg.evaluate("alerts.length && !grid.inert && alerts[0].split('\\n')[0]"),
                    '[02] pp-photo-03.png: a file with this name was added to the folder meanwhile; nothing was renamed')
        await check('…no file renamed or replaced', await files(), sorted(before + [['[02] pp-photo-03.png', 5]]))
        errs[:] = [e for e in errs if 'has been read again' not in e]   # expected here

        # A relabel while photos are still loading waits for them (a file being read can't be renamed meanwhile): hold the
        # thumbnails, relabel, let them through; every photo must read afterwards, thumbnail and full size.
        await fresh()
        await pg.evaluate("() => { const make = thumbnail, gate = new Promise(r => window.letGo = r); window.thumbnail = async f => { await gate; return make(f); }; }")
        await pg.click('#refresh'); await pg.wait_for_function("cards().every(c => !c.firstChild.hasAttribute('src'))")
        await c.nth(0).dblclick(); await check('viewer says a photo is still loading, shows no image', await pg.evaluate("[viewer.querySelector('span').textContent, viewer.querySelector('img').hidden]"), ['1 of 6 · pp-photo-01.png (still loading)', True])
        await pg.keyboard.press('Escape'); await check('…and nothing to drag out yet', await D(0), '')
        await pg.click('#relabel'); await pg.wait_for_timeout(200)   # time enough for a relabel that doesn't wait to happen
        await check('relabel waits while photos load (page locked, names unchanged)', await pg.evaluate("[grid.inert, ...cards().map(c => c.dataset.name)]"), [True] + [f'pp-photo-0{i}.png' for i in range(1, 7)])
        await pg.evaluate('letGo()'); await check('then relabels', N, [f'[0{i}] pp-photo-0{i}.png' for i in range(1, 7)])
        await check('every photo reads after relabel during loading', await pg.evaluate("""Promise.all(cards().map(async c =>
          [await fetch(c.dataset.full).then(r => r.blob()).then(b => b.size > 0, () => false), await c.firstChild.decode().then(() => true, () => false)]))"""), [[True, True]]*6)



        # While a newly chosen folder is listed, the old folder's photos are still on screen, so the page is locked (a delete
        # then moved them into the new folder's "deleted"): keys do nothing, and the toolbar greys if it takes a while (⅓ s,
        # as "Busy"; not at once: a big folder's quick listing flashed it).
        await fresh()
        await c.nth(5).drag_to(c.nth(0), target_position={'x':10,'y':40}); await settle(); await c.nth(0).click()
        await pg.evaluate("""async () => { const other = await (await navigator.storage.getDirectory()).getDirectoryHandle('other', {create: true});
          const w = await (await other.getFileHandle('x.png', {create: true})).createWritable(); await w.write('x'); await w.close();
          const list = other.values.bind(other), gate = new Promise(r => window.release = r);
          other.values = async function* () { await gate; yield* list(); }; window.showDirectoryPicker = async () => other; window.old = dir; }""")
        BUTTONS = "['del', 'relabel', 'undo', 'redo'].map(id => [$(id).disabled, getComputedStyle($(id)).opacity])"
        await check('before: Delete, Relabel, Undo on', await pg.evaluate(BUTTONS), [[False, '1'], [False, '1'], [False, '1'], [True, '0.4']])
        await pg.click('#open'); await pg.wait_for_function('grid.inert')
        await check('while a new folder is listed: buttons not greyed at once', await pg.evaluate(BUTTONS), [[False, '1'], [False, '1'], [False, '1'], [True, '0.4']])
        await pg.keyboard.press('Delete'); await pg.keyboard.press('Control+z'); await pg.wait_for_timeout(400)   # time for a delete or undo to happen
        await check('…greyed once it takes a while', await pg.evaluate(BUTTONS), [[False, '0.4'], [False, '0.4'], [False, '0.4'], [True, '0.4']])
        await pg.evaluate('release()')
        await check('…the old folder untouched, then the new one shown', lambda: pg.evaluate("async () => { const names = []; for await (const n of old.keys()) names.push(n); return [names.length, cards().map(c => c.dataset.name)]; }"), [6, ['x.png']])

        # The order on screen isn't saved until a relabel: ↻ keeps it, with new photos after it by name and gone ones left
        # out; choosing a folder starts in name order. Closing or reloading the page asks first while it isn't saved.
        LEAVE = "(e => (dispatchEvent(e), e.defaultPrevented))(new Event('beforeunload', {cancelable: true}))"
        await fresh(); await check('leaving asks nothing when the order is saved', await pg.evaluate(LEAVE), False)
        await c.nth(5).drag_to(c.nth(0), target_position={'x':10,'y':40}); await settle()
        await check('…asks once the order on screen differs', await pg.evaluate(LEAVE), True)
        await pg.evaluate("() => { window.confirm = m => (window.asked = m, false); }"); await pg.click('#open'); await pg.wait_for_timeout(200)
        await check('choosing a folder asks first too; cancelled, the order stays', [await pg.evaluate('asked'), (await N())[0]],
                    ['The order on screen isn’t saved yet (Relabel… saves it). Open the folder anyway?', 'pp-photo-06.png'])
        await pg.evaluate("() => { window.confirm = m => (window.asked = m, true); }")
        await pg.evaluate("""async () => { const w = await (await dir.getFileHandle('new.png', {create: true})).createWritable();
          await w.write(await (await cards()[0].h.getFile()).arrayBuffer()); await w.close(); await dir.removeEntry('pp-photo-04.png'); }""")
        await pg.click('#refresh'); await check('↻ keeps the order on screen, new photos after it', N, ['pp-photo-06.png','pp-photo-01.png','pp-photo-02.png','pp-photo-03.png','pp-photo-05.png','new.png'])
        await check('…and the moved mark', await MOVED(), ['06'])
        await pg.click('#relabel'); await check('…relabeled', lambda: pg.evaluate("cards()[0].dataset.name"), '[01] pp-photo-06.png')
        await check('…then leaving asks nothing', await pg.evaluate(LEAVE), False)
        await pg.evaluate("() => { const cs = cards(); selectOnly(cs[0]); moveSelected(cs.at(-1), true); }"); await settle()
        await pg.click('#open'); await check('choosing a folder (the same one here) starts in name order', lambda: pg.evaluate("cards()[0].dataset.name"), '[01] pp-photo-06.png')

        # A drag from outside (a file from Finder) is refused everywhere: dropped on a photo it moves nothing, and the page
        # takes the drop itself ("not allowed") so Chrome doesn't open the file in the tab.
        DRAG_IN = """() => new Promise(done => {
          const dt = new DataTransfer(); dt.items.add(new File(['x'], 'new.jpg', {type: 'image/jpeg'}));
          const target = cards()[4], r = target.getBoundingClientRect(), at = {bubbles: true, cancelable: true, dataTransfer: dt, clientX: r.left + 10, clientY: r.top + 40};
          const over = new DragEvent('dragover', at); target.dispatchEvent(over); target.dispatchEvent(new DragEvent('drop', at));
          setTimeout(() => done([over.defaultPrevented, dt.dropEffect, target.className, cards().map(c => c.dataset.name.slice(9, 11)), undos.length]), 300); })"""
        await fresh(); await c.nth(0).click()
        await check('a file dragged in: refused, selected photos not moved', await pg.evaluate(DRAG_IN), [True, 'none', 'card', ['01','02','03','04','05','06'], 0])
        # Chrome doesn't always say when a drag has ended (seen after a reorder, in real Chrome): no drop marker is left,
        # and a file dragged in afterwards is still refused. Here the end of a reorder is kept from the page.
        await pg.evaluate("() => { addEventListener('dragend', e => e.stopPropagation(), true); }")
        await c.nth(5).drag_to(c.nth(1), target_position={'x':10,'y':40}); await settle()
        await check('a reorder whose end Chrome never reports: moved, no marker left', [await L(), await pg.locator('.drop-before, .drop-after').count()], [['01','06','02','03','04','05'], 0])
        await check('…and a file dragged in afterwards is still refused', await pg.evaluate(DRAG_IN), [True, 'none', 'card', ['01','06','02','03','04','05'], 1])

        # Same lock for a delete and its undo.
        await fresh(); await c.nth(0).click(); await pg.evaluate('probeLock()'); await pg.keyboard.press('Delete')
        await check('page locked during delete, keys and clicks ignored', lambda: pg.evaluate('window.lockSeen?.[0]'), [True]*4)
        await pg.evaluate('lockSeen = null; probeLock()'); await pg.click('#undo')
        await check('page locked during its undo too', lambda: pg.evaluate('window.lockSeen?.[0]'), [True]*4)
        await check('undo busy delete', N, [f'pp-photo-0{i}.png' for i in range(1, 7)])
        await check('unlocked after, Busy gone', await pg.evaluate("[header.inert, grid.inert, busy()]"), [False, False, False])

        # "Busy" only shows if a change takes long enough to notice (⅓ s): hold a delete's file moves, look before and after.
        await pg.evaluate("""() => { const move = FileSystemFileHandle.prototype.move, gate = new Promise(r => window.letGo = r);
          FileSystemFileHandle.prototype.move = async function (...a) { await gate; FileSystemFileHandle.prototype.move = move; return move.apply(this, a); }; }""")
        BUSY = "[getComputedStyle($('open'),'::after').visibility, ...['refresh', 'name', 'open'].map(id => getComputedStyle($(id)).opacity)]"
        await c.nth(0).click(); await pg.keyboard.press('Delete'); await pg.wait_for_function('grid.inert'); early = await pg.evaluate(BUSY)
        await pg.wait_for_timeout(500); await check('Busy and a greyed toolbar (not Choose folder) only once a change takes a while', [early, await pg.evaluate(BUSY)], [['hidden', '1', '1', '1'], ['visible', '0.4', '0.4', '1']])
        await pg.evaluate("letGo()"); await check('held delete finishes', N, [f'pp-photo-0{i}.png' for i in range(2, 7)])

        await check('no leftover drop markers', await pg.locator('.drop-before, .drop-after').count(), 0)
        await check('no page errors', errs, [])
        print(f'{sum(ok)}/{len(ok)} passed'); await b.close()
    return all(ok)

if __name__ == '__main__': sys.exit(0 if asyncio.run(main()) else 1)
