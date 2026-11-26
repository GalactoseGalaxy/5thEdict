# Decisions log

Why things are built the way they are. Add an entry whenever a choice is made, including what was rejected.

## 2026-11-26: v1 design

**Store a template next to the text.** `+(5-8) to Strength` is stored as text, template `+# to Strength`, and range 5–8. The template lets all tiers group into one search result and lets a query like "+2 to level of all minion skills" match regardless of the numbers. The range allows "at least N" filters.
- *Limitation:* only the first number's range is stored, so for "Adds (1-2) to (3-4) Physical Damage" the filter uses 1–2. Hybrid mods are joined with " / " into one row. Revisit if filtering on these matters.

**Three tables with a link table.** Modifiers and the things they appear on are many-to-many. Identical lines (the same implicit on many bases, the same stat on many small passives) share one modifier row with several links.

**Postgres with pg_trgm, no separate search engine.** A few thousand templates is small. `ILIKE` handles partial words and trigram word similarity handles typos. Rejected Elasticsearch/Meilisearch as extra infrastructure that isn't needed at this size.

**Plain SQL with psycopg instead of an ORM.** Fewer layers to explain, and the search query uses Postgres-specific features (trigram operators, window functions) that are clearer as SQL.

**Bulk load with COPY, full reload each time.** The loader drops and recreates the tables in one transaction, so a failed load leaves the old data in place and a patch update is one command. Rejected incremental updates: the data changes wholesale each patch anyway.

**Affix → base links follow the game's weight rule.** A mod's weight keys are checked in order and the first tag the base has decides whether it can roll. Links go to individual bases (not item types) because different bases of one type have different tags.

**Data source for v1: Path of Building's data files.** Fastest route to working search. The parsers are isolated in `pob.py`, so the source can later be swapped for extraction from the game's own files without touching the database or API.

**Scope of v1:** normal affixes (`ModItem.lua`), base implicits, uniques (current variant only), passive tree. Not yet: desecrated, corrupted, runes/soul cores, jewels, flasks, charms, essences.

**Known gap: about 1,000 affixes have no bases.** Checked against the real data on 2026-11-26: 7,112 modifiers, 6,685 sources, about 267k links. Roughly 900 affixes have weight 0 on every tag in PoB's files (for example "+# to Level of all Fire Spell Skills"), and about 140 more only roll on tags no base has (berserking, marksman, decay…), which likely belong to other crafting systems. They still appear in search, with a note that where they roll isn't known yet. Rejected guessing the rule for now; investigate in level 2.

**One database connection per request.** Simplest correct option for v1. A connection pool is a planned upgrade.

## Built with AI

Claude writes most of the code. Design decisions are mine and recorded here; every feature gets tests.
