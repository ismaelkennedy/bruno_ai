import type { LignePreDevis, PreDevis, RegleCandidate } from '@/types/api'

// Données fictives au format de l'agent de Rim (src/backend/app/agent/pre_devis.py).
// Prix et règles inventés pour la démo : les vrais viendront de la base et du graphe.

const R = {
  baie: {
    code: 'RGE-BAIE-02',
    type_regle: 'tva',
    condition: 'Baie Uw ≤ 1,40, logement de plus de 2 ans, pose RGE',
    taux_tva: 5.5,
    majoration_pose_pct: 0,
    mention_devis: 'Taux réduit 5,5 % : attestation client à signer',
    source: 'Art. 278-0 bis A du CGI',
  },
  fenetre: {
    code: 'RGE-FEN-01',
    type_regle: 'tva',
    condition: 'Fenêtre Uw ≤ 1,30, logement de plus de 2 ans, pose RGE',
    taux_tva: 5.5,
    majoration_pose_pct: 0,
    mention_devis: 'Taux réduit 5,5 % : attestation client à signer',
    source: 'Art. 278-0 bis A du CGI',
  },
  porte: {
    code: 'RGE-PORTE-03',
    type_regle: 'tva',
    condition: 'Porte d’entrée Ud ≤ 1,70, logement de plus de 2 ans, pose RGE',
    taux_tva: 5.5,
    majoration_pose_pct: 0,
    mention_devis: 'Taux réduit 5,5 % : attestation client à signer',
    source: 'Art. 278-0 bis A du CGI',
  },
  volet: {
    code: 'RGE-VOLET-04',
    type_regle: 'tva',
    condition: 'Volet isolant associé à une fenêtre performante, logement de plus de 2 ans',
    taux_tva: 5.5,
    majoration_pose_pct: 0,
    mention_devis: 'Taux réduit 5,5 % : attestation client à signer',
    source: 'Art. 278-0 bis A du CGI',
  },
  reno: {
    code: 'TVA-RENO-STD-05',
    type_regle: 'tva',
    condition: 'Rénovation d’un logement de plus de 2 ans, sans critère RGE',
    taux_tva: 10,
    majoration_pose_pct: 0,
    mention_devis: 'Taux intermédiaire 10 % : attestation client à signer',
    source: 'Art. 279-0 bis du CGI',
  },
  local: {
    code: 'TVA-NEUF-AGENC-06',
    type_regle: 'tva',
    condition: 'Logement neuf, local professionnel ou mobilier sur mesure',
    taux_tva: 20,
    majoration_pose_pct: 0,
    mention_devis: null,
    source: 'Art. 278 du CGI',
  },
  acces: {
    code: 'MAJ-CHNT-ACCES-08',
    type_regle: 'majoration',
    condition: 'Étage ≥ 2 sans ascenseur',
    taux_tva: 0,
    majoration_pose_pct: 15,
    mention_devis: null,
    source: 'Habitude Ateliers Michel',
  },
} satisfies Record<string, RegleCandidate>

const ligne = (
  l: Omit<LignePreDevis, 'total_ht' | 'pose_ht' | 'source_prix'> & {
    pose_ht?: number | null
    source_prix?: string
  },
) =>
  ({
    source_prix: 'tarifs_perso',
    pose_ht: null,
    ...l,
    total_ht: Math.round(l.quantite * l.prix_unitaire_ht * 100) / 100,
  }) satisfies LignePreDevis

const base = { prix_approximatif: false, prix_a_verifier: false, lien_referentiel: 'même type' }

