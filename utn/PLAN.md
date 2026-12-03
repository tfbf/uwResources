# utn update: proposal

Status: proposal, waiting for decisions (see "Decisions needed"). Written 2026-11-28.

## 1. What exists today

**Paratext project `utn`** (`C:\My Paratext 9 Projects\utn`)
- Built in Feb 2016 from the old Door43 notes (ULB/UDB era). Registered, Public, shared through Send/Receive with many users.
- Format: `\c` / `\p` / `\v` (first verse of each chunk only), then one `\tr \tc1 <English phrase> \tc2 <note>` row per note.
- Leftovers in the content: `<b>…<b>` HTML, `(See: UDB)`, dead `[[en:ta:vol2:…]]` links.
- Missing or empty books: NUM, EZR, SNG and JER are empty; 2CH and COL are missing.
- History: 361 commits. Uma_Johnson made 107 of them (Jan–May 2024), mostly cleanup: removing dead tA links and deleting or fixing notes in LUK, MAT, 1SA and others. The last content edit was 2024-05-27.

**Related projects**
- `utnML` is a separate (Standard) project. It is a Malayalam translation of the *old* notes and covers 65 books.
- `utnHI` is an **Auxiliary project based on `utn`**. It has MRK and TIT in Hindi.
- Both follow the 2016 note structure. After the update they will no longer line up with `utn` note for note.

**No conversion code was found** on this machine. The 2016 import came from `C:\Users\dell\…\Open Paratext Resources\en_tn`, which is on an old computer. This plan therefore starts from scratch.

## 2. What uW publishes now

- `unfoldingWord/en_tn` **v92** (released 2026-11-18), checking level 3.
- One TSV file per book, with 7 columns: `Reference ID Tags SupportReference Quote Occurrence Note`.
- 91,778 notes in 61 books. All rows parse.
- **Not in the v92 release:** 1CH, 2CH, ISA, JER and EZK. All five exist as drafts on `master`, which is unreleased.
- Kinds of Reference values:
  - `c:v`: 90,467
  - `c:intro` (chapter introduction): 904
  - `front:intro` (book introduction): 61
  - `c:v-v` (verse range): 232
  - `c:front` (Psalm titles): 113
  - one odd value, `c:v,v,v,v`
- **Quote is now Greek or Hebrew, not English.** To show the English phrase, we have to compute it from **en_ult v92**, which is word-aligned. All 61 books in ULT v92 are aligned. 7,250 quotes have gaps in them (written with `&`). Occurrence can be 1, 2 or 3, or `-1` (every occurrence), or `0` (introductions).
- The Note column is Markdown:
  - `**bold**` (ULT words): 59k notes
  - `Alternate translation: [ … ]`: 79k
  - relative links such as `(../01/06.md)`: 14.7k
  - headings and lists: in introductions
  - `rc://*/ta/...` links: 556
- SupportReference holds the tA topic, for example `figs-abstractnouns`.
- **Indic sources already exist.** `translationCore-Create-BCS` publishes TSV tN for hi, te, kn, mr, gu, bn, or and ne, along with an aligned GLT for each language. They use **the same note IDs** as English. Coverage varies: hi has ACT only, and te has 25 books.

## 3. Proposed approach

The converter is driven by a config file per language. English is the first config. Each Indic language becomes another config later, and the code stays the same.

```
utn/
  PLAN.md
  README.md                how to run, what each check means
  tool/                    Python 3.12 package "utnbuild" (no network inside the converter)
    fetch.py               download a pinned release (tag + commit SHA recorded), verify the files
    tsv.py                 read and validate TSV rows
    gl_quote.py            Greek/Hebrew Quote + Occurrence  ->  GL phrase, using the aligned ULT/GLT
    md2usfm.py             Markdown note  ->  USFM (bold, links, headings, lists, tA titles)
    usfm_writer.py         put notes in order by book/chapter/verse, write Paratext files
    validate.py            every guardrail in section 4
    diff.py                report what changed between two releases, by note ID
  config/
    en.yaml                en_tn v92 + en_ult v92 + en_ta v92  ->  project utn
    (hi.yaml, ml.yaml, …   later: <lang>_tn + <lang>_glt  ->  utnHI, utnML, …)
  sources/<lang>/<repo>@<tag>/    downloaded data, read-only, kept out of git
  build/<lang>/<project>/         output to review before anything goes into Paratext
  reports/<lang>/<tag>/           validation report and change report for each build
  tests/                          test files, including a hand-checked golden set
```

