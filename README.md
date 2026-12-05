# Photo Sorter

**Browse, re-order, discard and relabel large folders of photos — no app installed, runs locally in your browser**

I created this because I needed a simple visual tool to manipulate a large folder of photos/images in place: change their order, set the new order by adding a number prefix to their file names, optionally give them a meaningful file name, and delete the ones I don't want. All without touching any metadata.

Numbered names keep the order everywhere: in Finder or File Explorer, on upload pages and in email. And meaningful file names are searchable in cloud photo platforms like Google Photos.

It's built for big folders: a thousand or more photos at modern phone-camera sizes (12 to 48 megapixels) open instantly, stay smooth to scroll and drag, and relabel quickly.

Photo apps import your photos and export copies; Finder and File Explorer number files only in their own sorted order; the small tools I found make copies too, or replace your names with `prefix_01`.

## How to run

Open the GitHub-hosted **[Photo Sorter](https://krosenfe1d.github.io/photo-sorter/photo-sorter.html)**, or download [`photo-sorter.html`](photo-sorter.html) (GitHub's download button) and open it.

**Requires a Chromium-based browser** (Chrome, Edge…) on macOS, Windows or Linux, because it relies on Chromium's [File System Access API](https://developer.mozilla.org/docs/Web/API/Window/showDirectoryPicker). I've only tested it on macOS.

## What it does

- Shows the JPEG, PNG, WebP, AVIF and GIF photos in a folder as a grid. HEIC, TIFF and camera RAW files are counted, with a note on how to convert them.
- Reorder by dragging, or, in a big folder, by Option/Alt-clicking where the selected photos should go.
- Relabel puts a number in front of each photo's name, growing with the folder so names always sort in order:

  ```
  kitchen.jpg   →  [01] kitchen.jpg
  deck.jpg      →  [02] deck.jpg
  IMG_4410.jpg  →  [03] IMG_4410.jpg
  ```
- Give a group of photos a new name: `beach day` makes them `[05] beach day.jpg`, `[06] beach day.jpg`…
- Delete moves photos into a `deleted` subfolder.
- Undo and redo cover everything, including the changes on disk.
- Drag a photo out to a folder, an email or an upload page, and it arrives under its own name.

The **?** button in the page explains how.

## Safe and private

- Nothing leaves your computer. It's a single web page with no uploads, installs or dependencies.
- Nothing on disk changes until you relabel or delete, and both show the list of changes first. Only file names change; the photos and their metadata stay intact.
- No photo is ever overwritten: a relabel never renames a file onto a name another file has, even when the names differ only in capitals, or when the file was added in Finder or File Explorer after the folder was opened.
- Closing or reloading the page with an order you haven't relabeled yet asks first.

## More

- Planned: drag photos between two Photo Sorter tabs to merge folders ([details](HOW-IT-WORKS.md#planned-merge-photos-across-photo-sorter-tabs)).
- For developers: how it works, and how it stays quick with thousands of photos, in [HOW-IT-WORKS.md](HOW-IT-WORKS.md).
