-- Requêtes ajoutées pour les écrans du front (en plus de dashboard.sql et alertes.sql)
-- Elles lisent la base, elles ne changent rien.

-- 1. Devis récents du tableau de bord
-- Les 5 derniers devis. À date égale, le numéro le plus grand d'abord.
SELECT d.numero, c.nom AS client, d.ville, d.objet, d.montant_ht, d.statut, d.date_devis
FROM devis d
JOIN clients c ON c.id = d.client_id
ORDER BY d.date_devis DESC, d.numero DESC
LIMIT 5;

-- 2. Ventes facturées HT par mois (journal de vente, comptes 706)
-- Rangées au mois de l'écriture comptable. Cela ne prouve pas que le client a payé.
SELECT to_char(date_ecriture, 'YYYY-MM') AS mois,
       sum(coalesce(credit, 0) - coalesce(debit, 0)) AS total_ht
FROM ecritures_compta
WHERE journal = 'vente' AND compte LIKE '706%'
GROUP BY mois
ORDER BY mois;