How notes map to Paratext USFM:

| Source | USFM |
|---|---|
| `front:intro` | `\id \h \toc1-3 \mt`, then `\is1/\is2` headings, `\ip` paragraphs, `\ili` lists, all before `\c 1` |
| `c:intro` | after `\c N`: `\s1/\s2` headings, `\p` paragraphs, `\li` lists |
| `c:front` (Psalm titles) | after `\c N`, before `\v 1`, as table rows |
| `c:v` | `\v N` written **for every verse** in English versification, so the resource scrolls exactly in step; then one `\tr \tc1 <ULT phrase> \tc2 <note>` row per note |
| `c:v-v` | attached to the first verse of the range, with the range shown at the start of the note |
| `**x**` | `\bd x\bd*` |
| `[[rc://*/ta/man/translate/figs-x]]` and SupportReference | `(See: <tA title>)`, with titles taken from en_ta |
| `(../01/06.md)` links | plain reference text, such as `1:6` |

Other output rules:
- Encoding: UTF-8 without BOM, CRLF line endings, NFC normalisation. This matches the current files.
- Settings.xml: update BooksPresent, set Copyright to the correct CC BY-SA 4.0 attribution with the source versions, and keep the GUID, registry ID and versification unchanged.

**How the update gets into Paratext safely**
1. Do a Send/Receive first, so we start from the latest shared state.
2. Zip a copy of the project as well. Mercurial history already lets us roll back, and the zip is an extra copy.
3. Build into `build/en/utn`, then run every guardrail. A failed check stops the process.
4. Close Paratext and copy only the book files and Settings.xml into the project.
5. Open Paratext, run its Basic Checks, check a few passages yourself, then Send/Receive.

## 4. Quality measures and the guardrail for each

| # | Quality measure | Guardrail (automatic unless marked) |
|---|---|---|
| Q1 | Source is the real, intended release | Download by tag, record the commit SHA, check that the manifest version matches the tag, and record the file list and checksums in the build report |
| Q2 | No note lost or duplicated | Count notes per book in the TSV and in the USFM. Every TSV ID must appear exactly once in the output, checked by reading the USFM back in |
| Q3 | Note wording unchanged | Strip the markup from both the USFM note and the source Markdown, then compare them character for character after the documented changes. Any other difference fails the build |
| Q4 | Every note under the right verse, in order | Read the USFM back in and check that each note sits at its TSV reference and that the TSV order is kept within each verse |
| Q5 | Valid USFM that Paratext accepts | Only markers listed in usfm.sty/custom.sty; `\bd…\bd*` pairs balanced; chapters and verses in ascending order with none duplicated; every reference valid in English versification (anything out of range is listed, never dropped silently). **Manual:** Paratext Basic Checks for Markers, Chapter/Verse and Characters |
| Q6 | No conversion leftovers | Fail on any of these left in the output: `**`, `#` at the start of a line, `[[`, `rc://`, `](`, a literal `\n`, `<b>`, HTML tags, `&nbsp;` |
| Q7 | Characters intact | NFC check; flag any character outside the expected Unicode blocks (catches broken encodings); curly quotes, dashes, Greek and Hebrew pass through unchanged |
| Q8 | English quote phrase is correct | Report how many quotes resolved to a ULT phrase; unresolved ones fall back to the Greek/Hebrew text and are listed. **Differential test:** compare a sample of 1,000+ notes against uW's own JS quote library (`tsv-quote-converters`, run with Node 24, which is installed). **Golden set:** about 30 notes I check by hand (gaps with `&`, occurrence 2 and −1, Hebrew maqaf, verse ranges) |
| Q9 | tA references readable | Every SupportReference must resolve to a title in en_ta; anything unresolved is listed |
| Q10 | Same input gives byte-identical output | Build twice and compare the hashes |
| Q11 | Settings.xml stays valid | Only the intended fields change (diff shown); the GUID and registry ID stay as they are |
| Q12 | Existing work protected | Backup taken before writing; the tool will not write into `My Paratext 9 Projects` unless validation passed and the step is explicitly confirmed; Paratext must be closed |
| Q13 | Updates can be traced | Change report by note ID against the previous build (added, removed, changed). Next year's v93 update then shows translators exactly which notes changed |
| Q14 | Readable in Paratext | **Manual:** review 5 sample passages (a book introduction, a chapter introduction, a Psalm title, a verse range, a note with a gap) in Paratext's resource window |

