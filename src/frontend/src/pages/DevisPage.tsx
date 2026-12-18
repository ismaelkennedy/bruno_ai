import { useState } from 'react'
import { Link } from 'react-router'
import { getDevisList, getPreDevisList } from '@/api/services'
import { StatutBadge } from '@/components/domain/StatutBadge'
import { Badge, Button, Card, Chargement, Erreur, TitrePage, Vide } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros } from '@/lib/format'
import type { StatutDevis, StatutPreDevis } from '@/types/api'

const STATUTS_PRE_DEVIS: StatutPreDevis[] = ['brouillon', 'validé', 'rejeté']
const STATUTS_DEVIS: StatutDevis[] = [
  'à compléter',
  'prêt à générer',
  'envoyé',
  'relancé',
  'signé',
  'refusé',
  'inconnu',
]

type Onglet = 'pre-devis' | 'devis'

function correspondAuxFiltres(
  recherche: string,
  statutChoisi: string,
  dateDebut: string,
  dateFin: string,
  statut: string,
  dateReference: string,
  texte: string,
) {
  const terme = recherche.trim().toLocaleLowerCase('fr-FR')
  const dateCourte = dateReference.slice(0, 10)
  return (
    (!terme || texte.toLocaleLowerCase('fr-FR').includes(terme)) &&
    (!statutChoisi || statut === statutChoisi) &&
    (!dateDebut || dateCourte >= dateDebut) &&
    (!dateFin || dateCourte <= dateFin)
  )
}

function tonPreDevis(statut: StatutPreDevis): 'attention' | 'succes' | 'danger' {
  if (statut === 'validé') return 'succes'
  if (statut === 'rejeté') return 'danger'
  return 'attention'
}

