# uwResources

This repository holds unfoldingWord®'s translation helps converted into **Paratext projects** by The Free Bible Foundation (TFBF): the Notes, Academy, Words and Questions, the ULT and UST, and two searchable dictionaries. Translators can read them next to their own text in Paratext, with links that scroll and open the right verse or article.

![The projects in Paratext at 1 Corinthians 13:5](docs/paratext-overview.png)

*1 Corinthians 13:5 in Paratext.*
- *Left: en_ult (top) and en_ust (bottom).*
- *Middle: en_utn, with the note's ULT phrase and its Greek / transliteration / ULT / UST interlinear (top), and en_utq's questions and answers (bottom).*
- *Right: the Translation Words dictionary at "love, beloved" (top) and the Translation Academy dictionary at "Abstract Nouns" (bottom).*

- **Using the projects in Paratext:** see [For translators and teams](#for-translators-and-teams). You don't need anything from this repository.
- **Building or updating them:** see [For maintainers](#for-maintainers).

## What's here

| Folder | Paratext project | Contents |
|---|---|---|
| [`en_utn/`](en_utn/README.md) | en_utn | **Translation Notes.** For each verse: the ULT phrase each note is about, a Greek/Hebrew interlinear (with transliteration, ULT and UST), the note, alternate translations, and links to Translation Academy. 61 books. |
| [`en_uta/`](en_uta/README.md) | en_uta | **Translation Academy.** Articles on translation, checking and process, one article per chapter, with linked tables of contents. |
| [`en_utw/`](en_utw/README.md) | en_utw | **Translation Words.** Key terms, names and other terms, one article per chapter. |
| [`en_utq/`](en_utq/README.md) | en_utq | **Translation Questions.** Comprehension questions and answers under each verse. |
| [`en_ult/`](en_ult/README.md) | en_ult | **unfoldingWord® Literal Text** (ULT), with the word-alignment layer removed. |
| [`en_ust/`](en_ust/README.md) | en_ust | **unfoldingWord® Simplified Text** (UST), with the word-alignment layer removed. |
| [`en_uta_d/`](en_uta_d/README.md) | en_uta_d | Translation Academy as a **dictionary**: an index, search, links between articles, and verse links. |
| [`en_utw_d/`](en_utw_d/README.md) | en_utw_d | Translation Words as a **dictionary**: an index, search, and 5,000+ verse links. |
| [`tools/`](tools/README.md) | | The pipeline that builds, checks, installs and exports all of the above. |

Each project folder holds the validated build of that project. Its README names the exact unfoldingWord release and commit it was built from. Comparing a folder between two commits shows what changed between unfoldingWord releases.

Currently built from unfoldingWord's **v92** release. 1 and 2 Chronicles, Isaiah, Jeremiah and Ezekiel are not yet released by unfoldingWord. The ULT, UST and notes will include them once they are.

---

## For translators and teams

The projects are shared through **Paratext Send/Receive**, not downloaded from here.

1. **Ask a TFBF administrator** to add you to the projects. Observer is enough for reading.
2. In Paratext, use **Send/Receive** to receive all eight projects. The links between them only work when you have the whole set.
3. Open en_utn next to your translation in the same scroll group. Click a "(See: …)" link to open the Translation Academy article.

**Requirements:**
- **Paratext 9.2 or later.** Tested with 9.5; the dictionaries need 9.2+.
- **Fonts:** Charis SIL, plus a font with Hebrew, e.g. SBL Hebrew or Ezra SIL, for the Hebrew interlinear rows.

**Tips:**
- **Dictionaries:** use the index on the left, or search (try "Metaphor", "faith" or "bear"). Verse links scroll the Bibles in your scroll group.
- **Corrections:** please don't edit these projects. They're regenerated from unfoldingWord's releases, and a local edit blocks the next update. Use a project note, or open an issue in this repository.

---

## For maintainers

### What you need

| | Notes |
|---|---|
| Windows with **Paratext 9** installed | The builds read Paratext's `eng.vrs` and `usfm.sty` from the projects folder (default `C:\My Paratext 9 Projects`). |
| **Python 3.12+** | Standard library only; there's nothing to `pip install`. |
| **Git** | Plus Git Bash or PowerShell. |
| Node.js 20+ *(optional)* | Only for the cross-check against unfoldingWord's `tsv-quote-converters`. |
| Administrator role on the projects | Needed to Send/Receive the results to the team. |

### Set up

```bash
git clone git@github.com:tfbf/uwResources.git
cd uwResources/tools
python -I -X utf8 tool/build.py fetch                 # download the pinned unfoldingWord releases into tools/sources/
python -I -X utf8 -m unittest discover -s tests        # 69 tests; all should pass
```

- **Why `-I -X utf8`:** `-I` runs Python isolated from local files and environment variables, and `-X utf8` makes the Windows console handle Greek, Hebrew and `ʼ` correctly. Always use both.
- **Config:** `tools/config/en.toml` holds the pinned releases (`[sources]`), the Paratext project names and paths, and the books to build. If your Paratext projects folder isn't `C:/My Paratext 9 Projects`, change the `paratext = …` paths there.
- **Optional cross-check:** run `cd crosscheck && npm ci --ignore-scripts && cd .. && python -I -X utf8 tool/crosscheck.py TIT RUT`. It compares our quote matching with unfoldingWord's own tool.

### Create the Paratext projects (first time only)

The build fills existing projects; it doesn't create them. Create these in Paratext, all English, USFM 3, English versification:

| Project | Type | Notes |
|---|---|---|
| en_utn | Standard | Register it; it's the base of the auxiliary projects. |
| en_uta, en_utw, en_utq | Auxiliary of en_utn | No separate registration needed. |
| en_ult, en_ust | Standard | Register them. |
| en_uta_d, en_utw_d | Created by the installer | Paratext can't create dictionary projects; see [Dictionaries](#dictionaries). |

### Build, check, install, publish

Run everything from `tools/`. A build only writes to `tools/build/` and `tools/reports/`. Each install step **refuses while Paratext is running**, backs up the files it replaces to `tools/backups/`, and refuses to overwrite anything changed in Paratext since the last install.

```bash
# 1. build and check (each prints PASSED/FAILED and writes a report to reports/en/<tag>/)
python -I -X utf8 tool/build.py build          # en_utn   (all books; --books TIT,RUT for a few)
python -I -X utf8 tool/build_ta.py             # en_uta
python -I -X utf8 tool/build_tw.py             # en_utw
python -I -X utf8 tool/build_tq.py             # en_utq
python -I -X utf8 tool/build_bibles.py ult     # en_ult
python -I -X utf8 tool/build_bibles.py ust     # en_ust
python -I -X utf8 tool/build_dicts.py          # en_uta_d + en_utw_d

# 2. install into Paratext (close Paratext first)
python -I -X utf8 tool/build.py install
python -I -X utf8 tool/build_ta.py install
python -I -X utf8 tool/build_tw.py install
python -I -X utf8 tool/build_tq.py install
python -I -X utf8 tool/build_bibles.py ult install
python -I -X utf8 tool/build_bibles.py ust install
python -I -X utf8 tool/build_dicts.py install

# 3. publish the validated builds to the project folders here, then commit
python -I -X utf8 tool/export.py
cd .. && git add -A && git commit -m "Build from unfoldingWord vNN" && git push
```

4. Open Paratext, run Basic Checks on a few books, and **Send/Receive** all projects so the team gets the update.

### Updating to a new unfoldingWord release

1. Edit the tags in `tools/config/en.toml` (`[sources]`, e.g. `v92` → `v93`). Change only what unfoldingWord has released.
2. Run `python -I -X utf8 tool/build.py fetch`. It records the exact commits in `sources/lock.json`, and stops if a tag was moved upstream.
3. Build everything (step 1 above), then read the reports in `tools/reports/en/<tag>/`:
   - **Failures** must be fixed before installing. Usually it's a new upstream error, which goes into a rule file (below) with a reason.
   - **Warnings** are known upstream issues. Look at what's new.
   - **New and retired entries** in the chapter and key registries are listed. Review them in the git diff.
4. Install, export, commit, then Send/Receive (steps 2–4 above). On GitHub, the diff of the project folders shows exactly what unfoldingWord changed.

### Rule files (`tools/rules/`)

| File | What it controls |
|---|---|
| `apostrophes.toml` | How `’` becomes `ʼ` (word-medial apostrophes) and how word-final ones are decided. Each decision is listed in the en_utn report. |
| `tn_upstream.toml` | Notes whose Greek/Hebrew quote can't be matched upstream (by book and note ID). Any other unmatched quote fails the build. |
| `ta_upstream.toml` | Known errors in tA and tW: misspelled links, removed articles, corrupted text. Each is corrected or shown as plain text, and reported. |
| `article_chapters.tsv` | **Permanent** chapter number of every tA and tW article in en_uta and en_utw. Links depend on it, so never renumber. |
| `dict_keys.tsv`, `dict_key_overrides.toml` | **Permanent** dictionary entry names, plus qualifiers for words that would clash (e.g. "bear (animal)"). |
| `term_ids.tsv`, `issue_terms.toml` | The Figures of Speech term lists (on hold). |

### Dictionaries

en_uta_d and en_utw_d are Paratext **XML dictionary** projects (type `XmlDictionary`, like the KTOT demo project).

- **First install on a computer:** the installer creates one new dictionary per run. Run it, open Paratext once so it can set the project up, close it, and run it again for the second. Creating both at once fails with "Operating system seems to have locked a file".
- **Project settings, registration and users:** a dictionary has no Project menu of its own. Use the management page **en_utq → book XXF**: its links open each dictionary as a normal window, with a Project menu.
- ⚠️ **Never change a dictionary's project type.** Registering through that window once switched it to `Standard`, which broke the dictionary view and every link into it. If that happens, set `<TranslationInfo>` back to `XmlDictionary::` in its `Settings.xml` (with Paratext closed).
- **Editing:** Paratext 9.5 and 9.6 can't edit XML projects, so the dictionaries are generated, not edited. Translations should be made in the USFM projects (en_uta, en_utw), and dictionaries generated from them.

### Troubleshooting

| Message | What to do |
|---|---|
| `REFUSED: close Paratext first.` | Close Paratext completely and run the step again. |
| `REFUSED: … was changed after the last install` | Someone edited the project in Paratext, or a Send/Receive brought in changes. Compare the file with `tools/build/` and the backups in `tools/backups/`, and decide which to keep, before installing. |
| A build `FAILED` | Open the report in `tools/reports/en/<tag>/`. Each failure names its check (e.g. Q3 wording, QA2 link, QD1 entry) and the place. |
| Paratext: "Operating system seems to have locked a file" | Happens when two new dictionaries are installed at once. See [Dictionaries](#dictionaries). |
| Dictionary opens as an empty Bible, or its links break | Its project type changed to Standard. See [Dictionaries](#dictionaries). |

More detail on every transform and check is in [`tools/README.md`](tools/README.md) and [`tools/PLAN.md`](tools/PLAN.md).

## Licence

[CC BY-SA 4.0](LICENSE.md). The content is unfoldingWord® material (© unfoldingWord, [unfoldingWord.org](https://unfoldingword.org)), adapted for Paratext by TFBF volunteers. If you share or adapt it, keep this attribution and the same licence.