## 5. Suggestions

1. **Put the note ID in the USFM** as a small custom character marker, defined in custom.sty, for example `\zid rtc9\zid*`. The Indic TSVs already use the same IDs, so later we can:
   - check translations against English note by note
   - report notes that are missing or out of date after an English update
   - rebuild `utnML` from its source without losing track
2. **For Indic languages, start from the BCS `<lang>_tn` TSVs** instead of translating in Paratext. The same converter then produces utnHI, utnTE and the others, with GL quotes from each language's aligned GLT. Notes that aren't translated yet can be filled from English (marked as such) or left out; that is a per-language setting.
3. **Make `utnHI` a Standard project generated from hi_tn, not an Auxiliary of utn.** As an Auxiliary its verse structure depends on utn, and this update will change that structure.
4. **Keep the code in git** in `utn/` (the folder is not a repo yet), so every build can be traced to a code version and a source tag.
5. **Tell the shared project's users before the Send/Receive**, especially Uma_Johnson. Their 2024 cleanups are on 2016 content that this update replaces completely.

## 6. Decisions (2026-11-28)

1. **Target:** a new Paratext project, **`en_utn`**, which you have created: USFM 3, Charis SIL 12, English versification, registry `uZ4MPFNus24k3ZcKJ`. The old `utn`, `utnHI` and `utnML` stay as they are.
2. **Released content only.** The 5 books missing from v92 (1CH, 2CH, ISA, JER, EZK) stay empty until uW releases them.
3. **Layout:** still open. All options are in the scratch book XXA of `en_utn` (a copy is in `design/format-options/94XXA_all_options.SFM`):
   - A: table
   - B: TN-style, adapted for uW
   - C: compact
   - D: B with an interlinear table for each note (Greek/Hebrew over ULT words, coloured with custom styles `\zol`/`\zgl`; Hebrew columns run right to left)

   **Leading candidate: Option D v2** (XXA ch. 4–5, 2026-11-28), following Benjamin's hand edits to ch. 4:
   - Verse: `\m`, then `\v N \bd ULT c:v\bd* <ULT verse>`, then `\b`.
   - Quote heading `\zqh` (custom style based on s1: left, 13 pt, bold, coloured), followed by the note ID.
   - A 4-row interlinear table: Greek/Hebrew `\zol` · Translit. `\ztl` · ULT `\zgl` · UST `\zus`. In the UST row, ″ means "same UST words as the cell to the left".
   - Explanation in `\m`, with `(See: \+jmp <tA title>\+jmp*)` in italics.
   - Alternate translation as a table row; `\b` between notes.

   Adds two sources: **en_ust v92**, aligned to the same UGNT/UHB, and **transliteration**. Transliteration is rule-based (Greek: SBL academic; Hebrew: SBL general-purpose) and kept in `design/prototype/translit.py`.

   You are leaning towards a style like Translator's Notes, but it must not be mistaken for SIL's TNN/TND (see section 8).

   Extra quality measures for Option D:
   - **Q15 Transliteration correct.** A golden list of hand-checked words, including Hebrew traps: vocal/silent shewa, dagesh forte/lene, furtive patah, matres lectionis, qamets hatuf (not handled yet), and wayyiqtol. Also a sample comparison against an independent per-word transliteration (e.g. STEPBible TAGNT/TAHOT, CC BY 4.0).
   - **Q16 Interlinear complete.** Every original-language word of a quote gets a cell. All 4 rows have the same number of columns, with at most 12. Cells with no ULT alignment (shown as —) are counted and reported, and so are UST gaps.
   - **Q17 UST alignment sane.** Report notes where UST verse bridging or restructuring leaves no UST words for the whole quote. Option D's alignment code is in `design/prototype/`. Sources it needs, pinned: UGNT v0.34 and UHB v3.0.0, the versions ULT v92 is aligned to.
