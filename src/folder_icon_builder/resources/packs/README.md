# Icon packs

Drop free PNG/ICO icon sets into this user data folder (or import via the app):

```
%LOCALAPPDATA%\FolderIconBuilder\FolderIconBuilder\packs\<pack-name>\
```

Recommended free sets:

- [Qlementine Icons](https://github.com/oclero/qlementine-icons) (MIT) — SVG; convert hot icons to PNG 128–256px
- [FolderArt default SVG icons](https://github.com/christianvmm/folderart) — small brand glyphs for folder overlays
- Any Material Symbols / Lucide PNG export

After copying files, run:

```bash
fib packs import path\to\icons --name MyPack
```

Overlays from packs appear under **Packs** in the icon browser.
