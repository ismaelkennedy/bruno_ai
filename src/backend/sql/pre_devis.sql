-- Tables du pré-devis, écrites par l'API (POST /pre-devis et POST /pre-devis/{id}/decision).
-- L'API les crée à son démarrage si elles n'existent pas : rien à lancer à la main.
-- Le schéma des données de Bruno (schema.sql) n'est pas modifié.

-- Un pré-devis : la note, ce que l'outil a proposé, puis la décision de Bruno
CREATE TABLE IF NOT EXISTS pre_devis (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cree_le             TIMESTAMPTZ NOT NULL DEFAULT now(),
    note                TEXT NOT NULL,
    client_id           INTEGER REFERENCES clients (id),
    client_nom          TEXT,
    statut              TEXT NOT NULL DEFAULT 'brouillon'
                        CHECK (statut IN ('brouillon', 'validé', 'rejeté')),
    age_batiment_annees INTEGER,
    usage               TEXT,
    -- Le brouillon complet (règles, sources, questions) : on garde la trace de ce qui a été proposé
    brouillon           JSONB NOT NULL,
    total_ht_propose    NUMERIC(10, 2),
    total_ttc_propose   NUMERIC(10, 2),
    total_ht_valide     NUMERIC(10, 2),
    total_ttc_valide    NUMERIC(10, 2),
    decide_le           TIMESTAMPTZ
);

-- Les lignes proposées par l'outil et les lignes validées par Bruno, côte à côte
CREATE TABLE IF NOT EXISTS pre_devis_lignes (
    pre_devis_id     UUID NOT NULL REFERENCES pre_devis (id) ON DELETE CASCADE,
    version          TEXT NOT NULL CHECK (version IN ('proposée', 'validée')),
    ligne            INTEGER NOT NULL,
    produit          TEXT NOT NULL,
    designation      TEXT NOT NULL,
    quantite         INTEGER NOT NULL CHECK (quantite > 0),
    prix_unitaire_ht NUMERIC(10, 2) NOT NULL CHECK (prix_unitaire_ht >= 0),
    total_ht         NUMERIC(10, 2) NOT NULL,
    pose_ht          NUMERIC(10, 2),
    tva              NUMERIC(4, 1) CHECK (tva IN (5.5, 10, 20)),
    source_tva       TEXT,
    PRIMARY KEY (pre_devis_id, version, ligne)
);

CREATE INDEX IF NOT EXISTS pre_devis_statut ON pre_devis (statut, cree_le DESC);

ALTER TABLE pre_devis
    ADD COLUMN IF NOT EXISTS modifie_le TIMESTAMPTZ NOT NULL DEFAULT now();

ALTER TABLE pre_devis ENABLE ROW LEVEL SECURITY;
ALTER TABLE pre_devis_lignes ENABLE ROW LEVEL SECURITY;
