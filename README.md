# uwResources

The Free Bible Foundation (TFBF) uses these tools to convert unfoldingWord® translation resources into Paratext projects. Each Paratext project has a folder here holding its validated build. `tools/` holds the pipeline that produces and checks all of them.

| Folder | Paratext project | What it is |
|---|---|---|
| [`en_utn/`](en_utn/README.md) | en_utn | unfoldingWord® Translation Notes: notes per verse with a Greek/Hebrew interlinear and links to Translation Academy |
| [`en_uta/`](en_uta/README.md) | en_uta | unfoldingWord® Translation Academy: articles as extra books, one per chapter |
| [`en_utw/`](en_utw/README.md) | en_utw | unfoldingWord® Translation Words: articles as extra books, one per chapter |
| [`en_utq/`](en_utq/README.md) | en_utq | unfoldingWord® Translation Questions: questions and answers per verse |
| [`en_ult/`](en_ult/README.md) | en_ult | unfoldingWord® Literal Text, with the word-alignment layer removed |
| [`en_ust/`](en_ust/README.md) | en_ust | unfoldingWord® Simplified Text, with the word-alignment layer removed |
| [`en_uta_d/`](en_uta_d/README.md) | en_uta_d | Translation Academy as a searchable XML dictionary |
| [`en_utw_d/`](en_utw_d/README.md) | en_utw_d | Translation Words as a searchable XML dictionary |
| [`tools/`](tools/README.md) | | The pipeline that builds, checks, installs and exports all of the above. It was called `utn/` before December 2026. |

## How it works

- **Sources are pinned, not copied.** The config names the unfoldingWord release used (e.g. `v92`). `fetch` downloads it from [git.door43.org](https://git.door43.org/unfoldingWord), and `tools/sources/lock.json` records the exact commits. The downloaded sources are not committed.
- **Every build is checked.** A build fails unless every note, article and question appears exactly once, unchanged, at the right place, with every link landing.
- **The project folders hold only validated output.** `tools/tool/export.py` writes them only after a build passed, and only files identical to what was validated. Comparing a folder across commits shows what changed between unfoldingWord releases.
- **Paratext projects are shared through Paratext.** Team members receive them through Send/Receive. Paratext's own files (settings, registration, users) are not stored here.
- **Installing is safe.** It refuses while Paratext is running, backs up first, and never overwrites changes made in Paratext.

## Licence

[CC BY-SA 4.0](LICENSE.md). The content is unfoldingWord® material (© unfoldingWord, unfoldingWord.org), adapted for Paratext by TFBF volunteers.