const gaudin: Omit<PreDevis, 'id' | 'note'> = {
  client: 'Gaudin',
  statut: 'brouillon',
  age_batiment_annees: 48,
  usage: 'logement',
  lignes: [
    ligne({
      ...base,
      ref: 'BAIE-ALU-240',
      designation: 'Baie coulissante alu 240, anthracite',
      quantite: 1,
      prix_unitaire_ht: 2890,
      ref_referentiel: 'KL-BAIE-ALU-2V',
      regles_candidates: [R.baie, R.reno],
      tva: 5.5,
      source_tva: 'RGE-BAIE-02',
    }),
    ligne({
      ...base,
      ref: 'FEN-PVC-2V',
      designation: 'Fenêtre PVC 2 vantaux',
      quantite: 1,
      prix_unitaire_ht: 612,
      ref_referentiel: 'DC-FEN-PVC-2V',
      regles_candidates: [R.fenetre, R.reno],
      tva: 5.5,
      source_tva: 'RGE-FEN-01',
    }),
    ligne({
      ...base,
      ref: 'VR-ELEC',
      designation: 'Volet roulant électrique',
      quantite: 3,
      prix_unitaire_ht: 545,
      ref_referentiel: 'BB-VR-ELEC',
      regles_candidates: [R.volet, R.reno],
      tva: 5.5,
      source_tva: 'RGE-VOLET-04',
    }),
  ],
  questions: ['Accès étroit signalé : faut-il prévoir une majoration du temps de pose ?'],
}

const pasquier: Omit<PreDevis, 'id' | 'note'> = {
  client: 'Pasquier',
  statut: 'brouillon',
  age_batiment_annees: null,
  usage: 'logement',
  lignes: [
    ligne({
      ...base,
      ref: 'FEN-PVC-2V',
      designation: 'Fenêtre PVC 2 vantaux',
      quantite: 3,
      prix_unitaire_ht: 612,
      ref_referentiel: 'DC-FEN-PVC-2V',
      regles_candidates: [R.fenetre, R.reno, R.acces],
      tva: null,
      source_tva: null,
    }),
  ],
  questions: [
    'Fenêtre cintrée : aucun produit équivalent dans les tarifs. Cotes et prix à fournir.',
    'Quel âge a le bâtiment ? (la TVA réduite exige un logement de plus de 2 ans)',
    '3e étage sans ascenseur : appliquer la majoration MAJ-CHNT-ACCES-08 (+15 % de temps de pose) ?',
    'Budget client annoncé : 6 000 €. Le total actuel est à comparer.',
  ],
}

const tilleuls: Omit<PreDevis, 'id' | 'note'> = {
  client: 'SCI Les Tilleuls',
  statut: 'brouillon',
  age_batiment_annees: 35,
  usage: 'logement',
  lignes: [
    ligne({
      ...base,
      ref: 'FEN-ALU-2V',
      designation: 'Fenêtre alu 2 vantaux (logements)',
      quantite: 10,
      prix_unitaire_ht: 780,
      ref_referentiel: 'KL-FEN-ALU-2V',
      regles_candidates: [R.fenetre, R.reno],
      tva: 5.5,
      source_tva: 'RGE-FEN-01',
    }),
    ligne({
      ...base,
      ref: 'FEN-ALU-2V',
      designation: 'Fenêtre alu 2 vantaux (local commercial)',
      quantite: 2,
      prix_unitaire_ht: 780,
      ref_referentiel: 'KL-FEN-ALU-2V',
      regles_candidates: [R.local],
      tva: 20,
      source_tva: 'TVA-NEUF-AGENC-06',
    }),
    ligne({
      ...base,
      ref: 'PORTE-ALU',
      designation: 'Porte d’entrée alu (logements)',
      quantite: 5,
      prix_unitaire_ht: 1890,
      ref_referentiel: 'KL-PORTE-ALU',
      regles_candidates: [R.porte, R.reno],
      tva: 5.5,
      source_tva: 'RGE-PORTE-03',
    }),
    ligne({
      ...base,
      ref: 'PORTE-ALU',
      designation: 'Porte d’entrée alu (local commercial)',
      quantite: 1,
      prix_unitaire_ht: 1890,
      ref_referentiel: 'KL-PORTE-ALU',
      regles_candidates: [R.local],
      tva: 20,
      source_tva: 'TVA-NEUF-AGENC-06',
    }),
  ],
  questions: [
    'TVA mixte : 6 logements à 5,5 %, local commercial à 20 %. Deux attestations à prévoir ?',
  ],
}

