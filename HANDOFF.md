# Awaria 1.0 Russian text delivery

December 29, 2026. Standard localization for site locale `ru`.
Canonical project: `/Users/antonkrutov/Desktop/Awaria`.
Delivery scope: native `local/` replacement. The owner requested
static preparation with no game launch. The loader reads a single active
`local/` directory.

## Sources and result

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
| `editorial` | One complete author read across 8 packets, one batch of 6 corrections and one targeted review of 140 affected and regression rows. See `review/ru-cycle-1.json` and the immutable local evidence in `dist/audit/ru/`, including the validator snapshot bound to the read. Independent review is pending. |
| `resources` | Native text payload only. Uses the stock fonts and textures. Steam achievements, the separate DLC document and scene-embedded strings such as `READY TO KISS` are outside the native file overlay. |
| `package` | Passed for the static ZIP. `tools/localize.py check` validated exact coverage against the original files. Two package builds matched byte for byte. ZIP extraction into a temporary folder recovered all 16 exact validated files. Five negative checks rejected a changed sentinel, speaker delimiters, recipe quantity, hidden title and line spacing. |
| `runtime` | Not run. No game, engine, installer or runtime probe was launched. The package was not installed into a game directory. |
| `screenshot-upload`, `screenshot-review` | Not run. |
| `delivery` | Static local text package. In-game appearance, independent editorial acceptance and publication remain pending. |

Per-phase model usage is unavailable.
