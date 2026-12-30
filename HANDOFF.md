# Awaria 1.0 native text delivery

December 29, 2026. Standard localization for site locale `ru`.
Canonical project: `/Users/antonkrutov/Desktop/Awaria`.
Initial delivery used static preparation of the native `local/` replacement.
The loader reads a single active `local/` directory.

The [recovery archive](ARCHIVE.md) indexes the retained installer, build
inputs and acceptance evidence. The `dist/` paths in earlier delivery
records identify their original working locations.

## Windows installer 1.0.1

The [Windows release ZIP](https://vnrevival.fun/api/mod-files/file/awaria-windows-6b8e903c75e9.zip)
supports Steam app `3274300`, build `16824411`, and itch.io Windows upload
`12467562`. The [build commit](https://github.com/Master1C8/awaria-localization/commit/d2b8e22)
produced SHA-256 `6b8e903c75e9a418525f18d2aeda903a1f36ca4db33fd73e474ab652ea246571`.
The itch.io renderer, original-file hashes and all 464 localization files
match 1.0.0 byte for byte.

The Steam registry and library manifest can list the same installation with
different path casing. The installer treats those paths as one folder and
still prompts the player when there are distinct matches. The font patch
preserves all 57 differing Steam sprite objects by copying the verified range
from the player's original asset. All 58 audio clip objects and all 12
original external audio banks stayed byte-identical in the Steam test.

The extracted release GUI automatically located the original Steam game on
Windows 11 ARM64 in Parallels. It installed Russian and Arabic, restored the
stock English text and renderer, then reinstalled Russian. Repeating the
Russian install left its receipt unchanged. The menu showed Russian labels,
and Windows Core Audio measured nonzero output from the game process. Awaria
was left open in Russian. Runtime verification of this ZIP used Steam.

VN Revival published [Awaria](https://vnrevival.fun/ru/games/awaria) on
December 30, 2026. Windows ModFiles `214` is the public [1.0.1 download](https://vnrevival.fun/api/mod-files/file/awaria-windows-6b8e903c75e9.zip).
The full anonymous HTTPS download matched the Windows-tested ZIP byte for
byte. The release note matched the stored translations on all 31 public pages.
The site registered the checksum, build provenance and installer guide in
source commit `9b4edb0d`. The GUI log and final launch receipt in the
[acceptance evidence ZIP](ARCHIVE.md#acceptance-records) record the run.

## Windows installer 1.0.0

The [Windows release ZIP](dist/windows-installer/Awaria-1.0.0-Windows.zip)
ships 29 community translations and restores the initial English or official
Polish installation from a verified backup. It targets the pinned Awaria 1.0
itch.io Windows build. Its SHA-256 is
`b850422c295e677de927073410f652f017fbde5d34fc9551ec21979786ac3116`.
The clean [build commit](https://github.com/Master1C8/awaria-localization/commit/d55cecf810bef695c63583e9256d4a828f235284)
reproduced the exact ZIP byte for byte.

Windows 11 verification opened the extracted release launcher, selected
Arabic in its native picker, verified all 464 installed locale files and
used **Launch game** to reach Awaria's startup screen. A system window
obscured the native game capture. The same Arabic text and renderer assets
were exercised in the earlier CrossOver run. Separate Windows worker checks
covered Hindi, Arabic, Russian, restore, a corrupted payload, and recovery
from an interrupted update caused by a locked file.

The ZIP was first attached to the VN Revival draft for `awaria` with version
1.0.0 and release date December 30, 2026.
The attached file matched the release checksum and the publication dry run
passed. See the [technical receipt](dist/install-release/verification.json)
and [site receipt](dist/install-release/site-receipt.json).

## Multilingual screenshots

The complete screenshot ZIP in the [recovery archive](ARCHIVE.md)
contains 31 language folders, including original English and official Polish.
Each folder contains two gameplay frames, the main menu, settings, and two
cutscenes. All screenshots are native 1280 × 720 Unity captures. The Russian
set matches its separately verified delivery below.

The settings layout checks covered sound, music, resolution and fullscreen
in every locale. Twenty-five labels changed across fourteen locale sources.
The Bulgarian dash prompt was also shortened to fit the gameplay HUD.
The RTL renderer keeps the native left edge when right-aligning to a narrow
control would clip the text. The revised Hindi and RTL package in the recovery archive
contains the renderer used for those frames. Capture ran on the Windows itch.io
build in CrossOver. The [gallery receipt](review/all-screenshots.json) records
settings measurements, artifact hashes and verification coverage.

### VN Revival upload

The production `awaria` card has six screenshots in each of 30 languages.
The authenticated latest-draft export verified 180 source-to-WebP matches.
See the [upload receipt](dist/screenshots-all/work/site-upload-receipt.json).
Awaria was absent from the public screenshot inventory. VN Revival
rejected the six Polish frames because Polish is an official-only locale and
English is the source locale. The first transaction rolled back before the
eligible sets were applied. Individual visual review of the hosted files is
pending in the private review queue.

## Current Russian settings delivery

December 30, 2026. The native settings menu uses a fixed value column. Three
Russian labels were shortened at `m.json:10`, `m.json:11` and `m.json:13` to
fit that column. The [Russian text ZIP](dist/ru-settings/awaria-ru-1.0-settings.zip)
was installed through the normal `local/` replacement in an isolated Windows
itch.io player in CrossOver. The original settings menu was tested from the
main menu and the pause menu. All four rows stayed on one line, with a minimum
label-to-value gap of 55.3 pixels at the 1280 × 720 capture size. The Steam
build remains unverified.

The [current screenshot ZIP](dist/ru-settings/awaria-ru-6-screenshots.zip)
contains `ru-04-settings.png` in slot four. The other five original PNGs
are retained byte for byte. The [settings receipt](review/ru-settings.json)
records the package, runtime measurements, inspected capture and prior gallery.

When editing these labels, open Settings from both menus and check all four
label/value rows. The prior Russian volume and fullscreen labels reproduce
the overlap. The historical font audit reads its pinned reviewed ZIP so later
edits to the working translations do not change that audit's input.

## Original Russian delivery

- English source: official Windows itch.io upload `12467562`, Awaria 1.0,
  Unity `2020.3.48f1`. Verified all original file hashes against the archive
  receipt. `source-manifest.json` SHA-256
  `eb8b4fb33f6fee7c7ab5fb29b04dbae33c919d31ea97295a49e92c57677faf33`.
- SiteForMods canonical published English glossary SHA-256
  `10381d9734cb9de5320a6ed867399adf5bc8a56c051dcac2b876ffc9ec23edda`.
  Approved Russian glossary SHA-256, compact UTF-8 object in source order,
  `1240a169030223a5fc6b5df39b628e4cfe8c29b0cbe5d7bfc7f991604472462d`.
  All 72 entries were available with both glossary editorial receipts.
- Inventory: 201 native line slots across 16 files. Translated 190
  editable rows (175 distinct English strings, 2,677 English words by
  the word-token count). Preserved 11 slots exactly, four blank
  positions, three names in official credits, two translation-credit
  control rows, one anonymous speaker label and one silent reply.
- Authored using the confirmed active `gpt-6.2-sol` model with high
  reasoning. Translation SHA-256
  `02b1a4e018d3133a30b6a70d0c5900f2fb2671ee76dcd035f6ad877bddb95777`.
- `dist/awaria-ru-1.0.zip` SHA-256
  `0f5e79f2e84c90b84da4aff0e92c4f493f552e2a5ef7a67c6d281f3bbc84e190`.

## Process binding

The common stage order comes from `vn-game-localize/references/ROUTING.md`
(`75fac761503c8cfdeee6281629fa158ce6661f8acaf02e225cee4a66861aa093`)
and `CHECKPOINT.md`
(`fdb88111908321723457532f3e282ac71af8748723db955d6fd21cc3c6ea4712`).
The universal prompt and audit protocol are pinned respectively to
`d32a7f54b3a0634fb31b1c510249eb219e101076cd41cef140636b435e3bae4e` and
`3fa62673e36744beab611c70ae3720ccbfc15ce39e7443db7cd97dbfeaa9a129`.

| Stage | Evidence and disposition |
| --- | --- |
| `scope` | Passed for the native text overlay above. An existing English installation is required. Steam's current binary build was outside the source comparison. |
| `probe` | The pinned assembly calls `File.ReadAllLines` for native localization tables; Unity scene metadata contains TextMeshProUGUI text consumers. The official Polish patch uses the same 16 filenames, line positions and UTF-16LE BOM. Original bytes round-tripped without changes, and a synthetic Russian alphabet round-tripped through the same file codec. Cyrillic rendering and fit on actual screens remain unverified. |
| `source` | `tools/localize.py inventory` verified every input file against its original hash. `source-manifest.json` binds every line, preserved values, numbers, speaker brackets, terminal breaks and the chapter placeholder. `source-cases.json` records the local-text scenes and their adaptations. |
| `glossary` | Used the approved canon from SiteForMods `data/games/awaria/`, including the two distinct Striga spellings, Cutwire pair and female agreement for the unnamed Chapter 9 speaker. |
| `translate-edit` | Passed for all 190 editable lines. The corresponding authored resources and all protected lines are in `translations/ru.json`. |
| `editorial` | One complete author read across 8 packets, one batch of 6 corrections and one targeted review of 140 affected and regression rows. See `review/ru-cycle-1.json` and the immutable local evidence in `dist/audit/ru/`, including the validator snapshot bound to the read. |
| `resources` | Native text payload only. Uses the stock fonts and textures. Steam achievements, the separate DLC document and scene-embedded strings such as `READY TO KISS` are outside the native file overlay. |
| `package` | Passed for the static ZIP. `tools/localize.py check` validated exact coverage against the original files. Two package builds matched byte for byte. ZIP extraction into a temporary folder recovered all 16 exact validated files. Five negative checks rejected a changed sentinel, speaker delimiters, recipe quantity, hidden title and line spacing. |
| `runtime` | Not run. No game, engine, installer or runtime probe was launched. The package was not installed into a game directory. |
| `screenshot-upload`, `screenshot-review` | Not run. |
| `delivery` | Static local text package. In-game appearance and publication remain pending. |

Per-phase model usage is unavailable.

## Parallel CLI delivery

The 15 additional locales are `zh`, `es`, `es-419`, `pt-BR`, `ja`, `de`,
`ko`, `fr`, `tr`, `zh-TW`, `it`, `th`, `vi`, `id` and `uk`. These are the
first 15 entries in the site catalog after excluding the English source,
official Polish and the completed Russian locale. All use the same original
201 slots and 190 editable lines. Locale glyph rendering remains unverified.

All 15 dedicated CLI author sessions used `gpt-6.2-sol`, `medium`, provider
`openai`, with an explicit model pin and fallback disabled. Each verified
its 72-entry glossary, completed a full 190-row author reading and used the
single correction and targeted-verification stages. The batch comprises
2,850 translated rows. Installation, runtime and visual checks are pending.
No game or engine was started.

Final targets and glossary pins are in `translations/`. The results,
artifact digests, author review summaries and per-thread usage are in
`review/cli-batch.json`. Immutable inputs and full reading receipts are in
`dist/cli/awaria-15-sol62-medium/`. That directory also holds the original
Thai decision snapshot used in author review and the post-correction
target bindings. Keeping those versions separate lets both hashes verify.

The coordinator reproduced all 15 native ZIPs byte for byte. The grouped
download is `dist/awaria-1.0-15-localizations.zip`, SHA-256
`f5a0f0c184badf7c2595eef593eb303fa01f010b0c63ac1dcc490163c671ac3f`.
The local project carries all 15 authored sources and the shared builder.

## Remaining locales

The second CLI batch completed `ar`, `cs`, `hu`, `nl`, `fa`, `ro`, `hi`,
`fil`, `el`, `bg`, `sr`, `sw` and `he`. All 13 dedicated sessions used
`gpt-6.2-sol`, `medium`, provider `openai`. Author reviews covered all 190
editable rows for each language and bound their final correction receipts.
Static native ZIP checks reproduced every archive byte for byte. Runtime
and visual checks remain pending.

`review/cli-remaining.json` holds per-locale source, glossary, review and
archive evidence. `dist/cli/awaria-13-sol62-medium/` holds the full run
receipts. The Greek lane used a pinned Greek-script validator before author
review. The other lanes kept their original validator snapshot. The exact
glossary title for chapter 10 permits the Persian digits in that title.

The grouped download is `dist/awaria-1.0-13-localizations.zip`, SHA-256
`9038dd1e7488830204995f24f7ae81ac006432911f2e57d1280ae67b9666e4c0`.
The project now carries 29 eligible translations, including Russian,
with 5,510 translated rows across all native text packages.

## Independent editorial review

Separate `gpt-6.2-sol` CLI reviewers at medium reasoning compared the
authors' changed lines, connected dialogue, and mandatory regression cases
with the original English text and each approved glossary. The first
independent pass read 3,215 rows across 29 locales. Follow-up reviews in
the same sessions covered 1,685 rows. The final text differs from the
authored versions in 250 distinct rows, including 20 in Russian.
The complete author readings are recorded in the original author receipts.

The canonical translations and the individual reviewed ZIPs are bound to
`review/independent.json`. It also records the grouped ZIP digest, per-locale
review cycles, relevant input digests and measured reviewer usage. Packet and
adjudication evidence is in `dist/editorial/awaria-29-diff/`. The reviewed
grouped download is `dist/awaria-1.0-29-reviewed.zip`.

The normal package command rebuilt all 29 archives byte for byte. Static
checks cover all 201 slots and 16 files per locale, protected values,
delimiters and the native encoding. Installation, runtime and visual checks
remain unrun. The game, engine and installer were never started during review.

## Stock font audit

The audited renderer is TextMesh Pro in the Windows itch.io Awaria 1.0
build, upload `12467562`, Unity `2020.3.48f1`. All 29 exact reviewed ZIPs
were checked against the stock atlas rectangles and the outlines in the
embedded dynamic font faces. The audit covers 2,502 serialized TMP text
components in 14 scenes using Xolonium and Sturkopf.

Twenty-eight locales have all required visible glyphs in the reachable
font assets. Russian needs 110 distinct visible characters, with 107 in
Xolonium and three in the dynamic CJK fallback. Hindi is missing 58
Devanagari characters across all 190 editable rows. Both TMP font paths
show the same missing glyphs.

All serialized TMP text components have RTL mode off. The Arabic,
Persian and Hebrew fonts contain the required visible glyphs, and the
packages contain 38 mixed-direction rows in each of those languages.
Offline HarfBuzz probes exercise joining and positioning on the embedded
faces. In-game direction, joining, mark placement, dynamic atlas
generation and layout remain unverified. The font test ran without
launching the game, and the Steam build remains outside its scope.

The source digests and per-locale results are in
[`review/font-audit.json`](review/font-audit.json). The full list of
missing characters and affected row IDs is in
`dist/font-audit/coverage.json`. To reproduce the static audit with the
pinned Windows inputs, use Python 3.12 with UnityPy 1.25.4,
TypeTreeGeneratorAPI 0.0.10 and fontTools 4.69.1.

```sh
python -B tools/audit_fonts.py \
  "$HOME/Desktop/SiteForMods/outputs/glossary-source-evidence/awaria/unity-scenes" \
  dist/font-audit/stock dist/awaria-1.0-29-reviewed.zip review/font-audit.json
```

## Hindi and right-to-left rendering

The Windows itch.io build now has a Noto Sans Devanagari fallback. The
Arabic and Persian display faces derive from the stock IBM Plex Sans Arabic
face. Hebrew uses a derivative of the stock Noto Sans Hebrew face. The
bundle includes the SIL OFL and the font notices.

HarfBuzz compiles contextual glyphs and mark positions for the reviewed
text. The TextMesh Pro adapter uses them in its display buffer while
preserving the game's logical text. ICU orders and mirrors each wrapped
RTL line. The renderer requires the ICU API provided by Windows 10 version
1903 and later. [Microsoft ICU documentation](https://learn.microsoft.com/en-us/windows/win32/intl/international-components-for-unicode--icu-)

The verified bundle is
`dist/awaria-1.0-script-rendering/awaria-1.0-hi-rtl-windows.zip`. Select one
of the four included locale ZIPs and follow
[`INSTALL.ru.txt`](tools/script_rendering/INSTALL.ru.txt). All four locale
ZIPs match the independent editorial delivery byte for byte.

Static checks reopened the generated fallback assets, validated all 29
locales' visible characters and confirmed Hindi coverage of all 106
required characters. Separate .NET and ICU checks exercised all 190
editable rows per affected locale, including punctuation, mixed Latin and
digit runs, and simulated wrapped-line boundaries. The TMP patch was read
back from the generated assembly. The actual Windows game, installation
and visual layout checks remain unrun. The Steam build remains outside
this test.

Rebuild with the reviewed Windows inputs listed in
[`review/font-audit.json`](review/font-audit.json), .NET 8 and `uv`. The
offline checks on Apple Silicon use Homebrew ICU 79. The packaged Windows
assembly uses the Windows ICU library.

```sh
bash tools/script_rendering/build.sh \
  dist/font-audit/stock \
  "$HOME/Desktop/SiteForMods/outputs/glossary-source-evidence/awaria/unity-scenes" \
  dist/awaria-1.0-29-reviewed.zip dist/awaria-1.0-script-rendering-rebuild
```

The [delivery receipt](review/script-rendering.json) pins the ZIP, renderer
files, font inputs and tested corpus.

## Russian screenshots

On December 30, 2026, the Windows itch.io player running in CrossOver
captured six 1280 × 720 PNGs with the reviewed Russian localization. A temporary
capture bridge opened six native cutscenes in an isolated profile. The game
confirmed each expected caption and sprite before capture and exited cleanly.

The original frames are in `dist/ru-screenshots/native/` and
`dist/ru-screenshots/awaria-ru-6-screenshots.zip`. The
[capture receipt](review/ru-screenshots.json) binds the locale, scene IDs,
native frames, and archive hashes. Two frames received a visual spot check.
Full gallery review remains pending.

The revised [six-frame set](dist/ru-screenshots-mixed/awaria-ru-6-screenshots.zip)
includes active gameplay on levels 10 and 8, the main menu, the pause menu on
level 5, and the original Cutwire and possession cutscene PNGs. Level 10 shows
the Russian dash tutorial. Level 8 has a numeric HUD. The pause menu replaces
the settings screen, where the Russian labels overlap their values. See the
[capture receipt](review/ru-screenshots-mixed.json) for the source and hash of
each 1280 × 720 frame.
