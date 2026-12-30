# Awaria recovery archive

The editable source is on `main` in `Master1C8/awaria-localization`. The
Windows installer serves all 29 community languages on Awaria 1.0. It
supports Steam build `16824411` and itch.io upload `12467562`. The accepted
installer was built from `d2b8e22a990776e251dd393821b2989d10683d8d`.
[Public Windows download](https://vnrevival.fun/api/mod-files/file/awaria-windows-6b8e903c75e9.zip)

The maintainer draft `storage-recovery-1.0.1` holds these files. Their exact
digests are in [archive.sha256](review/archive.sha256).

| File | Bytes | Purpose |
| --- | ---: | --- |
| `Awaria-1.0.1-Windows.zip` | 16,384,811 | Accepted Windows installer |
| `awaria-1.0-hi-rtl-windows.zip` | 16,001,182 | Pinned renderer, font data and licenses for the normal installer build |
| `awaria-1.0-29-reviewed.zip` | 331,836 | Reviewed text corpus pinned by the renderer source-build recipe |
| `awaria-31-languages-186-screenshots.zip` | 43,070,172 | Latest original PNG gallery and visual baseline |
| `Awaria-1.0.1-acceptance-evidence.zip` | 1,092,686 | Steam GUI evidence, gallery capture and upload receipts, and the published announcement artwork with its pinned image input |

## Restore and build

Use the canonical checkout on clean `main` at the exact GitHub branch revision.
The draft requires GitHub maintainer access. The verified build environment is
macOS arm64 with Python 3.9.6, Pillow 11.3.0, zlib 1.2.12, MinGW-w64 GCC 16.2.0
and GNU windres 2.47.20260726.

```sh
gh auth status --hostname github.com
git rev-parse HEAD
git ls-remote origin refs/heads/main
gh release download storage-recovery-1.0.1 \
  -R Master1C8/awaria-localization --dir dist/recovery
(cd dist/recovery && shasum -a 256 -c ../../review/archive.sha256)
python3 -B installer/build_windows.py dist/rebuild \
  --renderer dist/recovery/awaria-1.0-hi-rtl-windows.zip
```

The installer builder validates and packages 464 native tables and compiles
the Windows launcher. It embeds the current Git commit in
`vnrevival-release.json`, so compare each ZIP member with the accepted
installer when rebuilding from a later documentation revision. Expect the
same payload and launcher when using the pinned inputs and toolchain. Check
the rebuilt provenance against the current checkout.

The [native text packager](tools/localize.py) needs the editable locale files
and [source manifest](source-manifest.json) in Git. For an edit to the
renderer itself, use the [renderer recipe](tools/script_rendering/build.sh)
with the recovered reviewed text corpus and the stock files and Unity scenes
pinned in [font-audit.json](review/font-audit.json). Obtain the matching game
from the [developer's itch.io release](https://vanripper.itch.io/awaria).
The normal installer build uses the pinned renderer ZIP directly.

## Acceptance records

The release evidence records the Windows 11 Steam GUI run against the exact
public ZIP, including Russian and Arabic installation, restore, reinstall and
an unchanged repeat. The [handoff](HANDOFF.md) records the coverage of the
earlier itch.io tests. The [gallery index](review/all-screenshots.json) binds
all 186 original frames by SHA-256. Its companion evidence records the
hosted upload. The hosted visual review queue was prepared with 180 images
and remains pending. The queue, its state and its bound hosted inputs are
kept in place for that work.

The [gallery capture sources](tools/gallery) preserve the custom bridge and
its patcher. The [announcement sources](promotion) preserve the published
copy and compositor. Its pinned image and posted PNG are in the acceptance
evidence ZIP.
