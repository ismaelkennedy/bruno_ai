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

-- Les différentes écritures d'un même nom : « kpro » -> « KPRO Menuiseries »
CREATE TABLE IF NOT EXISTS correspondances (
    alias  TEXT NOT NULL,
    type   TEXT NOT NULL CHECK (type IN ('client', 'fournisseur', 'produit')),
    nom    TEXT NOT NULL,
    PRIMARY KEY (alias, type)
);

-- La liste de prix personnelle de Bruno, différente du référentiel
CREATE TABLE IF NOT EXISTS tarifs_perso (
    produit            TEXT PRIMARY KEY,
    designation        TEXT NOT NULL,
    prix_achat_ht      NUMERIC(10, 2) NOT NULL,
    prix_vente_ht      NUMERIC(10, 2) NOT NULL,
    prix_approximatif  BOOLEAN NOT NULL,
    fournisseur        TEXT NOT NULL,
    mise_a_jour        TEXT,
    a_verifier         BOOLEAN NOT NULL
);

-- Le produit du référentiel du même type. Il ne sert pas à comparer les prix.
ALTER TABLE tarifs_perso ADD COLUMN IF NOT EXISTS ref_referentiel TEXT REFERENCES produits (ref);
ALTER TABLE tarifs_perso ADD COLUMN IF NOT EXISTS lien_referentiel TEXT
    CHECK (lien_referentiel IN ('même type', 'à confirmer', 'sans équivalent'));

-- Les anciens devis PDF, séparés du suivi : un même numéro peut y désigner un autre devis
CREATE TABLE IF NOT EXISTS devis_pdf (
    fichier                 TEXT PRIMARY KEY,
    numero                  TEXT NOT NULL,
    client_id               INTEGER NOT NULL REFERENCES clients (id),
    ville                   TEXT NOT NULL,
    total_ht                NUMERIC(10, 2) NOT NULL,
    tva                     NUMERIC(4, 1) NOT NULL CHECK (tva IN (5.5, 10, 20)),
    montant_tva             NUMERIC(10, 2) NOT NULL,
    total_ttc               NUMERIC(10, 2) NOT NULL,
    pose_ht                 NUMERIC(10, 2),
    pose_a_verifier         BOOLEAN NOT NULL,
    attestation_tva         TEXT NOT NULL,
    numero_deja_dans_suivi  BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS devis_pdf_lignes (
    fichier           TEXT NOT NULL REFERENCES devis_pdf (fichier),
    ligne             INTEGER NOT NULL,
    designation       TEXT NOT NULL,
    quantite          INTEGER NOT NULL CHECK (quantite > 0),
    prix_unitaire_ht  NUMERIC(10, 2) NOT NULL,
    total_ht          NUMERIC(10, 2) NOT NULL,
    PRIMARY KEY (fichier, ligne)
);

-- Le planning des poses
CREATE TABLE IF NOT EXISTS poses (
    id                  INTEGER PRIMARY KEY,
    semaine             INTEGER NOT NULL,
    jour                TEXT NOT NULL,
    date_pose           DATE NOT NULL,       -- calculée avec le numéro de semaine
    equipe              TEXT NOT NULL,
    client_id           INTEGER NOT NULL REFERENCES clients (id),
    ville               TEXT NOT NULL,
    produit             TEXT NOT NULL REFERENCES tarifs_perso (produit),
    ouvrage             TEXT NOT NULL,
    heures_prevues      NUMERIC(5, 1) NOT NULL CHECK (heures_prevues > 0),
    heures_reelles      NUMERIC(5, 1) CHECK (heures_reelles > 0),
    note                TEXT,
    double_affectation  BOOLEAN NOT NULL     -- une même personne sur plusieurs poses ce jour-là
);

-- La comptabilité : une écriture douteuse est gardée, avec la raison dans « anomalie »
CREATE TABLE IF NOT EXISTS ecritures_compta (
    piece_ref       TEXT PRIMARY KEY,
    journal         TEXT NOT NULL CHECK (journal IN ('vente', 'achat', 'banque')),
    date_ecriture   DATE NOT NULL,
    compte          TEXT NOT NULL,
    compte_libelle  TEXT NOT NULL,
    libelle         TEXT NOT NULL,
    debit           NUMERIC(10, 2),
    credit          NUMERIC(10, 2),
    client_id       INTEGER REFERENCES clients (id),
    fournisseur     TEXT,
    type_piece      TEXT CHECK (type_piece IN ('facture', 'avoir')),
    anomalie        TEXT
);

-- Les factures fournisseurs scannées
CREATE TABLE IF NOT EXISTS factures_fournisseurs (
    numero        TEXT PRIMARY KEY,
    fichier       TEXT NOT NULL UNIQUE,
    fournisseur   TEXT NOT NULL,
    date_facture  DATE NOT NULL,
    total_ht      NUMERIC(10, 2) NOT NULL,
    montant_tva   NUMERIC(10, 2) NOT NULL,
    total_ttc     NUMERIC(10, 2) NOT NULL,
    mention       TEXT                       -- écrite sur la facture : « PAYÉ », « voir avoir »
);

CREATE TABLE IF NOT EXISTS factures_lignes (
    numero            TEXT NOT NULL REFERENCES factures_fournisseurs (numero),
    ligne             INTEGER NOT NULL,
    produit           TEXT NOT NULL REFERENCES tarifs_perso (produit),
    reference         TEXT NOT NULL,         -- la référence écrite par le fournisseur
    designation       TEXT NOT NULL,
    quantite          INTEGER NOT NULL CHECK (quantite > 0),
    prix_unitaire_ht  NUMERIC(10, 2) NOT NULL,
    total_ht          NUMERIC(10, 2) NOT NULL,
    PRIMARY KEY (numero, ligne)
);

-- Protection Supabase : l'API publique ne peut pas lire ces tables
ALTER TABLE clients  ENABLE ROW LEVEL SECURITY;
ALTER TABLE devis    ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE produits ENABLE ROW LEVEL SECURITY;
ALTER TABLE accords  ENABLE ROW LEVEL SECURITY;
ALTER TABLE regles   ENABLE ROW LEVEL SECURITY;
ALTER TABLE liens_regles ENABLE ROW LEVEL SECURITY;
ALTER TABLE correspondances ENABLE ROW LEVEL SECURITY;
ALTER TABLE tarifs_perso ENABLE ROW LEVEL SECURITY;
ALTER TABLE devis_pdf ENABLE ROW LEVEL SECURITY;
ALTER TABLE devis_pdf_lignes ENABLE ROW LEVEL SECURITY;
ALTER TABLE poses ENABLE ROW LEVEL SECURITY;
ALTER TABLE ecritures_compta ENABLE ROW LEVEL SECURITY;
ALTER TABLE factures_fournisseurs ENABLE ROW LEVEL SECURITY;
ALTER TABLE factures_lignes ENABLE ROW LEVEL SECURITY;
