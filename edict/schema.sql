-- 5thEdict schema. The loader runs this file on every load, so a load
-- always starts from empty tables.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

DROP TABLE IF EXISTS modifier_sources;
DROP TABLE IF EXISTS modifiers;
DROP TABLE IF EXISTS sources;

CREATE TABLE modifiers (
    id          serial PRIMARY KEY,
    key         text NOT NULL UNIQUE,          -- stable id built by the loader
    kind        text NOT NULL,                 -- affix | genesis | desecrated | corrupted | implicit | unique | passive
    origin      text,                          -- Genesis branch (Minion, Caster) or desecration (Amanamu, Altered Collarbone...)
    game_id     text,                          -- PoB/game id, affixes only
    affix_type  text,                          -- Prefix | Suffix, affixes only
    level       integer,                       -- required item level, affixes only
    text        text NOT NULL,                 -- "+(5-8) to Strength"
    template    text NOT NULL,                 -- "+# to Strength"
    min_value   double precision,              -- first number's range
    max_value   double precision
);

CREATE TABLE sources (
    id        serial PRIMARY KEY,
    key       text NOT NULL UNIQUE,
    category  text NOT NULL,                   -- base | unique | passive
    name      text NOT NULL,
    subtype   text                             -- Belt, Sceptre... or Notable, Keystone...
);

CREATE TABLE modifier_sources (
    modifier_id integer NOT NULL REFERENCES modifiers (id) ON DELETE CASCADE,
    source_id   integer NOT NULL REFERENCES sources (id) ON DELETE CASCADE,
    PRIMARY KEY (modifier_id, source_id)
);

-- Trigram index: fast partial and typo-tolerant matching on templates.
CREATE INDEX modifiers_template_trgm ON modifiers USING gin (template gin_trgm_ops);
CREATE INDEX modifiers_kind ON modifiers (kind);
CREATE INDEX modifier_sources_source ON modifier_sources (source_id);
