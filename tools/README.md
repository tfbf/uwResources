# utn: unfoldingWord Translation Notes for Paratext

Converts unfoldingWord's TSV Translation Notes (en_tn) into the Paratext project **en_utn**. Each note gets:

- its ULT phrase as a heading
- a 4-row interlinear table: Greek/Hebrew, transliteration, ULT, UST
- the explanation, with tA references
- the alternate translations

See `PLAN.md` for the decisions behind this and the full list of quality measures.

This folder is the pipeline of the [uwResources](../README.md) repository; it was called `utn/` before December 2026. After building and installing, `python -I -X utf8 tool/export.py` copies each validated project into its sibling folder (`../en_utn/`, `../en_uta/`, …).

## Run (from this folder)

```
python -I -X utf8 tool/build.py fetch      # download pinned sources (config/en.toml) into sources/, record commits
python -I -X utf8 tool/build.py build      # render + validate -> build/en/en_utn/ and reports/en/<tag>/build_report.md
python -I -X utf8 -m unittest discover -s tests      # golden + mutation tests
python -I -X utf8 tool/crosscheck.py TIT RUT        # compare ULT phrases with unfoldingWord's tsv-quote-converters
python -I -X utf8 tool/build.py install    # copy a PASSED build into Paratext (Paratext must be closed)
python -I -X utf8 tool/build_fos.py        # Major/All Figures of Speech term lists -> build/en/termlists/
```

**Whole Bible (en_tn v92, 61 books; 1CH, 2CH, ISA, JER and EZK are not released yet).**
- Psalm titles (`3:front`) are verse 0: their ULT line and notes come after the chapter introduction, before `\v 1`.
- A note on a list of verses (`5:1,3,8,12`) sits at the first verse and resolves across all of them.
- **`rules/tn_upstream.toml`** lists the 13 notes whose quote does not match UHB (Ketiv/Qere, or no ULT alignment). They are entered as "BOOK id", because note IDs repeat across books. Any other unresolved quote fails the build, and a listed note that does resolve fails as stale.
- In 2 Corinthians 13 the ULT has 13 verses and English versification has 14. The notes follow the ULT numbering, so 13:14 has no ULT line (reported as Q5).

**tW in Paratext (`en_utw`, auxiliary of en_utn).** Build it with `python -I -X utf8 tool/build_tw.py`, then `tool/build_tw.py install`.
- Books: XXA = Key Terms (190), XXB = Names (355), XXC = Other Terms (408).
- Each book's contents list is alphabetical by letter.
- Bible references are plain text. tA links go to en_uta, and links between tW articles stay inside en_utw.
- `tool/build_ta.py` and `tool/build_tw.py` are shortcuts for `tool/build_articles.py ta|tw`.
- `rules/ta_upstream.toml` also lists upstream tW problems: 59 removed articles that are still linked, a letter-case typo, and one corrupted character.

