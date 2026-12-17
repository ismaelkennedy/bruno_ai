// Contrat d'API (proposition, à valider avec Melissa).
// Les noms de champs reprennent ceux de la base SQL (Elyas) et de l'agent (Rim), en snake_case :
// le JSON renvoyé par FastAPI arrive tel quel, sans conversion.

// ---------- Commun ----------

/** Statuts d'un devis dans la base (backend/sql/schema.sql). */
export type StatutDevis =
  'à compléter' | 'prêt à générer' | 'envoyé' | 'relancé' | 'signé' | 'refusé' | 'inconnu'

export type TauxTva = 5.5 | 10 | 20

export type StatutMonitoring = 'ok' | 'attention' | 'erreur' | 'non_concerne'

export type ControleMonitoring = {
  cle: string
  nom: string
  statut: StatutMonitoring
  detail: string
  duree_ms: number
}

export type RapportMonitoring = {
  controle_le: string
  statut_global: StatutMonitoring
  controles: ControleMonitoring[]
}

// ---------- GET /dashboard (backend/sql/dashboard.sql) ----------

export type Dashboard = {
  signature: {
    signes: number
    refuses: number
    reponses: number
    total_devis: number
    taux_signature: number | null // en %, null si aucune réponse
  }
  en_cours: { statut: StatutDevis; nombre: number; total_ht: number }[]
  ca_signe_par_mois: { mois: string; nombre: number; total_ht: number }[] // mois = "2026-10"
  /** CA réellement encaissé (compta). Pas encore calculé côté SQL : à ajouter. */
  ca_encaisse_par_mois?: { mois: string; total_ht: number }[]
  a_verifier: {
    doublons_a_confirmer: number
    statuts_inconnus: number
    tva_inconnues: number
    devis_a_verifier: number
  }
  chantiers_semaine: {
    semaine: number
    date_pose: string
    jour: string
    equipe: string
    client: string
    ville: string
    ouvrage: string
    heures_prevues: number
    double_affectation: boolean
    cette_semaine: boolean
  }[]
  devis_recents: {
    numero: string
    client: string
    ville: string | null
    objet: string | null
    montant_ht: number
    statut: StatutDevis
    date_devis: string
  }[]
}

// ---------- GET /alertes (backend/sql/alertes.sql) ----------

export type Alertes = {
  accords: {
    fournisseur: string
    remise_pct: number
    date_fin: string
    jours_restants: number
    alerte: 'expiré' | 'expire bientôt'
  }[]
  devis_sans_reponse: {
    numero: string
    client: string
    montant_ht: number
    statut: StatutDevis
    jours: number
  }[]
  tva_sans_attestation: {
    numero: string
    client: string
    total_ht: number
    montant_tva: number
    risque_tva: number
  }[]
  heures_depassees: {
    date_pose: string
    equipe: string
    client: string
    ouvrage: string
    heures_prevues: number
    heures_reelles: number
    heures_en_plus: number
  }[]
  doubles_affectations: {
    date_pose: string
    equipe: string
    client: string
    ville: string
    heures_prevues: number
  }[]
  hausses_prix: {
    numero: string
    fournisseur: string
    designation: string
    quantite: number
    prix_prevu: number
    prix_paye: number
    hausse_pct: number
  }[]
  compta_a_verifier: { journal: string; anomalie: string; nombre: number }[]
}

// ---------- POST /pre-devis (backend/app/agent/pre_devis.py) ----------

export type RegleCandidate = {
  code: string
  type_regle: 'tva' | 'majoration'
  condition: string
  taux_tva: number
  majoration_pose_pct: number
  mention_devis: string | null
  source: string
}

export type LignePreDevis = {
  ref: string
  designation: string
  quantite: number
  prix_unitaire_ht: number
  total_ht: number
  source_prix: string
  prix_approximatif: boolean
  prix_a_verifier: boolean
  ref_referentiel: string | null
  lien_referentiel: string | null
  regles_candidates: RegleCandidate[]
  tva: TauxTva | null // null = à confirmer par Bruno
  source_tva: string | null // code de la règle, ex. « RGE-BAIE-02 »
}

export type StatutPreDevis = 'brouillon' | 'validé' | 'rejeté'

export type PreDevis = {
  id: string
  client: string | null
  statut: StatutPreDevis
  age_batiment_annees: number | null
  usage: 'logement' | 'local' | 'inconnu'
  lignes: LignePreDevis[]
  questions: string[]
}

export type PreDevisRequest = { note: string }

// ---------- Routes à créer côté back : photo et enregistrement vocal → texte ----------
// POST /pre-devis/lire-photo        multipart/form-data, champ « image »
// POST /pre-devis/transcrire-audio  multipart/form-data, champ « audio »
// Réponse des deux : le texte de la note, que Bruno relit et corrige avant de générer.

export type NoteExtraite = { note: string }

// ---------- POST /referentiel/question ----------

export type ReponseReferentiel = {
  reponse: string
  sources: { code: string; extrait: string }[]
}
