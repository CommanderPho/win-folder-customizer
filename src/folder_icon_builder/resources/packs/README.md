# Icon packs

Drop free PNG/ICO icon sets into this user data folder (or import via the app):

```
%LOCALAPPDATA%\FolderIconBuilder\FolderIconBuilder\packs\<pack-name>\
```

## One-click free packs

In the app, open the **Packs** tab and click **Download free packs**. That installs:

- [Lucide](https://lucide.dev) (ISC) — pinned release archive, SVG → 128×128 PNG
- [Bootstrap Icons](https://icons.getbootstrap.com) (MIT) — same flow

CLI equivalent:

```bash
fib packs download
fib packs download --force   # re-download even if already installed
```

Zips are cached under the app cache `pack_downloads/` folder. Packs land in `packs/Lucide` and `packs/BootstrapIcons`.

## Manual import

Recommended free sets:

- [Qlementine Icons](https://github.com/oclero/qlementine-icons) (MIT) — SVG; convert hot icons to PNG 128–256px
- [FolderArt default SVG icons](https://github.com/christianvmm/folderart) — small brand glyphs for folder overlays
- Any Material Symbols / Lucide PNG export

After copying files, run:

```bash
fib packs import path\to\icons --name MyPack
```

Overlays from packs appear under **Packs** in the icon browser. Icons extracted from folders are auto-added under **Extracted**.
