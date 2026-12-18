-- Requêtes du tableau de bord de Bruno
-- Elles lisent la base, elles ne changent rien.

-- 1. Taux de signature
-- Calculé sur les devis signés ou refusés : les autres n'ont pas encore de réponse.
-- À afficher avec le taux : « 30 signés sur 43 réponses, 95 devis au total ».
SELECT
  count(*) FILTER (WHERE statut = 'signé')  AS signes,
  count(*) FILTER (WHERE statut = 'refusé') AS refuses,
  count(*) FILTER (WHERE statut IN ('signé', 'refusé')) AS reponses,
  count(*) AS total_devis,
  round(100.0 * count(*) FILTER (WHERE statut = 'signé')
        / nullif(count(*) FILTER (WHERE statut IN ('signé', 'refusé')), 0), 1) AS taux_signature
FROM devis;

-- 2. Devis en cours, en nombre et en euros
SELECT statut, count(*) AS nombre, sum(montant_ht) AS total_ht
FROM devis
WHERE statut IN ('à compléter', 'envoyé', 'relancé')
GROUP BY statut
ORDER BY total_ht DESC;

-- 3. Devis signés par mois
-- Le mois est celui du devis : la date de signature n'est pas connue.
SELECT to_char(date_devis, 'YYYY-MM') AS mois,
       count(*) AS nombre,
       sum(montant_ht) AS total_ht
FROM devis
WHERE statut = 'signé'
GROUP BY mois
ORDER BY mois;

-- 6. Devis envoyés ou relancés en attente de réponse, par mois du devis
SELECT to_char(date_devis, 'YYYY-MM') AS mois,
       count(*) AS nombre,
       sum(montant_ht) AS total_ht
FROM devis
WHERE statut IN ('envoyé', 'relancé')
GROUP BY mois
ORDER BY mois;

-- 4. Devis à vérifier par Bruno
-- Un devis qui a plusieurs problèmes est compté une seule fois dans devis_a_verifier.
SELECT
  count(*) FILTER (WHERE doublon_possible)   AS doublons_a_confirmer,
  count(*) FILTER (WHERE statut = 'inconnu') AS statuts_inconnus,
  count(*) FILTER (WHERE tva IS NULL)        AS tva_inconnues,
  count(*) FILTER (WHERE doublon_possible
                      OR statut = 'inconnu'
                      OR tva IS NULL)        AS devis_a_verifier
FROM devis;

-- 5. Chantiers de la semaine
-- Si rien n'est prévu cette semaine : la prochaine semaine prévue, sinon la dernière du planning.
-- Quand cette_semaine est faux, il faut afficher le numéro de la semaine à l'écran.
WITH choix AS (
  SELECT coalesce(
    min(date_pose) FILTER (WHERE date_pose >= date_trunc('week', current_date)),
    max(date_pose)) AS jour
  FROM poses
)
SELECT p.semaine, p.date_pose, p.jour, p.equipe, c.nom AS client, p.ville,
       p.ouvrage, p.heures_prevues, p.double_affectation,
       date_trunc('week', p.date_pose) = date_trunc('week', current_date) AS cette_semaine
FROM poses p
JOIN clients c ON c.id = p.client_id
JOIN choix ON date_trunc('week', p.date_pose) = date_trunc('week', choix.jour)
ORDER BY p.date_pose, p.equipe;