**tA in Paratext (`en_uta`, auxiliary of en_utn).** Build it with `python -I -X utf8 tool/build_ta.py`, then `tool/build_ta.py install` (Paratext closed).
- Books: XXA = Translation Manual, XXB = Checking Manual, XXC = Introduction and Process Manuals.
- Each article is one chapter. Each book starts with a linked table of contents in tA's own order.
- Links use chapter references (`prj:en_uta XXA 158:1`), because Paratext 9.5/9.6 don't support anchors.
- **`rules/article_chapters.tsv`** fixes every tA and tW article's chapter permanently. New articles are appended at the end of their book; removed ones keep a "retired" chapter.
- **`rules/ta_upstream.toml`** lists known upstream errors (a typo'd link, a missing article). They are corrected or shown as plain text, and reported. Any other broken link fails the build.
- **Checks:** QA1 (every article exactly once), QA2 (every link lands on an existing chapter), QA3 (wording unchanged), plus the en_utn line checks.
- **Literal backslashes** in tA text (USFM samples such as `\c 1`) are shown as `＼`, so Paratext never reads them as markers.

**tA and tW as XML dictionaries (`en_uta_d`, `en_utw_d`).** Build with `python -I -X utf8 tool/build_dicts.py`, then `tool/build_dicts.py install` (Paratext closed).
- These are Paratext dictionary projects (type XmlDictionary, like KTOTxml): one entry per article, an alphabetical index, and Paratext's search. They are for browsing and searching. en_utn's links still go to en_uta and en_utw, because a USFM project can't link to a dictionary entry (tested in Paratext 9.5).
- Links inside the dictionaries:
  - articles: `prj:en_utw_d,faith`
  - Bible verses: `GEN.1.1`, which scrolls the windows in your scroll group
  - citations labelled UST: `prj:en_ust,GEN.1.1`
  - Open Bible Stories, the five unreleased books and other versions (ESV/ASV) stay plain text.
- **Entry keys:**
  - tA: the title. tW: the title term that matches the file name, otherwise the first term ("worship", "Abraham").
  - Clashes and titles with commas get a qualifier in `rules/dict_key_overrides.toml`.
  - `rules/dict_keys.tsv` fixes every key permanently, like the chapter registry.
- **Checks:**
  - QD1: every article is one entry, and the index matches
  - QD2: every link lands on an existing key or verse
  - QD3: the wording is unchanged (XML text vs Markdown text)
  - QD4: well-formed XML, NFC, no leftovers
  - QD5: keys contain no comma and are unique
- The installer writes Settings.xml only when the project is new, so registering the dictionary in Paratext later is never undone.
- The Markdown conversion and upstream fixes are the same as for en_uta and en_utw: `articles.Converter`, `build_articles.load_articles`.

**tQ in Paratext (`en_utq`, auxiliary of en_utn).** Build it with `python -I -X utf8 tool/build_tq.py`, then `tool/build_tq.py install` (Paratext closed).
- Every verse of eng.vrs is present, so en_utq scrolls with the Bible. Each question is `\zq …\zq*` (with its `\zid`), and its response is a `\pi1` paragraph.
- A question on several verses sits at the first one, with its Reference shown as `\zrg 1:1-3\zrg*`.
- **Checks:** T1 (every question exactly once), T2 (wording unchanged), T3 (at the right verse, with the right range label), T4 (Reference exists in the versification), T5 (chapters and verses complete), T6 (TSV order kept), plus the en_utn line checks.
- `build_tq.py TIT RUT` is a dry run and can't be installed.

**ULT and UST as plain Bibles (`en_ult` and `en_ust`, standard projects).** Build with `python -I -X utf8 tool/build_bibles.py ult|ust`, then `… ult|ust install`.
- Only the alignment layer is removed (`\zaln-s/e`, `\w …|x-…\w*`, `\ts\*`). Headings, footnotes, Psalm titles, poetry, `{supplied words}` and verse bridges are kept. The ULT front matter becomes `A0FRT`.
- The only text change is APOS-1 (word-medial ’ → ʼ).
- **Checks:** B1 (plain text identical to the source, word boundaries included), B2 (same chapters and verses), B3 (no alignment leftovers), B4 (balanced footnotes and character styles), plus known markers, NFC, characters and eng.vrs coverage. As in en_utn, 2CO 13 has 13 verses against eng.vrs 14.

To try the term lists on a few books, run `build_fos.py TIT RUT`. That is a dry run and does not change the ID registry.

**Term IDs** (`rules/term_ids.tsv`) work like SIL's lists. A word used as a figure in only one category gets a plain Id (`חֶסֶד`); a word used in several gets numbers (`בַּיִת-1`, `בַּיִת-2`, …), and the Category column tells them apart.

Paratext stores a team's renderings under the term Id, so these rules hold:
- An Id, once given, never changes and is never reused.
- A figure that disappears in a later release is marked *retired*.
- A new figure gets the next free number.

Review the registry's diff in git before committing a new uW release.

`build --books TIT,RUT` overrides the book list in the config.

To check how a single note resolves, run `python -I -X utf8 tool/inspect_quotes.py ROM e7eu`.

## Layout

| Path | What |
|---|---|
| `config/en.toml` | pinned source versions, target project, books |
| `tool/utnbuild/` | `fetch` · `bible` (USFM and alignment) · `quotes` · `notes` (TSV, Markdown) · `translit` · `render` · `validate` · `pipeline` · `install` |
| `paratext/custom.sty` | the project's custom styles (source of truth): `\zid \zqh \zol \ztl \zgl \zus` |
| `sources/` | downloaded releases (read-only) + `lock.json` (commit SHAs) |
| `build/en/en_utn/` | generated Paratext files; `build/en/install_record.json` = what was installed |
| `reports/en/<tag>/` | build report; `crosscheck/` holds the differential-test output |
| `backups/en_utn/<time>/` | project files replaced by each install |
| `crosscheck/` | Node package pinned to `tsv-quote-converters` 1.2.0 (installed with `--ignore-scripts`) |
| `design/` | format options and prototypes from the design phase |

## Documented transforms

The only changes made to the note text are these; the Q3 check confirms nothing else changed.

| Source | Output |
|---|---|
| `**x**` | `\zbd x\zbd*` (custom bold style that Paratext's checks skip) |
| `[alt]` | “alt” |
| `[text](../03/15.md)` | text |
| `[[rc://*/ta/…/slug]]` | `\jmp <tA title>\jmp*` |
| `[[rc://*/tw/…]]` | `\jmp <tW title>\jmp*` |
| SupportReference | appended as *(See: <tA title>)* |
| `\n` in a note | new paragraph |
| `Alternate translation:` (if it appears once) | its own table row |

Original-language words are shown without the invisible morpheme separator U+2060.

**Apostrophes** (`rules/apostrophes.toml`) are applied to the finished text, in a fixed order:

1. Listed exceptions.
2. **APOS-1**: a word-medial ’ becomes ʼ U+02BC (God’s → Godʼs).
3. **APOS-2**: ’ inside Greek/Hebrew and transliteration cells becomes ʼ (elision: κατʼ, katʼ).
4. **APOS-3**: a word-final ’ after a letter becomes a closing quote if an opening ‘ is still open on that line, otherwise ʼ (masters’ → mastersʼ, ‘You’ stays).

Every APOS-3 decision is listed in the build report for review, and wrong ones are fixed by adding an `[[exception]]` to the rule file. Q7 fails the build if any U+2019 is left between letters, which is the error Paratext reports as "Closing quote found as a word medial character". The tests run every example in the rule file.

In the ULT phrase heading, supplied words keep the ULT's `{braces}`, including at a phrase edge. uW's `tsv-quote-converters` drops those edge braces; this difference is intended and the cross-check reports it as `edge-braces`.