4. **Quote:** English ULT phrase plus the Greek/Hebrew.
5. **Note ID:** yes, as `\zid <id>\zid*` (custom marker defined in custom.sty).
6. **Indic languages:** out of scope for now. The code is still written to work from a config file for each language, so this costs nothing later.
7. **Pilot:** **Titus** (NT, 206 notes, 3 chapters) and **Ruth** (OT/Hebrew, 293 notes, 4 chapters). Some cases don't occur in either book: verse ranges, Psalm titles, occurrence ≠ 1, and a "1:1,3,5" reference. Those get unit tests using sample rows from other books (3JN, PSA, …), so the guardrails cover them before the full build.

## 7a. Status 2026-11-28: pilot installed

- **Code:** `tool/utnbuild` (see README.md).
- **Sources:** pinned in `sources/lock.json`, by commit:
  - en_tn, ULT, UST, tA and tW v92
  - UGNT v0.34
  - UHB v3.0.0
- **Titus and Ruth** are built and installed into `en_utn` (backup in `backups/`):
  - 499 notes: 490 verse notes and 9 introductions
  - every quote resolved
  - 0 failures
  - 1 genuine warning: RUT 1:19 j9wa has no UST alignment
- **Tests:** 32 pass, covering golden quotes, golden transliteration, mutation tests for Q2–Q7 and Q16, and unsupported cases being reported rather than dropped.
- **Q8 differential test** against uW's tsv-quote-converters 1.2.0, on the same pinned sources:
  - TIT + RUT: 490/490 agree (485 exact, 5 intended edge-braces)
  - ROM, 3JN, JON, PHM: 3,062/3,062 agree
- **Bugs that the cross-check and wider sample found and fixed before the full build:**
  - ULT punctuation and `{supplied words}` inside phrases
  - verse bridges in the UST (27 books)
  - passage notes without a quote
  - punctuation across verses in range notes
- **Not supported yet** (reported as failures, never dropped): `c:front` Psalm-title notes, and the odd reference "1:1,3,5". These must be solved before PSA is built.
- **Open:**
  - Paratext Basic Checks on TIT/RUT (manual)
  - XXA is still in the project (scratch)
  - qamets hatuf in the Hebrew transliteration
  - the project folder is not in git yet

## 7b. Proposal: tA and tW in Paratext (2026-11-28, waiting for decision)

**Facts (v92):**

| Resource | Contents | How tN uses it |
|---|---|---|
| tA | 242 articles, about 178k words. translate: 186; checking: 37; process: 11; intro: 8. Each article has `title.md`, `sub-title.md` and `01.md`. Order comes from `toc.yaml`. | tN refers to **103** articles **84,323** times (SupportReference and links). |
| tW | 953 articles, about 200k words. kt: 190; names: 355; other: 408. | tN links to tW only **786** times, from introductions. |
| en_twl v92 | tags every key-word occurrence in UGNT/UHB with its tW article (Reference, OrigWords, Occurrence, TWLink). | — |
| Paratext 9.6.61.1 | supports a project Biblical Terms list (`ProjectBiblicalTerms.xml`). Already used by KFI, MUD, BFZ* and others. | — |

In the Paratext terms format, each term has Id, Strong, Transliteration, Category, Domain, Language, Definition, Gloss, Link and References. Each reference is a 14-digit `BBBCCCVVVWWWWW` that includes the word position.

**Proposal:**

1. **tA becomes its own Paratext project, `en_uta`**, not part of en_utn. Reasons: every future utn (including the Indic ones) links to it, translators also read it on its own, and en_utn stays limited to Bible books.
   - Books: XXA = translate (186 articles), XXB = checking (37), XXC = intro + process (19).
   - Each article is one chapter (`\c n`) in toc.yaml order, starting with a `\v 1` anchor. The title is `\s1`, the sub-title question is `\s2` or `\ip`, then the body:
     - `###` becomes `\s2`/`\s3`
     - `>` examples become `\pi`/`\q1`
     - lists become `\li1`
     - links between tA articles become `\jmp`
   - Each chapter also gets a stable anchor: `\jmp |link-id="ta-figs-abstractnouns"\jmp*`.
   - en_utn links become `\+jmp Abstract Nouns|link-href="prj:en_uta #ta-figs-abstractnouns"\+jmp*`, using the anchor, so chapter numbers can change between tA releases. If Paratext ignores anchors, the fallback is `prj:en_uta XXA 12:1`, built from a chapter map that both builds share.
   - Everything else is reused: the Markdown converter, validator, apostrophe rules and installer. tA is pinned to the same v92 release, so titles match.
