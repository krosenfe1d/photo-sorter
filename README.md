# Photo Sorter

**Browse, re-order, discard and relabel large folders of photos**

I created this because I needed a simple visual tool to manipulate a large folder of photos/images in place: change their order, set the new order by adding a number prefix to their file names, optionally give them a meaningful file name, and delete the ones I don't want. All without touching any metadata.

Numbered names keep the order everywhere: in Finder or File Explorer, on upload pages and in email. And meaningful file names are searchable in cloud photo platforms like Google Photos.

It's built for big folders: a thousand or more photos at modern phone-camera sizes (12 to 48 megapixels) open instantly, stay smooth to scroll and drag, and relabel quickly.

Tools like the macOS Photos app are too heavy: you import the photos into its library, arrange them in an album, then export new copies somewhere else, leaving duplicates to clean up (and, with iCloud Photos on, syncing them to all your devices along the way). Finder and File Explorer can number a batch of files, but only in their sorted order, not one you choose, so the fallback is typing numbers by hand. The small tools I found on GitHub either download a ZIP of copies or are full desktop apps, and they replace your names with `prefix_01`.

Requires a Chromium-based browser (Chrome, Edge…) on macOS, Windows or Linux, because it relies on Chromium's [File System Access API](https://developer.mozilla.org/docs/Web/API/Window/showDirectoryPicker). I've only tested it on macOS.