const rouxel: Omit<PreDevis, 'id' | 'note'> = {
  client: 'Rouxel',
  statut: 'brouillon',
  age_batiment_annees: null,
  usage: 'inconnu',
  lignes: [
    ligne({
      ...base,
      ref: 'PORTE-ALU',
      designation: 'Porte d’entrée alu',
      quantite: 1,
      prix_unitaire_ht: 1890,
      prix_a_verifier: true,
      ref_referentiel: 'KL-PORTE-ALU',
      lien_referentiel: 'à confirmer',
      regles_candidates: [R.porte, R.reno],
      tva: null,
      source_tva: null,
    }),
  ],
  questions: [
    '« Comme chez le voisin » : quel modèle et quelle couleur de porte ?',
    'Volets bois : combien, et pour quelles fenêtres ?',
    '« La cuisine plus tard » : faut-il l’exclure de ce devis ?',
    'Quel âge a le bâtiment ?',
    'Le chantier concerne-t-il un logement ou un local ?',
  ],
}

const inconnu: Omit<PreDevis, 'id' | 'note'> = {
  client: null,
  statut: 'brouillon',
  age_batiment_annees: null,
  usage: 'inconnu',
  lignes: [],
  questions: [
    'Aucun ouvrage reconnu dans la note. Précisez les produits, quantités et dimensions.',
  ],
}

/** En mode mocks, choisit le pré-devis selon le nom du client cité dans la note. */
export function preDevisMock(note: string): PreDevis {
  const n = note.toLowerCase()
  const modele = n.includes('gaudin')
    ? gaudin
    : n.includes('pasquier')
      ? pasquier
      : n.includes('tilleuls')
        ? tilleuls
        : n.includes('rouxel')
          ? rouxel
          : inconnu
  return {
    id: `PD-${Date.now().toString().slice(-5)}`,
    note,
    ...structuredClone(modele),
  }
}

/** Démo : texte renvoyé quand Bruno envoie une photo (la vraie lecture se fera côté serveur). */
export const notePhotoMock =
  'Relevé photo · Gaudin, Avrillé. Maison de 1978. Salon : baie coulissante alu 240 x 215, anthracite. Chambre : fenêtre PVC 2 vantaux 120 x 135. 3 volets roulants électriques. Accès étroit côté jardin.'

/** Démo : texte renvoyé quand Bruno téléverse un enregistrement vocal. */
export const noteAudioMock =
  'Mémo vocal Rouxel : alors une porte d’entrée alu, un peu comme chez le voisin. Et les volets en bois, quatre je crois. La cuisine on verra plus tard.'

/** Les 4 notes de chantier de démonstration (résumées d'après le guide). */
export const notesExemples = [
  {
    titre: 'Gaudin',
    note: 'Chantier Gaudin, Avrillé. Maison de 1978. Baie coulissante alu 240 anthracite au salon, 1 fenêtre PVC 2 vantaux chambre, 3 volets roulants électriques. Accès étroit côté jardin.',
  },
  {
    titre: 'Pasquier',
    note: 'Pasquier, Angers. Appartement 3e étage sans ascenseur. 4 fenêtres PVC dont une cintrée (cage d’escalier). Budget annoncé 6 000 €.',
  },
  {
    titre: 'SCI Tilleuls',
    note: 'SCI Les Tilleuls. Immeuble de 1991 : 6 logements + 1 local commercial au RDC. 12 fenêtres alu et 6 portes d’entrée alu (une par logement, une pour le local).',
  },
  {
    titre: 'Rouxel (mémo vocal)',
    note: 'Mémo vocal Rouxel : euh… alors une porte alu, un peu comme chez le voisin, tu vois. Et les volets en bois. La cuisine on verra plus tard.',
  },
]