2. **tW as a reading resource: project `en_utw`**, with XXA = key terms, XXB = names, XXC = other. Built the same way as tA, so the 786 tN introduction links and tW's links to itself can be followed.
3. **tW as a Paratext Biblical Terms list, built from en_twl.**
   - One term per tW article. Gloss = title; Category = kt/names/other; Definition = the article's Definition section.
   - References come from en_twl rows. Word positions are computed with the existing UGNT/UHB matching code.
   - This lets translators use Paratext's Biblical Terms tool to track renderings and run the renderings check.
   - Trade-off: a project uses one terms list at a time, so this list would replace the Major list (or need merging with it). Offer it per project; don't impose it.

**First, a test (about 30 minutes, in XXA scratch / a test project) to decide the link form:**

- (a) Is `\jmp …|link-href="prj:en_uta XXA 12:1"` clickable in Paratext 9.6?
- (b) Is the `#anchor` form, with `link-id`, clickable?
- (c) Does a same-project link like `"XXA 12:1"` work?
- (d) Does the Markers check accept these attributes?
- (e) Does a 5-term tW list load, and how does Paratext show a multi-paragraph Definition?

**Quality measures:**

- QA1: all 242 tA articles appear exactly once (by slug); all 953 tW articles likewise.
- QA2: every tA/tW link in tN, tA and tW resolves to an existing anchor, with nothing left over.
- QA3: wording unchanged (the same check as Q3).
- QA4: the existing Q5–Q7 checks, plus the apostrophe rules.
- QA5 (terms list): every en_twl row becomes exactly one reference; per-term reference counts equal en_twl counts; every reference is valid in the versification; every word position points to the right UGNT/UHB word.

The en_utn renderer already keeps every tA/tW reference as a `\jmp`, so adding the link later is a change in one place.

**Decisions and additions (Benjamin, 2026-11-28):**
- **Merging with the Major list:** not our problem to solve. Users who want utw together with the Major list build a *project* Biblical Terms list that combines both, which Paratext supports. We document how.
- **Link test:** approved; it is in XXA chapter 6.
- **Project type:** an Auxiliary project, based on en_utn, is acceptable. `utnHI` shows that an auxiliary has no registry ID of its own, uses the base project's licence, and still has its own users and Send/Receive. This is recommended, with checks listed in the link-test step.
- **New: a "translation issues" Biblical Terms list**, so figures of speech, abstract nouns and other topics can be checked. See 7c.

**Link test, round 1 (Paratext 9.6.61.1, 2026-11-28), read by verse in XXA chapter 6:**

| Works | Does not work |
|---|---|
| `link-href="TIT 1:1"` (same project, other book) | `link-id` anchors: `#…` and `prj:… #…` |
| `link-href="XXA 4:2"` (same project) | web addresses: error "invalid reference https:" |
| `link-href="prj:en_utn RUT 1:1"` (other project) | nested `\+jmp` inside `\it` (verse 8): to be confirmed by round 2 |

Consequences:
- Links use **references**, e.g. `prj:en_uta XXA 12:1`. There are no anchors and no URLs.
- tA chapter numbers therefore become part of the contract between en_utn and en_uta. Both must be built from the same tA release, from **one shared map: tA slug → book + chapter**.
- QA2 becomes: every `link-href` in en_utn must resolve to a chapter that exists in the en_uta build.

**Round 2** (`design/prototype/link_test_2.py`, runs when Paratext is closed) tests links into the new auxiliary en_uta: plain, nested in `\it`, with `\it` closed around the link, without italics, inside a table cell, and the round-1 verse 8 without nesting.

**Projects:** en_uta and en_utw were created 2026-11-28 as Auxiliary projects of en_utn. Both still have the full name "My Paratext Project 1", which needs renaming.

**Biblical Terms lists, following Paratext's own Major/All model (Benjamin, 2026-11-28):**
- **"Major Figures of Speech"**: only the figures that occur in 2+ verses. 3,450 terms, 14,790 references. Paratext's own Major list has 8,654 terms.
- **"All Figures of Speech"**: everything. 32,860 terms, 44,200 references. Paratext's own All list has 20,732 terms.

The terms the two lists share have **identical Ids**, the same as in Paratext's Major/All lists, so a project can switch from Major to All without losing renderings. TermRenderings are keyed by Id; to be confirmed in the trial.

