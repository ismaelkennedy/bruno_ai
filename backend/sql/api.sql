-- Requêtes ajoutées pour les écrans du front (en plus de dashboard.sql et alertes.sql)
-- Elles lisent la base, elles ne changent rien.

-- 1. Devis récents
-- Les 10 derniers devis du suivi. À date égale, le numéro le plus grand d'abord.
SELECT d.numero, c.nom AS client, d.ville, d.objet, d.montant_ht, d.statut, d.date_devis
FROM devis d
JOIN clients c ON c.id = d.client_id
ORDER BY d.date_devis DESC, d.numero DESC
LIMIT 10;

-- 2. Chiffre d'affaires facturé par mois (comptabilité)
-- Factures de vente (compte 706, montants HT) rangées au mois de l'écriture.
-- Les virements de la banque ne sont pas utilisés : beaucoup ont un sens ou un montant à vérifier.
SELECT to_char(date_ecriture, 'YYYY-MM') AS mois,
       sum(coalesce(credit, 0) - coalesce(debit, 0)) AS total_ht
FROM ecritures_compta
WHERE journal = 'vente' AND compte LIKE '706%'
GROUP BY mois
ORDER BY mois;
