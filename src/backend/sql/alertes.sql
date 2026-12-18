-- Requêtes des alertes de Bruno
-- Elles lisent la base, elles ne changent rien.

-- 1. Accords fournisseurs expirés, ou qui expirent dans les 60 jours
SELECT fournisseur, remise_pct, date_fin,
       date_fin - current_date AS jours_restants,
       CASE WHEN date_fin < current_date THEN 'expiré' ELSE 'expire bientôt' END AS alerte
FROM accords
WHERE date_fin <= current_date + 60
ORDER BY date_fin, fournisseur;

-- 2. Devis sans réponse depuis plus de 10 jours, les plus gros montants d'abord
-- La date est celle du devis : la date d'envoi n'est pas connue.
SELECT d.numero, c.nom AS client, d.montant_ht, d.statut,
       current_date - d.date_devis AS jours
FROM devis d
JOIN clients c ON c.id = d.client_id
WHERE d.statut IN ('envoyé', 'relancé')
  AND d.date_devis < current_date - 10
ORDER BY d.montant_ht DESC;

-- 3. TVA à 5,5 % sans attestation
-- risque_tva : la différence à payer si le taux normal de 20 % est appliqué.
SELECT p.numero, c.nom AS client, p.total_ht, p.montant_tva,
       round(p.total_ht * 0.20 - p.montant_tva, 2) AS risque_tva
FROM devis_pdf p
JOIN clients c ON c.id = p.client_id
WHERE p.tva = 5.5 AND p.attestation_tva = 'non fournie'
ORDER BY risque_tva DESC;

-- 4. Poses qui ont pris plus de temps que prévu
SELECT p.date_pose, p.equipe, c.nom AS client, p.ouvrage,
       p.heures_prevues, p.heures_reelles,
       p.heures_reelles - p.heures_prevues AS heures_en_plus
FROM poses p
JOIN clients c ON c.id = p.client_id
WHERE p.heures_reelles > p.heures_prevues
ORDER BY heures_en_plus DESC, p.date_pose;

-- 5. Même personne prévue sur plusieurs chantiers le même jour
SELECT p.date_pose, p.equipe, c.nom AS client, p.ville, p.heures_prevues
FROM poses p
JOIN clients c ON c.id = p.client_id
WHERE p.double_affectation
ORDER BY p.date_pose, p.id;

-- 6. Produits achetés plus de 5 % au-dessus de la liste de prix de Bruno
SELECT f.numero, f.fournisseur, l.designation, l.quantite,
       t.prix_achat_ht AS prix_prevu, l.prix_unitaire_ht AS prix_paye,
       round(100 * (l.prix_unitaire_ht / t.prix_achat_ht - 1), 1) AS hausse_pct
FROM factures_lignes l
JOIN factures_fournisseurs f ON f.numero = l.numero
JOIN tarifs_perso t ON t.produit = l.produit
WHERE l.prix_unitaire_ht > t.prix_achat_ht * 1.05
ORDER BY hausse_pct DESC;

-- 7. Écritures comptables à vérifier avec le comptable
SELECT journal, anomalie, count(*) AS nombre
FROM ecritures_compta
WHERE anomalie IS NOT NULL
GROUP BY journal, anomalie
ORDER BY nombre DESC;
