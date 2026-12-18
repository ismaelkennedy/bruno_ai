import type { Alertes } from '@/types/api'

// Données fictives au format de src/backend/sql/alertes.sql.
export const alertesMock: Alertes = {
  accords: [
    {
      fournisseur: 'Millet',
      remise_pct: 6,
      date_fin: '2026-09-30',
      jours_restants: -78,
      alerte: 'expiré',
    },
    {
      fournisseur: 'K-Line',
      remise_pct: 8,
      date_fin: '2026-12-31',
      jours_restants: 14,
      alerte: 'expire bientôt',
    },
    {
      fournisseur: 'Deceuninck',
      remise_pct: 5,
      date_fin: '2026-12-31',
      jours_restants: 14,
      alerte: 'expire bientôt',
    },
    {
      fournisseur: 'Bubendorff',
      remise_pct: 7,
      date_fin: '2026-12-31',
      jours_restants: 14,
      alerte: 'expire bientôt',
    },
  ],
  devis_sans_reponse: [
    { numero: 'D2026-081', client: 'Moreau', montant_ht: 12_450, statut: 'relancé', jours: 34 },
    { numero: 'D2026-095', client: 'Pasquier', montant_ht: 5_820, statut: 'relancé', jours: 19 },
    { numero: 'D2026-089', client: 'Bertin', montant_ht: 3_960, statut: 'envoyé', jours: 25 },
  ],
  tva_sans_attestation: [
    {
      numero: 'D2025-212',
      client: 'Hamon',
      total_ht: 7_830,
      montant_tva: 430.65,
      risque_tva: 1_135.35,
    },
    {
      numero: 'D2026-014',
      client: 'Pichon',
      total_ht: 4_210,
      montant_tva: 231.55,
      risque_tva: 610.45,
    },
  ],
  heures_depassees: [
    {
      date_pose: '2026-12-02',
      equipe: 'Équipe B',
      client: 'Guérin',
      ouvrage: '3 fenêtres PVC + dépose',
      heures_prevues: 6,
      heures_reelles: 9.5,
      heures_en_plus: 3.5,
    },
    {
      date_pose: '2026-11-24',
      equipe: 'Équipe A',
      client: 'Lebrun',
      ouvrage: 'Baie coulissante 3e étage',
      heures_prevues: 5,
      heures_reelles: 7,
      heures_en_plus: 2,
    },
  ],
  doubles_affectations: [
    {
      date_pose: '2026-12-16',
      equipe: 'Équipe B',
      client: 'Pasquier',
      ville: 'Angers',
      heures_prevues: 9,
    },
  ],
  hausses_prix: [
    {
      numero: 'FA4301',
      fournisseur: 'Bubendorff',
      designation: 'Volet roulant électrique',
      quantite: 3,
      prix_prevu: 318,
      prix_paye: 341.2,
      hausse_pct: 7.3,
    },
  ],
  compta_a_verifier: [
    { journal: 'vente', anomalie: 'avoir passé au débit', nombre: 1 },
    { journal: 'banque', anomalie: 'encaissement sans facture rapprochée', nombre: 2 },
  ],
}