**Direction (Benjamin, 2026-11-28): ship the lists as stand-alone list files** that users copy next to Paratext's own lists (`C:\Program Files\Paratext 9\Terms\Lists\`), instead of storing them inside a project.
- **Precedent:** Paratext already ships topic lists in that folder: `InclusiveExclusiveWe.xml` (3 terms), `YoungerOlderSibling.xml` (3), `Numbers.xml` (78). Their conventions, which we follow:
  - ASCII snake_case Ids (`we_exclusive`, `cardinal_002_times`)
  - a plain gloss
  - **9-digit verse-level** references (`BBBCCCVVV`)
- **Our Ids:** `<topic>_<strongs…>`, e.g. `metonymy_H6440_H3068`, with Gloss "the face of Yahweh". They are stable across releases, and shared terms have the same Id in the Major and All lists.
- **To test** (copy one small file into the Lists folder; needs admin):
  1. Is it offered in the list chooser? Discovery may be by schema, or limited to known names.
  2. Which `BiblicalTermsListSetting` value appears in Settings.xml once it is chosen?
  3. Do Gloss, Domain and Category display?
- **Risks:**
  - It needs admin rights.
  - A Paratext upgrade or reinstall may remove extra files.
  - Each installation has its own folder; this machine has both 9.5.110.12 and 9.6.61.1 Beta.
  - Send/Receive does not distribute these files, so the team must keep versions in step.
- **Mitigation:** ship a small install script that copies the lists into every Paratext installation, checks SHA-256, and reports the installed version. The version goes in the file name or a header comment.
- **Fallback:** the file schema is the same as `ProjectBiblicalTerms.xml`, so the same build output can also be used as a project list.

**Results (Benjamin, 2026-11-28):**
- **Link test round 2:** all of XXA chapter 7 works in 9.5, including the **nested `\+jmp` inside `\it`**, links into the auxiliary en_uta, and a link in a table cell. So the current "(See: …)" form stays.
- **Anchors** (XXA 6:5–6) fail in both 9.5 and 9.6 Beta. **Decision: links are chapter references**, `prj:en_uta XXA n:1`.
- **List chooser:** a copied `uw_Test.xml` in `Program Files\…\Terms\Lists` is **not** offered. Paratext's own topic lists are shown under built-in friendly names. **Every project is offered as "<name> Project Biblical Terms"**, including en_uta and en_utw.
- **Decision:** ship the Figures of Speech lists as **projects** (auxiliary projects of en_utn, holding only `ProjectBiblicalTerms.xml`), not as loose files. Send/Receive then distributes them and keeps versions in step. Proposed names: one project for Major and one for All.

**Test lists (Titus + Ruth):** built by `tool/build_fos_test.py` into `build/en/termlists/test_{A,B}/`.
- 193 in-scope notes become 183 terms; every note is accounted for (QI1); QI4 and QI5 pass.
- Variant A (Category empty, Domain = topic) goes into en_utw; variant B (Category = topic, Domain = tA section) goes into en_uta.
- Strong's numbers are written in Paratext format (G0026); Ids keep UGNT's 5-digit form.

**Paratext versions:** both 9.5.110.12 and 9.6.61.1 Beta are installed. Round-1 anchor links failed in 9.5; retest them in 9.6 Beta. The renderer will make the link form configurable (reference or anchor) and can always write `link-id` anchors into en_uta, so a later switch to anchors is one setting.

Open question for the trial: can one project hold both lists? A project has one `ProjectBiblicalTerms.xml`, but the setting format `Project:<proj>:<file>` suggests another file name might be accepted. If not, the All list goes into a second auxiliary project.

## 7c. Proposal: "uW Translation Issues" Biblical Terms list

**Source:** tN SupportReference. 83,364 verse notes (91%) carry one of **101 tA topics**:

| Family | Notes |
|---|---|
| figs- | 64,649 |
| writing- | 6,675 |
| translate- | 6,184 |
| grammar- | 5,585 |

The largest topics: Implicit Information 9,601 · Metaphor 8,793 · Metonymy 5,951 · Idiom 5,225 · Abstract Nouns 5,165 · Active or Passive 4,704.

~~One term per topic~~ **Rejected (Benjamin, 2026-11-28):** Metaphor is a *category*, not a key term. Each specific
figure must be its own entry with its own verse list.