**[Open Photo Sorter](https://krosenfe1d.github.io/photo-sorter/photo-sorter.html)** — or download [`photo-sorter.html`](photo-sorter.html) 

## Details

- Shows the JPEG, PNG, WebP, AVIF and GIF photos in a folder as a grid, in name order.
- Drag the selected photos to reorder them; near the top or bottom of the window the page scrolls, faster the closer to the edge. To move them far in a big folder without dragging, scroll to the spot and hold Option/Alt: a blue bar shows where they'll land (before or after the photo under the pointer), and a click moves them there.
- Photos Chrome can't display (iPhone HEIC, TIFF, camera RAW) are left out, and a message under the buttons says how many and how to convert them to JPEG. A file that can't be read, or isn't a photo after all, shows as a grey card and the message names it.
- Relabeling puts the number prefix in front of each photo's own name:

  ```
  kitchen.jpg   →  [01] kitchen.jpg
  deck.jpg      →  [02] deck.jpg
  IMG_4410.jpg  →  [03] IMG_4410.jpg
  ```
- The 2-digit prefix increases to match the total photos in the folder, so the order always sorts right.
- A name typed in the **Name** box changes the name of all photos or just those selected. Type `beach day`, and the selected become `[05] beach day.jpg`, `[06] beach day.jpg`… while the others keep their own names. Every photo still gets its number. The box empties after each relabel, ready for the next group.
- Relabeling again replaces the earlier number, whatever its width. Only photos whose name changes are renamed. Other numbering styles (`3-bedroom.jpg`, `1. view.jpg`) are kept as part of the name.
- You confirm a list of `old → new` names before anything changes.
- Deleted photos go into a `deleted` subfolder.
- Undo reverses reordering, deleting and relabeling, including the changes on disk, and redo applies them again, until you close the page, choose another folder or press the refresh button. Undo and redo select the photos they changed and scroll to them.
- The order you arrange is kept only on screen until you relabel. Photos you moved show their name on a blue strip until then (or until the order matches the names again). The refresh button keeps the order and the strips; closing or reloading the page, or choosing a folder, asks first.
- While files are being moved or a folder is read, the page ignores the mouse and keyboard; if that takes more than a moment the toolbar dims and **Busy** flashes on *Choose folder…*. Busy also flashes while photos are still loading, but then you can keep working.
- Double-click a photo to view it large.
- Drag a photo out to a folder or another app to copy it there under its real name. Files dragged in from outside are refused.
- Light or dark, following your computer's appearance setting.
- Changed photos in Finder or File Explorer while the page is open? Double-click an edited photo to refresh it; the refresh button re-reads the whole folder, keeping your order (new photos go at the end).

## Safe and private

- Nothing on disk changes until you relabel or delete, and both ask first. Only file names change; metadata stays intact.
- Nothing leaves your computer. It's a single web page with no uploads, installs or dependencies.
- A relabel never renames a file onto another photo's name, also when names differ only in capitals (Mac and Windows treat `House` and `house` as the same name). Neither a relabel nor an undo replaces a file added in Finder or File Explorer since the folder was read.
- If a file can't be moved (because the folder was changed outside the page, say), the change stops there, the error names the photo, and the folder is read again so the page shows what's on disk.

## How to run

- **Online:** open [Photo Sorter](https://krosenfe1d.github.io/photo-sorter/photo-sorter.html) in any Chromium-based browser. Only the page is downloaded; your photos stay on your computer.
- **Offline:** download [`photo-sorter.html`](photo-sorter.html) (the download button on that page) and open it in any Chromium-based browser. If another browser is your default, right-click the file and choose *Open With* (Mac) or *Open with* (Windows), or drag it onto a Chrome window.

Then click **Choose folder…**. The **?** button explains the rest.

## For developers

This was refined over the course of two days, iterating with Claude Code.

### How it works

Everything is in [`photo-sorter.html`](photo-sorter.html): about 450 lines of HTML, CSS and JavaScript, with no server, libraries or build step. The browser does almost all the work, using features that once needed a desktop app:

- **Folder access**: the [File System Access API](https://developer.mozilla.org/docs/Web/API/File_System_API) opens a folder (read-only at first; write permission is asked only when you relabel or delete). Each file handle can be renamed or moved in place with `handle.move()`, so files never leave the folder and are never rewritten.
- **The page is the data**: each photo is a card element holding its file handle. The order of the cards *is* the photo order, and CSS classes mark the selection and the photos moved since the last relabel, so there are no arrays to keep in sync.
- **Numbering**: a CSS counter numbers the cards, so numbers update by themselves after every move or delete.
- **Animation**: the View Transitions API slides photos to their new places after a drop, delete or undo.
- **Built-in elements**: native drag and drop for reordering; `<dialog>` for the large viewer (Esc or a click outside closes it); `popover` with anchor positioning for the help panel; CSS `light-dark()` colours for dark mode.
- **Undo and redo**: every change records a step that reverses it, including the renames and moves on disk. Running a step returns its opposite, so undo and redo share the same code.
- **Renaming safely**: a file whose name another photo is about to take first steps aside to a temporary name no other file has, so no file is ever renamed onto a name another file still has (compared ignoring capitals, as Mac and Windows do). The folder is listed first, so a file added outside the page that already has a new name stops the relabel before anything moves. Then each file takes its new name, six at a time, and its caption updates as it does.
- **One rule for failures**: if a file move fails, the page reads the folder again instead of tracking half-done changes, so what you see always matches the disk.

### Built for big folders

A thousand large phone photos are several gigabytes, far more than a page can hold or draw at full size. What keeps it quick:

- **Cards first, photos after**: a card for every photo appears as soon as the folder is listed, so you can start arranging at once. The photos fill in from the top. **Busy** shows meanwhile, without locking the page; only a relabel or delete waits for the photos to finish.
- **In parallel**: photos load, and files are renamed, six at a time. Most of the time is spent waiting on the disk and the image decoder, and decoding runs off the page's main thread, so the page stays responsive while a big folder loads.
- **Small thumbnails, decoded once**: each photo is decoded a single time and shrunk to a WebP just big enough for the largest card on your screen, kept in memory. Drawing full-size photos in the cards made scrolling stutter. WebCodecs' `ImageDecoder` is asked for a reduced size, so a big JPEG is decoded at a half, quarter or eighth of its pixels instead of all of them. The full file is used only by the viewer and for drag-out, read from disk when needed, never copied into memory.
- **Animate only what's visible**: Chrome snapshots every element that takes part in a view transition. With all cards taking part, a move in a large folder froze the page for seconds, so only the cards on screen slide.
- **Nothing rebuilt**: cards are made once. A move just moves card elements, the numbers come from a CSS counter, and a relabel updates only the names that change.
- **Fast, safe renames**: only files whose name changes are renamed, and only files whose name another photo needs step aside to a temporary name first.
- **Numbers that keep sorting**: the prefix grows with the folder (`[01]`, `[001]` from 100 photos, `[0001]` from 1,000), so names sort in order everywhere.

End-to-end tests drive the page in headless Chromium with a simulated folder of six images:

```sh
pip install playwright && playwright install chromium
python tests/test_sorter.py
```

## Good to know

- A name that already starts with a number in brackets (`[2] beds.jpg`) loses it on the first relabel, because it looks like an earlier relabel's number. Other numbering is kept as part of the name, so `3-bedroom.jpg` becomes `[01] 3-bedroom.jpg`. The same goes for names numbered by the first published version of Photo Sorter: `01-kitchen.jpg` becomes `[01] 01-kitchen.jpg`. The confirm list shows every new name before anything changes, and undo reverses it.
- The refresh button (and the re-read after a failed file move) clears undo. Photos renamed in Finder or File Explorer lose their place and go to the end.
- If a relabel fails partway, some files can be left with `.tmp-` in front of their names. Relabeling again repairs them. Closing the tab during a relabel can do the same, without a warning.
- A photo edited in another app keeps its old thumbnail until you double-click it or press refresh.
- The help panel is tall, so it's cut off in short windows.
- The blue bar for Option/Alt-click appears only once the pointer moves, and disappears briefly after a move until the pointer moves again.
- Dragging photos from another Photo Sorter tab moves this tab's selected photos (see Planned improvements).
- Not tested on Windows: file locking (a photo open in another app can't be moved) and Alt-click (Alt on its own can open Chrome's menu).

## Planned improvements

### Merge photos across Photo Sorter tabs

Open two folders in two tabs and drag photos from one into the other, landing where you drop them: for example, to combine the best shots from two shoots into one listing folder. Issues to solve first:

- **Getting the file**: the receiving tab can't open the other tab's folder. A drag carries only the other tab's temporary link to the photo. When the page is opened as a file, Chrome probably keeps those links private to their tab; on GitHub Pages both tabs share one site, so it may work there. This needs testing before building, and the feature might work in only one of the two ways of opening the page.
- **Copy or move**: copying is safer, since the original stays where it was, but merging usually means moving, which would also change the other tab's folder and screen.
- **Name clashes**: a dropped photo may have the same name as one already in the folder, so it needs a free name, as deleted photos get in the `deleted` folder.
- **Undo**: adding a photo needs its own undo step, probably moving the copy to `deleted`.
- **Several photos at once**: a drag out of the page carries one photo, so dragging a selection needs another way to pass the files.
- **Today's behaviour**: a drag from another tab is treated as this tab's own, and dropping it moves this tab's selected photos. The feature would replace that.

Dropping files from Finder or File Explorer could work the same way, with the same issues except the first: those drops carry the files themselves.