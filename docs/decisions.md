# Decisions log

Why things are built the way they are. Add an entry whenever a choice is made, including what was rejected.

## 2026-11-26: v1 design

**Store a template next to the text.** `+(5-8) to Strength` is stored as text, template `+# to Strength`, and range 5–8. The template lets all tiers group into one search result and lets a query like "+2 to level of all minion skills" match regardless of the numbers. The range allows "at least N" filters.
- *Limitation:* only the first number's range is stored, so for "Adds (1-2) to (3-4) Physical Damage" the filter uses 1–2. Hybrid mods are joined with " / " into one row. Revisit if filtering on these matters.

**Three tables with a link table.** Modifiers and the things they appear on are many-to-many. Identical lines (the same implicit on many bases, the same stat on many small passives) share one modifier row with several links.

**Postgres with pg_trgm, no separate search engine.** A few thousand templates is small. `ILIKE` handles partial words and trigram word similarity handles typos. Rejected Elasticsearch/Meilisearch as extra infrastructure that isn't needed at this size.

**2026-11-26 update: typo matching only as a fallback.** Running exact and fuzzy matching together let near-misses through: searching "+# to Level of all Cold Spell Skills" also returned "+# to Level of all Melee Skills", because the two share most of their trigrams. Now every typed word must appear (any order, so "minion level" works). Only when that finds nothing does the search retry with trigram matching, and the page says it's showing close matches. Rejected raising the similarity threshold: it would stop near-misses but also break typo tolerance.

**2026-11-26 update: show every way to get a modifier.** Results are now grouped by template only, and each result lists its "ways": normal affix, Genesis Tree (with branch), desecrated (with lord or bone), corruption, base implicit, unique and passive, each with its own values and item types. Added `ModVeiled.lua` (desecrated) and `ModCorrupted.lua` (corruption), plus an `origin` column.
- *Genesis is decided per base, not per mod.* The same mod can be a normal affix on one base and Genesis-only on another (e.g. maximum Energy Shield on belts). Whichever weight tag decides for that base says which, so one mod can produce both an `affix:` and a `genesis:` row.
- *Desecration titles* come from the mod's id, affix name and lord tags (Amanamu, Kurgal, Ulaman). Mods keyed on `breach_desecration` are labelled Altered Collarbone; anything else is "Abyss".
- *Assumption:* no base carries the `breach_desecration` tag, so the bone must add it. The loader treats amulets, rings and belts as having it for desecrated mods only. This matches the Archon of Undeath mod (amulet 0, ring 0, collarbone 1 → belts). Revisit if a Collarbone mod shows up on the wrong item type.
- Mods whose id contains `GenesisTree` but have no usable weights stay labelled Genesis instead of "normal affix".
- Not yet: runes and soul cores (different file structure), upgraded corruption mods in `ModItemExclusive.lua`.

## 2026-11-27: data from the game's own files

**Export with poe_data_tools, not a hand-written GGPK reader.** The tool (CLI v2.2.1) reads the standalone client's `Content.ggpk` and applies the community table schemas. Writing a bundle/GGPK reader adds nothing to a backend portfolio; reading the exported data correctly does. The export is a separate step (`scripts/export_game_data.bat`), so the loader only reads plain files.

**Own stat description translator (`statdesc.py`).** The tool's `translate` command skipped the `.csd` files, so the loader parses them itself: per-stat conditions (`#`, `1|#`, `#|-1`, `!0`, exact), value handlers (negate, per-minute-to-per-second, milliseconds-to-seconds…), multi-stat descriptions, `include` files, markup like `[Minion|Minions]`. Decisions inside it:
- Lines are ordered by their description's position in the file (the game's display order), not the order stats are listed on the mod. This fixed hybrid mods coming out in a different order than in game.
- Stats whose value is 0 are not shown, like in game (fixed "+0 Suffix Modifier allowed" on amulet implicits).
- A `\n` inside one description is a tooltip wrap, so it becomes a space: one description = one searchable line.
- Text containing `@` is internal debug text and is dropped (4 passive lines).

**Base item tags come from item-template inheritance.** The `baseitemtypes` table only lists a base's extra tags; `belt`, `armour`, `default` etc. come from the `.it` template chain (`AbstractBelt` → `Equipment` → `Item`). The loader follows `extends` and collects `tag =` lines.

**Assumption: Genesis Tree tags go on rings and belts.** No base or template in the game data carries `genesis_tree_minion`/`genesis_tree_caster`; Path of Building puts both on every ring and belt. Same reasoning as the Altered Collarbone: the crafting system adds the tag.

**Uniques still come from Path of Building.** The game has unique names and stash categories (`uniquestashlayout`, `words`) but nothing that links a unique to its modifiers. PoB maintains those by hand.

**Which mods count as what:** `ITEM` + `PREFIX`/`SUFFIX` = normal/Genesis affixes; `UNVEILED` = desecrated (all generation types, minus ones that spawn on maps); `ITEM` + `CORRUPTED`, plus `Corruption*` mods stored as `UNIQUE` that roll on some base = corruptions.

**Checked against the Path of Building version** (same rules, 2026-11-27): modifier templates match for 467 normal affixes, 62 Genesis, 313 desecrated, 100 corruptions and all 1,009 unique lines; 1,751 of the bases match by name. Remaining differences are mostly wording from patches newer than the PoB snapshot, PoB splitting long lines, and PoB's hand-added variant implicits (e.g. the "Grants Skill" options on some amulets), which the game data doesn't list on the base. 17 item stats have no text template (mostly map stats) and are skipped.

**Item types use the game's classes.** Bucklers, Quarterstaves, Life/Mana Flasks and Charms are their own types instead of PoB's Shield/Staff/Flask.

**Plain SQL with psycopg instead of an ORM.** Fewer layers to explain, and the search query uses Postgres-specific features (trigram operators, window functions) that are clearer as SQL.

**Bulk load with COPY, full reload each time.** The loader drops and recreates the tables in one transaction, so a failed load leaves the old data in place and a patch update is one command. Rejected incremental updates: the data changes wholesale each patch anyway.

**Affix → base links follow the game's weight rule.** A mod's weight keys are checked in order and the first tag the base has decides whether it can roll. Links go to individual bases (not item types) because different bases of one type have different tags.

**Data source for v1: Path of Building's data files.** Fastest route to working search. The parsers are isolated in `pob.py`, so the source can later be swapped for extraction from the game's own files without touching the database or API.

**Scope of v1:** normal affixes (`ModItem.lua`), base implicits, uniques (current variant only), passive tree. Not yet: desecrated, corrupted, runes/soul cores, jewels, flasks, charms, essences. (Desecrated and corrupted were added later the same day; see below.)

**Known gap: about 1,000 affixes have no bases.** Checked against the real data on 2026-11-26: 7,112 modifiers, 6,685 sources, about 267k links. Roughly 900 affixes have weight 0 on every tag in PoB's files (for example "+# to Level of all Fire Spell Skills"), and about 140 more only roll on tags no base has (berserking, marksman, decay…), which likely belong to other crafting systems. They still appear in search, with a note that where they roll isn't known yet. Rejected guessing the rule for now; investigate in level 2.

**One database connection per request.** Simplest correct option for v1. A connection pool is a planned upgrade.

## Built with AI

Claude writes most of the code. Design decisions are mine and recorded here; every feature gets tests.
