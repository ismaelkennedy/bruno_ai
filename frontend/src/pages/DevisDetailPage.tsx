import { Link, useParams } from 'react-router'
import { getDevisDetail } from '@/api/services'
import { StatutBadge } from '@/components/domain/StatutBadge'
import { Badge, Card, Chargement, Erreur, TitrePage } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros, tauxTva } from '@/lib/format'

function FicheDevis({ numero }: { numero: string }) {
  const etat = useApi(() => getDevisDetail(numero))
  useTitre(`Devis ${numero}`)

  if (etat.statut === 'chargement') return <Chargement />
  if (etat.statut === 'erreur') return <Erreur message={etat.message} />
  const devis = etat.donnees

  return (
    <div className="space-y-4">
      <TitrePage
        titre={`Devis ${devis.numero}`}
        action={
          <Link
            to="/devis"
            className="rounded-sm border border-line px-4 py-2 text-sm font-bold hover:bg-brand-soft"
          >
            Retour à tous les devis
          </Link>
        }
      >
        Fiche détaillée issue du suivi des devis historiques.
      </TitrePage>

      <Card titre="Informations enregistrées">
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <dt className="text-muted">Client</dt>
            <dd className="font-bold">{devis.client}</dd>
          </div>
          <div>
            <dt className="text-muted">Date</dt>
            <dd>{date(devis.date_devis)}</dd>
          </div>
          <div>
            <dt className="text-muted">Ville</dt>
            <dd>{devis.ville ?? 'Non renseignée'}</dd>
          </div>
          <div>
            <dt className="text-muted">Statut du suivi</dt>
            <dd className="mt-1">
              <StatutBadge statut={devis.statut} />
            </dd>
          </div>
          <div>
            <dt className="text-muted">Numéro d’origine</dt>
            <dd>{devis.numero_origine}</dd>
          </div>
          <div>
            <dt className="text-muted">Année du devis estimée</dt>
            <dd>{devis.annee_supposee ? 'Oui' : 'Non'}</dd>
          </div>
          <div>
            <dt className="text-muted">Montant HT du suivi</dt>
            <dd className="font-bold">{euros(devis.montant_ht)}</dd>
          </div>
          <div>
            <dt className="text-muted">TVA enregistrée</dt>
            <dd>{devis.tva === null ? 'Inconnue' : tauxTva(devis.tva)}</dd>
          </div>
          <div>
            <dt className="text-muted">Relance nécessaire</dt>
            <dd>{devis.relance ? 'Oui' : 'Non'}</dd>
          </div>
          {devis.statut_origine && (
            <div>
              <dt className="text-muted">Statut d’origine</dt>
              <dd>{devis.statut_origine}</dd>
            </div>
          )}
          {devis.statut_propose && (
            <div>
              <dt className="text-muted">Statut proposé</dt>
              <dd>{devis.statut_propose}</dd>
            </div>
          )}
          <div>
            <dt className="text-muted">Doublon possible</dt>
            <dd>{devis.doublon_possible ? 'À vérifier' : 'Non signalé'}</dd>
          </div>
          {devis.remarque && (
            <div className="sm:col-span-2 lg:col-span-3">
              <dt className="text-muted">Remarque</dt>
              <dd>{devis.remarque}</dd>
            </div>
          )}
        </dl>
      </Card>

      <Card titre="Aperçu reconstitué">
        <p className="mb-4 text-sm text-muted">
          Cette fiche reprend les données enregistrées ; ce n’est pas le PDF original du devis.
        </p>
        <div className="mx-auto max-w-3xl border border-line bg-white p-6 shadow-sm sm:p-8">
          <div className="flex flex-wrap justify-between gap-4 border-b border-line pb-4">
            <div>
              <p className="font-mono text-xs tracking-[0.15em] text-muted uppercase">
                Ateliers Michel
              </p>
              <h2 className="mt-2 text-xl font-extrabold">Devis {devis.numero}</h2>
            </div>
            <div className="text-right text-sm">
              <p className="font-bold">{devis.client}</p>
              <p className="text-muted">{date(devis.date_devis)}</p>
              {devis.ville && <p className="text-muted">{devis.ville}</p>}
            </div>
          </div>
          <p className="py-5 text-sm">{devis.objet ?? 'Objet non renseigné'}</p>

          {devis.pdf_sources.length > 0 ? (
            devis.pdf_sources.map((source) => (
              <section key={source.fichier} className="mb-5">
                <p className="mb-2 text-xs text-muted">
                  Lignes extraites de la référence « {source.fichier} » :
                </p>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-y border-line text-left text-xs text-muted">
                        <th className="py-2">Ouvrage</th>
                        <th className="py-2 text-right">Qté</th>
                        <th className="py-2 text-right">PU HT</th>
                        <th className="py-2 text-right">Total HT</th>
                      </tr>
                    </thead>
                    <tbody>
                      {source.lignes.map((ligne) => (
                        <tr key={ligne.ligne} className="border-b border-line">
                          <td className="py-2">{ligne.designation}</td>
                          <td className="py-2 text-right">{ligne.quantite}</td>
                          <td className="py-2 text-right">{euros(ligne.prix_unitaire_ht)}</td>
                          <td className="py-2 text-right">{euros(ligne.total_ht)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <dl className="ml-auto mt-3 max-w-xs space-y-1 text-right text-sm">
                  <div className="flex justify-between gap-4">
                    <dt>Total HT extrait</dt>
                    <dd>{euros(source.total_ht)}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt>TVA {tauxTva(source.tva)}</dt>
                    <dd>{euros(source.montant_tva)}</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-t border-line pt-1 font-bold">
                    <dt>Total TTC extrait</dt>
                    <dd>{euros(source.total_ttc)}</dd>
                  </div>
                </dl>
                <div className="mt-2 flex flex-wrap gap-2 text-xs">
                  <Badge ton="neutre">Pose : {source.pose_ht === null ? 'inconnue' : euros(source.pose_ht)}</Badge>
                  <Badge ton={source.pose_a_verifier ? 'attention' : 'succes'}>
                    Pose {source.pose_a_verifier ? 'à vérifier' : 'vérifiée'}
                  </Badge>
                  <Badge ton="neutre">Attestation TVA : {source.attestation_tva}</Badge>
                </div>
              </section>
            ))
          ) : (
            <p className="border-y border-line py-4 text-sm text-muted">
              Aucune ligne ni pièce PDF source n’est associée à ce devis dans les données importées.
            </p>
          )}

          <div className="mt-4 flex justify-end border-t border-line pt-3">
            <p className="text-right text-sm">
              <span className="text-muted">Montant HT du suivi</span>
              <br />
              <strong className="text-lg">{euros(devis.montant_ht)}</strong>
            </p>
          </div>
        </div>
      </Card>
    </div>
  )
}

export function DevisDetailPage() {
  const { numero } = useParams()
  return numero ? <FicheDevis key={numero} numero={numero} /> : <Erreur message="Numéro de devis absent." />
}
