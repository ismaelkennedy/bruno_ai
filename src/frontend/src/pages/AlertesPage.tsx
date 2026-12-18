import { useEffect, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { getAlertes } from '@/api/services'
import { Badge, Card, Chargement, Erreur, TitrePage, type Ton } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros, pourcent } from '@/lib/format'

function Groupe({
  id,
  titre,
  explication,
  ton,
  nombre,
  children,
}: {
  id: string
  titre: string
  explication: string
  ton: Ton
  nombre: number
  children: ReactNode
}) {
  if (nombre === 0) return null
  return (
    <Card
      id={id}
      className="scroll-mt-4"
      titre={
        <span className="flex items-center gap-2">
          {titre} <Badge ton={ton}>{nombre}</Badge>
        </span>
      }
    >
      <p className="-mt-2 mb-3 text-sm text-muted">{explication}</p>
      <ul className="divide-y divide-line text-sm">{children}</ul>
    </Card>
  )
}

function Item({
  titre,
  detail,
  droite,
  lien,
}: {
  titre: ReactNode
  detail: ReactNode
  droite?: ReactNode
  lien?: string
}) {
  return (
    <li className="flex items-start justify-between gap-3 py-2">
      {lien ? (
        <Link to={lien} className="hover:text-brand-strong">
          <p className="font-bold">{titre}</p>
          <p className="text-muted">{detail}</p>
        </Link>
      ) : (
        <div>
          <p className="font-bold">{titre}</p>
          <p className="text-muted">{detail}</p>
        </div>
      )}
      {droite}
    </li>
  )
}

export function AlertesPage() {
  useTitre('Alertes')
  const etat = useApi(getAlertes)
  const { hash } = useLocation()

  // Arrivée depuis le panneau « À faire » (ex. /alertes#tva) : on descend jusqu'au bon groupe
  useEffect(() => {
    if (etat.statut === 'ok' && hash) document.getElementById(hash.slice(1))?.scrollIntoView()
  }, [etat.statut, hash])

  if (etat.statut === 'chargement') return <Chargement />
  if (etat.statut === 'erreur') return <Erreur message={etat.message} />
  const a = etat.donnees

  return (
    <div className="space-y-4">
      <TitrePage titre="Alertes">
        Ce qui demande votre attention, du plus coûteux au plus simple.
      </TitrePage>

      <div className="grid gap-4 lg:grid-cols-2">
        <Groupe
          id="tva"
          titre="TVA réduite sans attestation"
          explication="En cas de contrôle, la différence avec le taux de 20 % serait à payer."
          ton="danger"
          nombre={a.tva_sans_attestation.length}
        >
          {a.tva_sans_attestation.map((t) => (
            <Item
              key={t.numero}
              titre={`${t.client} · devis ${t.numero}`}
              detail={`${euros(t.total_ht)} HT à 5,5 %`}
              droite={<Badge ton="danger">risque {euros(t.risque_tva)}</Badge>}
            />
          ))}
        </Groupe>

        <Groupe
          id="accords"
          titre="Accords fournisseurs"
          explication="Sans accord actif, les achats se font sans remise."
          ton="attention"
          nombre={a.accords.length}
        >
          {a.accords.map((ac) => (
            <Item
              key={ac.fournisseur}
              titre={`${ac.fournisseur} · remise ${pourcent(ac.remise_pct)}`}
              detail={
                ac.alerte === 'expiré'
                  ? `Expiré depuis le ${date(ac.date_fin)}`
                  : `Expire le ${date(ac.date_fin)}, dans ${ac.jours_restants} jours`
              }
              droite={
                <Badge ton={ac.alerte === 'expiré' ? 'danger' : 'attention'}>{ac.alerte}</Badge>
              }
            />
          ))}
        </Groupe>

        <Groupe
          id="relances"
          titre="Devis sans réponse"
          explication="Envoyés depuis plus de 10 jours : à relancer, les plus gros montants d’abord."
          ton="attention"
          nombre={a.devis_sans_reponse.length}
        >
          {a.devis_sans_reponse.map((d) => (
            <Item
              key={d.numero}
              titre={`${d.client} · ${euros(d.montant_ht)} HT`}
              detail={`Devis ${d.numero} · ${d.statut} · sans réponse depuis ${d.jours} jours`}
              lien={`/devis/${encodeURIComponent(d.numero)}`}
              droite={<Badge ton="attention">à relancer</Badge>}
            />
          ))}
        </Groupe>

        <Groupe
          id="heures"
          titre="Chantiers qui dépassent leurs heures"
          explication="Utile pour mieux estimer le temps de pose des prochains devis."
          ton="attention"
          nombre={a.heures_depassees.length}
        >
          {a.heures_depassees.map((h) => (
            <Item
              key={`${h.date_pose}-${h.client}`}
              titre={`${h.client} · ${h.ouvrage}`}
              detail={`${date(h.date_pose)} · ${h.equipe} · ${h.heures_prevues} h prévues, ${h.heures_reelles} h réelles`}
              droite={<Badge ton="attention">+{h.heures_en_plus} h</Badge>}
            />
          ))}
        </Groupe>

        <Groupe
          id="doubles"
          titre="Équipe prévue deux fois le même jour"
          explication="Une même équipe est affectée à plusieurs chantiers ce jour-là."
          ton="danger"
          nombre={a.doubles_affectations.length}
        >
          {a.doubles_affectations.map((d) => (
            <Item
              key={`${d.date_pose}-${d.client}`}
              titre={`${d.equipe} · ${date(d.date_pose)}`}
              detail={`${d.client}, ${d.ville} · ${d.heures_prevues} h`}
            />
          ))}
        </Groupe>

        <Groupe
          id="hausses"
          titre="Prix d’achat en hausse"
          explication="Payé plus de 5 % au-dessus de vos tarifs : tarif à mettre à jour ou remise oubliée ?"
          ton="attention"
          nombre={a.hausses_prix.length}
        >
          {a.hausses_prix.map((h) => (
            <Item
              key={`${h.numero}-${h.designation}`}
              titre={`${h.fournisseur} · ${h.designation}`}
              detail={`Facture ${h.numero} · prévu ${euros(h.prix_prevu)}, payé ${euros(h.prix_paye)}`}
              droite={<Badge ton="attention">+{pourcent(h.hausse_pct)}</Badge>}
            />
          ))}
        </Groupe>

        <Groupe
          id="compta"
          titre="Comptabilité à vérifier"
          explication="Écritures douteuses à voir avec le cabinet comptable."
          ton="neutre"
          nombre={a.compta_a_verifier.length}
        >
          {a.compta_a_verifier.map((c) => (
            <Item
              key={`${c.journal}-${c.anomalie}`}
              titre={c.anomalie}
              detail={`Journal ${c.journal}`}
              droite={<Badge>{c.nombre}</Badge>}
            />
          ))}
        </Groupe>
      </div>
    </div>
  )
}
