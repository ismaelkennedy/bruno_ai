-- Plan des tables du Copilote de Bruno (PostgreSQL)
-- Une case vide (NULL) veut dire : valeur inconnue, on n'invente rien.

-- Les clients de Bruno, un seul nom par client
CREATE TABLE IF NOT EXISTS clients (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom  TEXT NOT NULL UNIQUE
);

-- Les devis, reliés à leur client
CREATE TABLE IF NOT EXISTS devis (
    numero            TEXT PRIMARY KEY,
    numero_origine    TEXT NOT NULL,
    client_id         INTEGER NOT NULL REFERENCES clients (id),
    date_devis        DATE NOT NULL,
    annee_supposee    BOOLEAN NOT NULL,   -- vrai : l'année manquait, on a mis 2026
    ville             TEXT,               -- un même client a des devis dans plusieurs villes
    objet             TEXT,
    montant_ht        NUMERIC(10, 2) NOT NULL CHECK (montant_ht >= 0),
    tva               NUMERIC(4, 1) CHECK (tva IN (5.5, 10, 20)),
    statut            TEXT NOT NULL CHECK (statut IN (
                          'à compléter', 'prêt à générer', 'envoyé',
                          'relancé', 'signé', 'refusé', 'inconnu')),
    statut_origine    TEXT,               -- ce que Bruno avait écrit
    statut_propose    TEXT,               -- à confirmer ou changer par Bruno
    relance           BOOLEAN NOT NULL,
    doublon_possible  BOOLEAN NOT NULL,
    remarque          TEXT
);

-- Le catalogue du référentiel
CREATE TABLE IF NOT EXISTS categories (
    code  TEXT PRIMARY KEY,
    nom   TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS produits (
    ref              TEXT PRIMARY KEY,
    categorie        TEXT NOT NULL,
    fournisseur      TEXT NOT NULL,       -- pas toujours d'accord : Bruno fabrique aussi
    designation      TEXT NOT NULL,
    dimensions       TEXT,
    prix_achat_ht    NUMERIC(10, 2) NOT NULL,
    coef_marge       NUMERIC(4, 2) NOT NULL,
    prix_vente_ht    NUMERIC(10, 2) NOT NULL,
    temps_pose_h     NUMERIC(5, 2) NOT NULL,
    taux_horaire_ht  NUMERIC(6, 2) NOT NULL,
    coef_thermique   NUMERIC(5, 2),
    source           TEXT NOT NULL
);

-- Les accords de remise avec les fournisseurs
CREATE TABLE IF NOT EXISTS accords (
    fournisseur  TEXT PRIMARY KEY,
    actif        BOOLEAN NOT NULL,
    remise_pct   NUMERIC(4, 1) NOT NULL,
    date_fin     DATE NOT NULL,
    note         TEXT
);

-- Les règles de TVA et les majorations de pose
CREATE TABLE IF NOT EXISTS regles (
    code                 TEXT PRIMARY KEY,
    type_regle           TEXT NOT NULL CHECK (type_regle IN ('tva', 'majoration')),
    categorie            TEXT NOT NULL,
    condition            TEXT NOT NULL,
    seuil_operateur      TEXT CHECK (seuil_operateur IN ('<=', '>')),
    seuil_valeur         NUMERIC(5, 2),
    taux_tva             NUMERIC(4, 1) NOT NULL,  -- à ignorer pour une majoration
    majoration_pose_pct  NUMERIC(4, 1) NOT NULL,
    mention_devis        TEXT,
    source               TEXT NOT NULL
);

-- Liens explicites entre les règles et leurs cibles métier.
CREATE TABLE IF NOT EXISTS liens_regles (
    code_regle   TEXT NOT NULL REFERENCES regles (code) ON DELETE CASCADE,
    type_cible   TEXT NOT NULL CHECK (type_cible IN (
                     'categorie', 'contexte_tva', 'contrainte_chantier')),
    cible_code   TEXT NOT NULL,
    PRIMARY KEY (code_regle, type_cible, cible_code)
);

-- Protection Supabase : l'API publique ne peut pas lire ces tables
ALTER TABLE clients  ENABLE ROW LEVEL SECURITY;
ALTER TABLE devis    ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE produits ENABLE ROW LEVEL SECURITY;
ALTER TABLE accords  ENABLE ROW LEVEL SECURITY;
ALTER TABLE regles   ENABLE ROW LEVEL SECURITY;
ALTER TABLE liens_regles ENABLE ROW LEVEL SECURITY;
