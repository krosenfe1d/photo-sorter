# Photo Sorter

Browse, re-order, and relabel a folder of photos.

I created this because I needed a simple visual tool to manipulate a folder of photos/images in place: change their order, set the new order by adding a number prefix to their file names, optionally give them a meaningful file name, and delete the ones I don't want. All without touching any metadata.

Numbered names keep the order everywhere: in Finder or File Explorer, on upload pages and in email. And meaningful file names are searchable in cloud photo platforms like Google Photos.

Tools like the macOS Photos app are too heavy: you import the photos into its library, arrange them in an album, then export new copies somewhere else, leaving duplicates to clean up (and, with iCloud Photos on, syncing them to all your devices along the way). Finder and File Explorer can number a batch of files, but only in their sorted order, not one you choose, so the fallback is typing numbers by hand. The small tools I found on GitHub either download a ZIP of copies or are full desktop apps, and they replace your names with `prefix_01`.

**[Open Photo Sorter](https://krosenfe1d.github.io/photo-sorter/photo-sorter.html)** — or download [`photo-sorter.html`](photo-sorter.html) and open it in Chrome or Edge.

## Details

- Shows the JPEG, PNG, WebP and GIF photos in a folder as a grid, in name order.
- Renaming puts the number prefix in front of each photo's own name:

  ```
  kitchen.jpg   →  01-kitchen.jpg
  deck.jpg      →  02-deck.jpg
  IMG_4410.jpg  →  03-IMG_4410.jpg
  ```
- A name typed in the **Name** box is used for all of them instead: `01-house.jpg`, `02-house.jpg`…
- From 100 photos on, the prefix has three digits (`001-`), so the order always sorts right.
- Renaming updates any prior number prefixes with their order changes. Any files that happen to have a number-dash prefix will also be renumbered (`3-bedroom.jpg` → `01-bedroom.jpg`); other styles (`1. view.jpg`) are kept.
- You confirm a list of `old → new` names before anything is renamed.
- Deleted photos go into a `deleted` subfolder.
- Undo reverses reordering, deleting and renaming, including the changes on disk, until you close the page, choose another folder or press ⟳.
- Double-click a photo to view it large.
- Drag a photo out to a folder or another app to copy it there under its real name.

## Safe and private

- Nothing on disk changes until you rename or delete, and both ask first.
- Only file names change; metadata stays intact.
- Nothing leaves your computer. It's a single web page with no uploads, installs or dependencies.

## How to run

- **Online:** open [Photo Sorter](https://krosenfe1d.github.io/photo-sorter/photo-sorter.html) in Chrome or Edge. Only the page is downloaded; your photos stay on your computer.
- **Offline:** download [`photo-sorter.html`](photo-sorter.html) (the download button on that page) and open it in Chrome or Edge. If another browser is your default, right-click the file and choose *Open With* (Mac) or *Open with* (Windows), or drag it onto a Chrome window.

Then click **Choose folder…**. The **?** button explains the rest.

## Requirements

A recent version of Chrome or Edge on a desktop or laptop. It needs the browser to open and rename files in a folder, which Safari, Firefox and phone browsers can't do. I've only tested it on a Mac; it should work on Windows.

## For developers

This was refined over the course of a day, iterating with Claude Code.

Everything is in [`photo-sorter.html`](photo-sorter.html): about 230 lines of HTML, CSS and JavaScript, no build step, no libraries.

End-to-end tests drive the page in headless Chromium with a simulated folder of six images:z

```sh
pip install playwright && playwright install chromium
python tests/test_sorter.py
```