**Revised: one term per specific figure.** Notes are grouped by a deterministic key, **(tA topic, lemma key)**:
- The lemma key is the Strong's numbers of the Greek/Hebrew words that the note's Quote and Occurrence select (the same matching as the interlinear).
- Hebrew prefix codes are removed (`c:` and, `b:` in, `d:` the, …).
- Function words are removed: article, καί, δέ, γάρ, אֵת, אֲשֶׁר, כִּי, …

A note whose quote has no usable lemma becomes its own entry, keyed by its note ID, and is reported.

Measured on all v92 notes (`tool/survey_issue_terms.py`):

| Topic | Entries | In 1 verse | In 2+ verses | Largest |
|---|---|---|---|---|
| Metaphor | 6,443 | 5,787 | 656 | ὁράω "see" 141 |
| Metonymy | 3,500 | 2,985 | 515 | פָּנִים "face" 255; פָּנִים+יְהוָה 106; יָד "hand" 86 |
| Idiom | 3,703 | 3,180 | 523 | 53 |
| Abstract Nouns | 3,586 | 3,135 | 451 | 64 |
| Personification | 990 | 952 | 38 | 7 |
| Synecdoche | 952 | 850 | 102 | 51 |

So most figures are unique to one verse, and that is real: each still becomes its own entry. The repeated figures (face, hand, see, …) are where the list pays off most.