export function DevisPage() {
  useTitre('Tous les devis')
  const [onglet, setOnglet] = useState<Onglet>('pre-devis')
  const [recherche, setRecherche] = useState('')
  const [statutChoisi, setStatutChoisi] = useState('')
  const [dateDebut, setDateDebut] = useState('')
  const [dateFin, setDateFin] = useState('')
  const preDevisEtat = useApi(getPreDevisList)
  const devisEtat = useApi(getDevisList)
  const preDevis =
    preDevisEtat.statut === 'ok'
      ? preDevisEtat.donnees.filter((item) =>
          correspondAuxFiltres(
            recherche,
            statutChoisi,
            dateDebut,
            dateFin,
            item.statut,
            item.modifie_le,
            `${item.client ?? ''} ${item.id}`,
          ),
        )
      : []
  const devis =
    devisEtat.statut === 'ok'
      ? devisEtat.donnees.filter((item) =>
          correspondAuxFiltres(
            recherche,
            statutChoisi,
            dateDebut,
            dateFin,
            item.statut,
            item.date_devis,
            `${item.client} ${item.numero} ${item.objet ?? ''}`,
          ),
        )
      : []
  const etat = onglet === 'pre-devis' ? preDevisEtat : devisEtat
  const nombre = onglet === 'pre-devis' ? preDevis.length : devis.length
  const statuts = onglet === 'pre-devis' ? STATUTS_PRE_DEVIS : STATUTS_DEVIS

  function changerOnglet(nouvelOnglet: Onglet) {
    setOnglet(nouvelOnglet)
    setStatutChoisi('')
  }

  function effacerFiltres() {
    setRecherche('')
    setStatutChoisi('')
    setDateDebut('')
    setDateFin('')
  }

  return (
    <div className="space-y-6">
      <TitrePage
        titre="Tous les devis"
        action={
          <Link
            to="/pre-devis"
            className="rounded-sm bg-brand px-4 py-2 text-sm font-bold text-ink hover:brightness-95"
          >
            + Nouveau pré-devis
          </Link>
        }
      >
        Recherchez les pré-devis enregistrés et les devis du suivi commercial.
      </TitrePage>

      <div role="tablist" aria-label="Type de devis" className="flex flex-wrap gap-2">
        <button
          type="button"
          role="tab"
          aria-selected={onglet === 'pre-devis'}
          onClick={() => changerOnglet('pre-devis')}
          className={`rounded-sm border px-4 py-2 text-sm font-bold ${
            onglet === 'pre-devis'
              ? 'border-brand bg-brand text-ink'
              : 'border-line bg-white hover:bg-surface'
          }`}
        >
          Pré-devis
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={onglet === 'devis'}
          onClick={() => changerOnglet('devis')}
          className={`rounded-sm border px-4 py-2 text-sm font-bold ${
            onglet === 'devis'
              ? 'border-brand bg-brand text-ink'
              : 'border-line bg-white hover:bg-surface'
          }`}
        >
          Devis
        </button>
      </div>

      <Card
        titre={onglet === 'pre-devis' ? 'Pré-devis enregistrés' : 'Suivi commercial'}
        className="space-y-4"
      >
        <p className="text-sm text-muted">
          {onglet === 'pre-devis'
            ? 'Brouillons, pré-devis validés ou rejetés par Bruno.'
            : 'Devis importés avec leur statut commercial : envoyé, relancé, signé, refusé et autres.'}
        </p>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <label className="text-sm font-bold lg:col-span-2">
            Rechercher
            <input
              type="search"
              value={recherche}
              onChange={(event) => setRecherche(event.target.value)}
              placeholder={onglet === 'pre-devis' ? 'Client ou identifiant' : 'Client, numéro ou objet'}
              className="mt-1 block w-full rounded-sm border border-line bg-white px-3 py-2 font-normal"
            />
          </label>
          <label className="text-sm font-bold">
            Statut
            <select
              value={statutChoisi}
              onChange={(event) => setStatutChoisi(event.target.value)}
              className="mt-1 block w-full rounded-sm border border-line bg-white px-3 py-2 font-normal"
            >
              <option value="">Tous les statuts</option>
              {statuts.map((statut) => (
                <option key={statut} value={statut}>
                  {statut}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-bold">
            Du
            <input
              type="date"
              value={dateDebut}
              onChange={(event) => setDateDebut(event.target.value)}
              className="mt-1 block w-full rounded-sm border border-line bg-white px-3 py-2 font-normal"
            />
          </label>
          <label className="text-sm font-bold">
            Au
            <input
              type="date"
              value={dateFin}
              onChange={(event) => setDateFin(event.target.value)}
              className="mt-1 block w-full rounded-sm border border-line bg-white px-3 py-2 font-normal"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted">
            {etat.statut === 'ok' ? `${nombre} résultat${nombre > 1 ? 's' : ''}` : ''}
          </p>
          <Button variante="secondaire" onClick={effacerFiltres}>
            Effacer les filtres
          </Button>
        </div>

        {etat.statut === 'chargement' ? (
          <Chargement />
        ) : etat.statut === 'erreur' ? (
          <Erreur message={etat.message} />
        ) : onglet === 'pre-devis' ? (
          preDevis.length === 0 ? (
            <Vide texte="Aucun pré-devis ne correspond à ces filtres." />
          ) : (
            <ul className="divide-y divide-line">
              {preDevis.map((item) => (
                <li key={item.id} className="py-3">
                  <Link
                    to={`/pre-devis/${encodeURIComponent(item.id)}`}
                    className="flex flex-wrap items-center justify-between gap-3 hover:text-brand-strong"
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-bold">
                        {item.client ?? 'Client à confirmer'}
                      </span>
                      <span className="text-sm text-muted">
                        Modifié le {date(item.modifie_le)} · {item.id}
                      </span>
                    </span>
                    <span className="flex items-center gap-3">
                      <Badge ton={tonPreDevis(item.statut)}>{item.statut}</Badge>
                      <span className="text-right text-sm font-bold">
                        {item.total_ht === null ? 'Montant à confirmer' : `${euros(item.total_ht)} HT`}
                      </span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )
        ) : devis.length === 0 ? (
          <Vide texte="Aucun devis ne correspond à ces filtres." />
        ) : (
          <ul className="divide-y divide-line">
            {devis.map((item) => (
              <li key={item.numero} className="py-3">
                <Link
                  to={`/devis/${encodeURIComponent(item.numero)}`}
                  className="flex flex-wrap items-center justify-between gap-3 hover:text-brand-strong"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-bold">
                      {item.client} · {item.numero}
                    </span>
                    <span className="text-sm text-muted">
                      {date(item.date_devis)} · {item.ville ?? 'Ville non renseignée'} ·{' '}
                      {item.objet ?? 'Objet non renseigné'}
                    </span>
                  </span>
                  <span className="flex items-center gap-3">
                    <StatutBadge statut={item.statut} />
                    <span className="text-right text-sm font-bold">{euros(item.montant_ht)} HT</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
