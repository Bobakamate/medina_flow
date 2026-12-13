-- ============================================================================
-- SCHÉMA DE DÉVELOPPEMENT — à n'utiliser que pour tester avant la livraison de la vraie base.
-- Reproduit les 12 tables décrites dans CLAUDE.md (noms de tables et de colonnes inchangés).
-- Les TYPES SQL et les CONTRAINTES ci-dessous sont mes choix (le guide ne les précise pas) :
-- à comparer avec la base fournie par le responsable base.
-- Géométries en EPSG:4326 ; distances en mètres avec le type geography.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;
CREATE EXTENSION IF NOT EXISTS unaccent;   -- recherche de lieux sans tenir compte des accents (facultatif côté API)

CREATE TABLE noeud (
    id              integer PRIMARY KEY,
    degre           integer,
    centralite_pct  double precision,
    geom            geometry(Point, 4326) NOT NULL
);

CREATE TABLE arc (
    id            integer PRIMARY KEY,
    source        integer NOT NULL REFERENCES noeud (id),
    target        integer NOT NULL REFERENCES noeud (id),
    long_m        double precision NOT NULL,
    sens          text,                       -- valeurs exactes à confirmer avec le responsable base
    cout          double precision NOT NULL,  -- double sens : = long_m ; sens unique : = long_m
    cout_inverse  double precision NOT NULL,  -- double sens : = long_m ; sens unique : -1 (interdit)
    charge_pct    double precision,           -- échelle à confirmer (0 à 100 supposée)
    geom          geometry(LineString, 4326) NOT NULL
);

CREATE TABLE arret_bus (
    id    integer PRIMARY KEY,
    nom   text,
    geom  geometry(Point, 4326) NOT NULL
);

CREATE TABLE ligne_bus (
    id       integer PRIMARY KEY,
    code     text NOT NULL UNIQUE,
    nom      text,
    depart   text,
    arrivee  text,
    geom     geometry(MultiLineString, 4326)
);

CREATE TABLE ligne_arret (
    ligne_id  integer NOT NULL REFERENCES ligne_bus (id),
    arret_id  integer NOT NULL REFERENCES arret_bus (id),
    PRIMARY KEY (ligne_id, arret_id)          -- pas de colonne d'ordre (manque connu)
);

CREATE TABLE station_taxi (
    id    integer PRIMARY KEY,
    nom   text,
    type  text CHECK (type IN ('petit', 'grand', 'à préciser')),
    geom  geometry(Point, 4326) NOT NULL
);

CREATE TABLE lieu (
    id         integer PRIMARY KEY,
    nom        text NOT NULL,
    categorie  text,
    geom       geometry(Point, 4326) NOT NULL
);

CREATE TABLE point_comptage (
    id               text PRIMARY KEY,        -- P1, P2, ...
    nom              text,
    noeud_id         integer REFERENCES noeud (id),
    type_carrefour   text,
    feux             boolean,
    cause_observee   text,
    photo            text,
    geom             geometry(Point, 4326) NOT NULL
);

CREATE TABLE branche (
    id         integer PRIMARY KEY,
    point_id   text NOT NULL REFERENCES point_comptage (id),
    code       text NOT NULL,                 -- B1, B2, ...
    rue        text,
    direction  text,
    arc_id     integer REFERENCES arc (id)
);

CREATE TABLE comptage (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branche_id     integer NOT NULL REFERENCES branche (id),
    jour           date NOT NULL,
    creneau        text NOT NULL CHECK (creneau IN ('matin', 'soir', 'weekend')),
    tranche        smallint NOT NULL CHECK (tranche BETWEEN 1 AND 3),
    sens           text NOT NULL CHECK (sens IN ('entrant', 'sortant')),
    type_vehicule  text NOT NULL,
    nombre         integer NOT NULL CHECK (nombre >= 0)
);

CREATE TABLE utilisateur (
    id                  integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email               text NOT NULL UNIQUE,
    mot_de_passe_hash   text NOT NULL,
    role                text NOT NULL CHECK (role IN ('gestionnaire', 'admin'))
);

CREATE TABLE signalement (
    id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    type         text NOT NULL,
    commentaire  text,
    photo        text,
    statut       text NOT NULL DEFAULT 'en_attente' CHECK (statut IN ('en_attente', 'valide', 'refuse')),
    cree_le      timestamptz NOT NULL DEFAULT now(),
    valide_par   integer REFERENCES utilisateur (id),
    geom         geometry(Point, 4326) NOT NULL
);

-- Un index spatial (GIST) sur chaque colonne geom, comme le demande le guide.
CREATE INDEX noeud_geom_idx           ON noeud           USING GIST (geom);
CREATE INDEX arc_geom_idx             ON arc             USING GIST (geom);
CREATE INDEX arret_bus_geom_idx       ON arret_bus       USING GIST (geom);
CREATE INDEX ligne_bus_geom_idx       ON ligne_bus       USING GIST (geom);
CREATE INDEX station_taxi_geom_idx    ON station_taxi    USING GIST (geom);
CREATE INDEX lieu_geom_idx            ON lieu            USING GIST (geom);
CREATE INDEX point_comptage_geom_idx  ON point_comptage  USING GIST (geom);
CREATE INDEX signalement_geom_idx     ON signalement     USING GIST (geom);

-- Index d'appui aux jointures et filtres courants.
CREATE INDEX arc_source_idx      ON arc (source);
CREATE INDEX arc_target_idx      ON arc (target);
CREATE INDEX ligne_arret_arret_idx ON ligne_arret (arret_id);
CREATE INDEX branche_point_idx   ON branche (point_id);
CREATE INDEX comptage_branche_idx ON comptage (branche_id, creneau);
