# Research notes for 2.0 (entities and spells)

Findings from the game export (2026-11-28). Tables come from `tools/explore_minions.bat` and `tools/explore_spectres.bat` in `D:\Gaming\poe\tools`.

## Spectre Spirit cost

**Spirit = floor(50 × (ExperienceMultiplier / 100) ^ 0.75)**, where `ExperienceMultiplier` is a column of `monstervarieties`.

- Matches Path of Building's `spectreReservation` for all 617 spectres it lists (36 distinct values, 0 mismatches). Correlation with ExperienceMultiplier is 0.999; with LifeMultiplier only 0.97, which is why a life-based formula didn't fit.
- It's a fitted formula, not one read from the game; it matches PoB exactly, so it's almost certainly the one PoB uses. Confirm against a few in-game gem tooltips before relying on it.
- Example: Eaten Rat (XP 90) = 46; Eaten Rat Medium (XP 70) = 38; Eaten Rat Small (XP 50) = 29.

## Which monsters can be spectres

Not fully answerable from the game data yet.
- `spectreoverrides` (206 rows): `Spectre = null` blocks a monster; otherwise it redirects the bound monster to another variety (e.g. `PrisonSkeletonUnarmedDead` → `PrisonSkeletonUnarmed`).
- Taking every monster in `monsterpackentries`, applying the overrides, overlaps PoB's list on only 458 of 617, so PoB's list uses other rules (likely curated). Keep PoB's list as the source until a rule is found.

## Corpses

- `PlayerSummonedMinionBase.ot` calls `SetCorpseUsable(false)` on death for all player-summoned minions ("just in case"). Real corpse behaviour is decided at runtime: Hayden has seen Skeletal Warriors leave corpses and spectral Bloodthief Wasps not, the opposite of what the files suggest. Corpse behaviour would have to be recorded by hand.
- **Sacrifice** ("undead Reviving Minions can be used in place of Corpses") gives the player `is_usable_as_corpse_when_alive`; `minionstats` maps it to `permanent_undead_minions_are_usable_as_corpses_when_alive` for SkeletonMinion and SpectreMinion, and `raised_zombies_are_usable_as_corpses_when_alive` for ZombieMinion. Not yet confirmed via Sacrifice's stat set.
- Mod type `ZombiesCountAsCorpses` exists, but no mod in the current data uses it.

## Useful monster fields

`monstervarieties`: Name, Tags (undead, beast, skeleton…), LifeMultiplier, DamageMultiplier, ExperienceMultiplier, ObjectSize, MovementSpeed, AOFiles (model), GrantedEffects (skills). Some monsters have weaker variants with the same name and model (e.g. Eaten Rat / Medium / Small).
