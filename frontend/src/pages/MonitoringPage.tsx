import { useCallback, useEffect, useState } from 'react'
import { getMonitoring } from '@/api/services'
import { Badge, Button, Card, Chargement, Erreur, TitrePage } from '@/components/ui'
import type { ControleMonitoring, ModeleUtilise, StatutMonitoring } from '@/types/api'

const libellesStatut: Record<StatutMonitoring, string> = {
  ok: 'Opérationnel',
  attention: 'À vérifier',
  erreur: 'Indisponible',
  non_concerne: 'Non utilisé',
}

const tonsStatut = {
  ok: 'succes',
  attention: 'attention',
  erreur: 'danger',
  non_concerne: 'neutre',
} as const

function heureLocale(date: string) {
  const valeur = new Date(date)
  return Number.isNaN(valeur.getTime()) ? date : valeur.toLocaleString('fr-FR')
}

export function MonitoringPage() {
  const [controles, setControles] = useState<ControleMonitoring[] | null>(null)
  const [statutGlobal, setStatutGlobal] = useState<StatutMonitoring | null>(null)
  const [controleLe, setControleLe] = useState<string | null>(null)
  const [modele, setModele] = useState<ModeleUtilise | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [chargement, setChargement] = useState(true)

  const afficherRapport = useCallback((rapport: Awaited<ReturnType<typeof getMonitoring>>) => {
    setControles(rapport.controles)
    setStatutGlobal(rapport.statut_global)
    setControleLe(rapport.controle_le)
    setModele(rapport.modele ?? null)
  }, [])

  const actualiser = useCallback(async () => {
    setChargement(true)
    setErreur(null)
    try {
      afficherRapport(await getMonitoring())
    } catch (e: unknown) {
      setErreur(e instanceof Error ? e.message : 'Le contrôle a échoué.')
    } finally {
      setChargement(false)
    }
  }, [afficherRapport])

  useEffect(() => {
    let actif = true
    getMonitoring()
      .then((rapport) => actif && afficherRapport(rapport))
      .catch((e: unknown) => {
        if (actif) setErreur(e instanceof Error ? e.message : 'Le contrôle a échoué.')
      })
      .finally(() => actif && setChargement(false))
    return () => {
      actif = false
    }
  }, [afficherRapport])

  return (
    <div className="space-y-6">
      <TitrePage
        titre="État de l’outil"
        action={
          <Button variante="secondaire" chargement={chargement} onClick={() => void actualiser()}>
            Vérifier maintenant
          </Button>
        }
      >
        Contrôle des services et des données, sans générer ni enregistrer de devis.
      </TitrePage>

      {chargement && !controles && <Chargement texte="Vérification des services…" />}
      {erreur && <Erreur message={erreur} />}

      {controles && statutGlobal && (
        <>
          <Card className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-bold">Résultat du dernier contrôle</p>
              <p className="mt-1 text-sm text-muted">
                Vérifié le {controleLe ? heureLocale(controleLe) : '—'}
              </p>
            </div>
            <Badge ton={tonsStatut[statutGlobal]}>{libellesStatut[statutGlobal]}</Badge>
          </Card>

          {modele && (
            <Card
              titre="Modèle d’IA utilisé"
              action={
                <Badge ton={modele.fournisseur ? (modele.local ? 'succes' : 'marque') : 'danger'}>
                  {modele.fournisseur ? (modele.local ? 'Local' : 'En ligne') : 'Aucun'}
                </Badge>
              }
            >
              <p className="font-bold">{modele.nom}</p>
              <p className="mt-1 text-sm">{modele.detail}</p>
              <p className="mt-3 text-xs text-muted">
                Pré-devis, questions au référentiel, photo et dictée utilisent ce modèle. En local,
                Ollama est choisi s’il tourne ; en ligne, Groq prend le relais.
              </p>
            </Card>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {controles.map((controle) => (
              <Card
                key={controle.cle}
                titre={controle.nom}
                action={
                  <Badge ton={tonsStatut[controle.statut]}>
                    {libellesStatut[controle.statut]}
                  </Badge>
                }
              >
                <p className="text-sm">{controle.detail}</p>
                <p className="mt-3 font-mono text-xs text-muted">
                  Réponse en {controle.duree_ms} ms
                </p>
              </Card>
            ))}
          </div>
        </>
      )}

      <p className="text-sm text-muted">
        Cette page vérifie la disponibilité technique et quelques indicateurs de données. Elle ne
        valide pas la justesse métier des règles, n’exécute pas de génération de devis et ne remplace
        pas les tests automatisés.
      </p>
    </div>
  )
}
