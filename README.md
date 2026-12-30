# Awaria 1.0 native text patches

Translations of the sixteen native `local/` files shipped in
Awaria 1.0 for Windows. The packages follow the directory replacement
documented by the game's developer for the official Polish patch.
[Official Polish patch instructions](https://vanripper.itch.io/awaria-spolszczenie)

The package covers menus, dialogue, chapter briefings, and gallery text.
Scene-embedded labels, textures, Steam achievements and the separate DLC
document are outside the native `local/` package. The game and its assets
are available from the developer. [Official English release](https://vanripper.itch.io/awaria)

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

The 28 additional languages are recorded in `translations/locales.json`.
To check or package one of them, pass its explicit code, for example
`python3 -B tools/localize.py package dist/awaria-1.0-ja.zip --locale ja`.

The [independent review and archive digests](review/independent.json) cover
all 29 languages. The [Russian settings receipt](review/ru-settings.json) and
[multilingual gallery receipt](review/all-screenshots.json) record subsequent
menu updates and screenshot verification.

For Hindi, Arabic, Persian and Hebrew on the Windows itch.io build, use
`dist/screenshots-all/renderer/awaria-1.0-hi-rtl-windows.zip`. It includes
the renderer patch and four native text ZIPs. See the
[installation instructions](tools/script_rendering/INSTALL.ru.txt) and
[verification](HANDOFF.md#hindi-and-right-to-left-rendering).
