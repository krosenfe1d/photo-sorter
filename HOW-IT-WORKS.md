# Photo Sorter for developers

This was refined over the course of two days, iterating with Claude Code.

## How it works

Everything is in [`photo-sorter.html`](photo-sorter.html): about 450 lines of HTML, CSS and JavaScript, with no server, libraries or build step. The browser does almost all the work, using features that once needed a desktop app:

- **Folder access**: the [File System Access API](https://developer.mozilla.org/docs/Web/API/File_System_API) opens a folder (read-only at first; write permission is asked only when you relabel or delete). Each file handle can be renamed or moved in place with `handle.move()`, so files never leave the folder and are never rewritten.
- **The page is the data**: each photo is a card element holding its file handle. The order of the cards *is* the photo order, and CSS classes mark the selection and the photos moved since the last relabel, so there are no arrays to keep in sync. Cards are made once; a move just moves card elements.
- **Numbering**: a CSS counter numbers the cards, so numbers update by themselves after every move or delete.
- **Animation**: the View Transitions API slides photos to their new places after a drop, delete or undo.
- **Built-in elements**: native drag and drop for reordering; `<dialog>` for the large viewer; `popover` with anchor positioning for the help panel; CSS `light-dark()` colours for dark mode.
- **Undo and redo**: every change records a step that reverses it, including the renames and moves on disk. Running a step returns its opposite, so undo and redo share the same code.
- **Renaming safely**: `move()` silently replaces a file that already has the target name, so only files whose name changes are renamed, and a file whose name another photo is about to take first steps aside to a temporary name no other file has (compared ignoring capitals, as Mac and Windows do). The folder is listed first, so a file added outside the page that already has a new name stops the relabel before anything moves.
- **One rule for failures**: if a file move fails, the page reads the folder again instead of tracking half-done changes, so what you see always matches the disk.

## Built for big folders

A thousand large phone photos are several gigabytes, far more than a page can hold or draw at full size. What keeps it quick:

- **Cards first, photos after**: a card for every photo appears as soon as the folder is listed, so you can start arranging at once. The photos fill in from the top. **Busy** shows meanwhile, without locking the page; only a relabel or delete waits for the photos to finish.
- **In parallel**: photos load, and files are renamed, six at a time. Most of the time is spent waiting on the disk and the image decoder, and decoding runs off the page's main thread, so the page stays responsive while a big folder loads.
- **Small thumbnails, decoded once**: each photo is decoded a single time and shrunk to a copy just big enough for the largest card on your screen, kept in memory: a JPEG for a JPEG photo (several times quicker to make than WebP), WebP for the others, which keeps transparency. Drawing full-size photos in the cards made scrolling stutter. WebCodecs' `ImageDecoder` is asked for a reduced size, so a big JPEG is decoded at a half, quarter or eighth of its pixels instead of all of them. The full file is used only by the viewer and for drag-out, read from disk when needed, never copied into memory.
- **Animate only what's visible**: Chrome snapshots every element that takes part in a view transition. With all cards taking part, a move in a large folder froze the page for seconds, so only the cards on screen slide.

End-to-end tests drive the page in headless Chromium with a simulated folder of six images:

```sh
pip install playwright && playwright install chromium
python tests/test_sorter.py
```

## Planned: merge photos across Photo Sorter tabs

Open two folders in two tabs and drag photos from one into the other, landing where you drop them: for example, to combine the best shots from two shoots into one listing folder. Issues to solve first:

- **Getting the file**: the receiving tab can't open the other tab's folder. A drag carries only the other tab's temporary link to the photo. When the page is opened as a file, Chrome probably keeps those links private to their tab; on GitHub Pages both tabs share one site, so it may work there. This needs testing before building, and the feature might work in only one of the two ways of opening the page.
- **Copy or move**: copying is safer, since the original stays where it was, but merging usually means moving, which would also change the other tab's folder and screen.
- **Name clashes**: a dropped photo may have the same name as one already in the folder, so it needs a free name, as deleted photos get in the `deleted` folder.
- **Undo**: adding a photo needs its own undo step, probably moving the copy to `deleted`.
- **Several photos at once**: a drag out of the page carries one photo, so dragging a selection needs another way to pass the files.
- **Today's behaviour**: a drag from another tab is treated as this tab's own, and dropping it moves this tab's selected photos. The feature would replace that.

Dropping files from Finder or File Explorer could work the same way, with the same issues except the first: those drops carry the files themselves.