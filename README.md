# uwResources

The Free Bible Foundation (TFBF) uses these tools to convert unfoldingWord® translation resources into Paratext projects. Each project has its own folder.

| Folder | What it builds | Paratext projects |
|---|---|---|
| [`utn/`](utn/README.md) | unfoldingWord® Translation Notes, plus the resources linked from them | `en_utn` (notes), `en_uta` (Translation Academy), `en_utw` (Translation Words), `en_utq` (Translation Questions), `en_ult`, `en_ust`, and the XML dictionaries `en_uta_d`, `en_utw_d` |

## How it works

- **Sources are pinned, not copied.** Each project's config names the unfoldingWord release it uses (e.g. `v92`). Its `fetch` command downloads that release from [git.door43.org](https://git.door43.org/unfoldingWord), and `sources/lock.json` records the exact commit. The downloaded content is never committed here.
- **Every build is checked.** A build fails unless every note, article and question appears exactly once, unchanged, at the right place, with every link landing. The checks are listed in each project's README and PLAN.
- **Installing is safe.** It refuses while Paratext is running, backs up first, and never overwrites changes made in Paratext.
- **Paratext projects are shared through Paratext.** Team members receive them through Paratext's Send/Receive. This repository holds the tools, rules and decisions that produce them.

## Licence

The converted content is unfoldingWord® material, licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), adapted for Paratext by TFBF volunteers.
