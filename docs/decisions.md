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

**2026-11-28: no more "normal affix, rolls nowhere".** About 1,000 item mods can't roll on any base through spawn weights; they were shown as "Normal affix — isn't in the data", which was wrong as well as unhelpful. Now:
- `GenesisTree*` mods with no usable weights are Genesis, linked to the item type their id names (`GenesisTreeRing…` → rings), with the branch (Minion/Caster) from the id. *Assumption from naming;* it matches the desecrated twin of the same mod.
- `Alloy*` → **Verisium alloy**; `*Essence*` / "of the Essence" → **Essence**; mods keyed on chronomancy/soul/berserking/decay/marksman/destruction tags → **Other crafting** with that tag as origin. Item types for these aren't loaded yet; the essence and Verisium tables could provide them.
- Everything else that can't roll anywhere (e.g. 411 `HandWraps*`, `Converted*`) is left out: it can't appear on an item. Rejected keeping them as noise.
After this, every normal affix shown has item types.

**2026-11-30: Essences and Verisium alloys linked.** The `essencemods` table lists, per essence or alloy (alloys are in the same table), the mod it adds and a target item category (`essencetargetitemcategories` → item classes). Each becomes an "Essence" or "Verisium alloy" way with the essence name as origin, tier words dropped ("Greater Essence of the Body" → "Essence of the Body"). Some essences pick one of several "outcome" mods depending on the base (armour vs evasion); those only link to bases the mod could normally roll on. Essence/alloy mods no current essence uses are dropped as leftovers. Result: 146 essence and 48 alloy mods now show item types. Still unlinked: the 128 "Other crafting" mods (chronomancy, soul, berserking…), whose source table hasn't been found.

**2026-11-30: share-link access instead of a password.** `ACCESS_KEY` gates the whole site except `/health`: a link with `?key=…` sets an HttpOnly cookie (an HMAC of the key, never the key) and redirects to the same page without the key. Changing the key revokes every old link and cookie. Every response carries `X-Robots-Tag: noindex`. Rejected a password page (more friction for people you share with) and "unlisted" (an obscure URL with no real check).

**2026-11-30: wake-up page on GitHub Pages.** Free Railway sleeps the app and database when idle, and a sleeping app can't show its own "please wait" page. A static page on GitHub Pages (always on) reads the key from the URL fragment (`#key=…`, never sent to GitHub), polls `/health` (which sends `Access-Control-Allow-Origin: *` so the page can read the status) until it returns 200, then forwards to the app with `?key=`. Without a key, the same page is the project landing page, with no game data. The search page also says "Waking up the database…" when a search takes over 3 seconds.

**2026-12-02: share links use `?key=` instead of `#key=`.** Discord's preview card links to the page without the fragment, so friends who clicked the preview got the landing page instead of the app. The wake-up page now reads `?key=` first and still accepts `#key=`. Trade-off: the key now appears in GitHub Pages' request logs, which is acceptable for a link-only hobby app.

**2026-12-02: unique-only desecration pools link to their unique.** Some desecrated mods roll only in a pool tied to one unique, not a base type: `heart_unique_jewel_*` (Heart of the Well), `kulemak_abyss_*` (Grip of Kulemak), `historic_abyss_jewel_1-4` (Undying Hate). They now link to that unique and use its name as the origin, instead of showing "no item types". Mods that nothing can roll are dropped: all-zero weights (disabled) and the `watcher_abyss_suffix` pool, whose unique isn't in the game's unique stash list.

**2026-12-02: rune-opened pools (Chronomancy, Soul...) link to item types.** These mods only roll on items with a rune that says "Can roll X modifiers" socketed in: Uhtred's Sidereus (boots, Chronomancy), Medved's Tending (body armour, Soul), Vorana's Carnage (helmet, Berserking), Katla's Gloom (gloves, Decay), Kolr's Hunt (gloves, Marksman), Thrud's Might (weapons, Destruction). The rune-to-slot map comes from PoB's ModRunes.lua, because the rune tables weren't in the game export. The origin now names the rune.

**2026-12-02: no modifier without a source.** The last unlinked modifiers are fixed: essence "outcome" mods with no spawn weight anywhere (Essence of the Infinite's % attributes, Essence of the Abyss's Mark) are random picks rather than base-dependent, so they link to every item type the essence targets; Genesis crafts whose id has no item word (e.g. AdditionalMaximumSeals) take the type from their zero-weight tag (`amulet`); corruptions with all weights zero are disabled and dropped.

**2026-12-02: Oracle-only passives are marked.** Main-tree nodes with `VisibleForAscendancy` (about 200, unlocked by Oracle's "Walk the Paths Not Taken") show as e.g. "Notable · Oracle (Druid) only". Ascendancy nodes name their class: "Witch ascendancy · Lich" (the class comes from the ascendancy id, e.g. Witch3).

**2026-12-02: class and ascendancy versions of passive nodes.** Class starts are shared (Witch/Sorceress, Ranger/Huntress, ...), and some nodes there do something else for one class: "Spell Damage" is "Spell and Minion Damage" for a Witch. The default node shows "not Witch" and the Witch version is its own entry ("Witch only"); same for Druid and Huntress. Abyssal Lich swaps 13 Lich nodes for its own and shares 4 unchanged ("Lich / Abyssal Lich"). The game export doesn't include this mapping, so it comes from PoB's `Tree/tree.json` node options.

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