**Scope follows tA's own table of contents** (`translate/toc.yaml`), not slug prefixes, and is configurable in `rules/issue_terms.toml`:
- In by default:
  - "Figures of Speech" (19 topics, 29,439 notes)
  - "Biblical Imagery" (128)
  - from "Grammar", the lexical topics: Abstract Nouns, Active or Passive, Possession, Double Negatives, Nominal Adjectives, Generic Noun, Collective Nouns
  - estimate: about 26,000 entries (Paratext's own All list has 20,732 terms; Major has 8,654)
- Out by default, because they are grammatical or discourse topics with no lexical anchor and group by words like אָמַר "say" or ἐγώ "I": Pronouns, Quotes, Unknowns and Implicit Information, Connecting Words, Writing Styles.

**Fields of each entry** (Paratext's term schema already has all of these):

| Field | Content |
|---|---|
| Id | the lemma(s) in Greek/Hebrew script plus the topic, e.g. `פָּנִים יְהוָה · Metonymy`. Unique and stable across releases, because the key does not depend on note IDs. |
| Strong | the Strong's numbers of the key |
| Transliteration | from `translit.py` |
| Language | hebrew / greek |
| Gloss | the ULT phrase used most often across the entry's notes, e.g. "the face of Yahweh" |
| Category | the topic (Metonymy, Metaphor, Abstract Nouns, …), if Paratext accepts custom category codes; otherwise Domain |
| Domain | the tA section ("Figures of Speech" / "Grammar") |
| Definition | the tN explanation of the first instance, plus "(tA: Metonymy)". Every instance's own note stays in en_utn, scrolled in sync. |
| References | the verse list, one per verse. Duplicates in a verse are reported. Verse-level only, because Paratext word positions count Paratext's own Greek/Hebrew texts, not UGNT/UHB. |

**Why this works better in Paratext:** a specific figure *does* have a rendering. For example, if a team renders "the face of Yahweh" as "Yahweh's presence" in 106 verses, Paratext's renderings check can now flag the verses where it was handled differently. Category and Domain filters still give the "all metaphors in this book" view.

**Grouping control** works like the apostrophe rules: `rules/issue_terms.toml` holds `[[merge]]` and `[[split]]` overrides, each with a reason, for keys the lemma key gets wrong:
- over-merging: one lemma used for different figures, e.g. ὁράω as "understand" vs "look out"
- under-merging: the same figure with an extra content word

The build report lists every entry with 5+ verses for review.

**Where it lives:** `en_uta/ProjectBiblicalTerms.xml`, next to the tA articles that explain each category. Teams combine it with the Major list (and utw) in their own project list.

**Test before building:** Titus + Ruth, Figures of Speech + Abstract Nouns, in a test project. Check:
1. the list loads
2. how Id, Gloss, Category and Domain display, and whether custom Category codes are accepted
3. verse-level references
4. the renderings check on a repeated figure
5. speed with the full list of about 26,000 entries

**Quality measures:**
- QI1: every in-scope note maps to exactly one entry (or is reported as a duplicate in the same verse).
- QI2: the reference counts for each topic add up to the tN counts.
- QI3: each entry's key words are found in that verse's UGNT/UHB.
- QI4: Ids are unique and identical when rebuilt from the same sources.
- QI5: every reference is valid in the versification.
- QI6: every merge/split override is used (no stale overrides).

**Considered and rejected:**
- one entry per tN note: 83k entries, and repeated figures would never be grouped
- Paratext project notes: they clutter the Notes list and can't be tracked well

## 7d. TODO: tW and tA as Paratext dictionaries (like KTOT), Benjamin 2026-11-28

**Goal:** offer tW (and possibly tA) as Paratext *dictionary* resources, like **KTOT** (Key Terms of the OT). Paratext can open dictionaries from XML. tA would need shorter entry keys than its article slugs and titles.

**Known on this machine:**
- Dictionaries live in `My Paratext 9 Projects\_Dictionaries\`: `KTOTSLD.p8z`, `FAUNA.p8z`, `FLORA.p8z`, `REALIA.p8z`, `LN.p8z`, `BDBA.p8z` (`SDBH.INI` = view language).
- Package layout is visible but **encrypted**:
  - KTOTSLD: `KTOTSLD.DTS`, `KTOTSLD.css`, `Settings.xml`, `figures/*.jpg`
  - FAUNA/REALIA: `*.DB` + `*.DTS` + css + images
  - We do not try to read encrypted content.
- MARBLE dictionaries (`_Resources\SDBG/SDBH/DCLEX.mdv1z`) contain `*.XML`, also encrypted.
- Paratext's Major list links terms into dictionaries through the term `<Link>` field: `fauna:` (315 terms), `flora:` (171), `realia:` (813).
  - If a custom dictionary can be registered under its own prefix, the Figures of Speech and utw term lists could link each term to its tW or tA entry. **That is the payoff to look for.**

**Research questions:**
1. Which format does Paratext's XML dictionary reader accept, and where is it documented? Check Paratext help ("dictionary", "lexicon", "Enhanced Resources"), SIL/UBS docs, and the paratext.org forums.
2. How is a dictionary installed (folder, `Settings.xml`, ini), and can it be distributed without registry or licensing?
3. Can a term-list `<Link>` point into a custom dictionary, and with what prefix syntax?
4. Entry keys: tW uses short slugs (`faith`, `covenantfaith`). tA needs short keys, e.g. the slug without its prefix (`metaphor`, `abstractnouns`) or the title.
5. Markdown → the dictionary's markup (headings, lists, bold, links between entries); reuse `notes.py` + the apostrophe rules.
6. Compare with the auxiliary-project approach (en_uta / en_utw as XX books): which one translators can reach more easily from Biblical Terms and from en_utn.

## 8. Keeping utn distinct from TNN/TND

If we borrow the readability of Translator's Notes, `en_utn` still has to be clearly recognisable as unfoldingWord material:
- Title and header: "unfoldingWord® Translation Notes", in `\h`, `\toc1-3` and `\mt`. Each book introduction names the source (en_tn v92, ULT v92) and the CC BY-SA 4.0 licence.
- The verse line is labelled **ULT** (TN uses the NIV).
- We don't use TN's terms: no "Display", no "General Comment on…", no verse parts like 1:5a.
- We use uW's own terms instead: "Chapter introduction", "Alternate translation", "(See: <tA title>)".
- Short project name `en_utn`, never TN/TNN/TND.

## 9. Fonts

Charis SIL covers Greek but not Hebrew. SBL Hebrew is installed. Guardrail: during the pilot, check that Ruth's Hebrew (with vowel points) displays correctly in Paratext. If it doesn't, give the original-language marker its own font in custom.sty.

## 7. Order of work after approval

1. Fetch and pin the sources; write the TSV reader and its checks (Q1, Q2).
2. Markdown → USFM, and the writer (Q3–Q7).
3. GL quote resolver, then the differential test and golden set (Q8).
4. tA titles, Settings.xml, determinism (Q9–Q11).
5. Full build, reports, your review of `build/en/utn` (Q14).
6. Backup, install into Paratext, Basic Checks, Send/Receive (Q12).
7. Start the change-report baseline and design the Indic configs (Q13).
