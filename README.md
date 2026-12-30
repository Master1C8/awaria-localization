# Awaria 1.0 native text patches

Translations of the sixteen native `local/` files shipped in
Awaria 1.0 for Windows. The packages follow the directory replacement
documented by the game's developer for the official Polish patch.
[Official Polish patch instructions](https://vanripper.itch.io/awaria-spolszczenie)

The package covers menus, dialogue, chapter briefings, and gallery text.
Scene-embedded labels, textures, Steam achievements and the separate DLC
document are outside the native `local/` package. The game and its assets
are available from the developer. [Official English release](https://vanripper.itch.io/awaria)

See the [recovery archive](ARCHIVE.md) for the pinned build input, accepted
Windows installer and gallery evidence.

## Package from source

Run from the repository root with Python 3.9 or later.

```sh
python3 -B tools/localize.py check
python3 -B tools/localize.py package dist/ru-settings/awaria-ru-1.0-settings.zip
```

`translations/ru.json` is the editable Russian text. The builder checks
line indexes, exact protected values and text markers before writing
sixteen UTF-16LE files with BOM and original CRLF boundaries. The ZIP
includes [Russian installation instructions](Установка.txt).
See [current verification and scope](HANDOFF.md).

## Windows installer

The installer bundles all 29 community translations for Awaria 1.0 on Windows.
Extract the ZIP, run `Awaria Installer.exe`, choose a language, and click
**Install localization**. The installer keeps the original English or official
Polish files so **Restore original game language** can restore them.

The installer supports Steam build `16824411` and itch.io upload `12467562`.
The launcher is adapted
from the Project T.H.R.U.S.T. Windows installer at
`a2d2fe28e7121bfa279c159a2c673c4521f5d3a2`. The worker applies Awaria's own
native `local/` files and preserves the original files for rollback. It keeps
Steam's original sprite data when applying the font patch.

Build using Python with Pillow, 64-bit MinGW-w64, and the pinned Windows
renderer archive recorded in `review/all-screenshots.json`.

```sh
python3 -B installer/build_windows.py dist/rebuild \
  --renderer dist/recovery/awaria-1.0-hi-rtl-windows.zip
```

When refreshing the renderer, verify the original and patched Unity objects for
both editions. `installer/game-inputs.json` binds the Steam sprite copy range to
the exact original asset, renderer template and reconstructed asset. The range
must contain all edition-specific sprite bytes and leave the font changes and
audio references intact. The builder rejects a different renderer template.

For players, see [installer instructions](installer/INSTALL.txt).

The 28 additional languages are recorded in `translations/locales.json`.
To check or package one of them, pass its explicit code, for example
`python3 -B tools/localize.py package dist/awaria-1.0-ja.zip --locale ja`.

The [independent review and archive digests](review/independent.json) cover
all 29 languages. The [Russian settings receipt](review/ru-settings.json) and
[multilingual gallery receipt](review/all-screenshots.json) record subsequent
menu updates and screenshot verification.

For Hindi, Arabic, Persian and Hebrew on the Windows itch.io build, use
`awaria-1.0-hi-rtl-windows.zip` from the [recovery archive](ARCHIVE.md). It includes
the renderer patch and four native text ZIPs. See the
[installation instructions](tools/script_rendering/INSTALL.ru.txt) and
[verification](HANDOFF.md#hindi-and-right-to-left-rendering).
