// Client HTTP unique : tous les appels à l'API passent par ici.

export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS !== 'false' // mocks par défaut
// Sans « / » final : « https://api.exemple.com/ » + « /dashboard » donnerait « //dashboard » (404)
const API_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/+$/, '')

export class ApiError extends Error {}

export async function api<T>(chemin: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_URL}${chemin}`, {
      ...init,
      // Une image (FormData) part en multipart : c'est le navigateur qui écrit l'en-tête.
      headers:
        init?.body instanceof FormData
          ? init.headers
          : { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError('Le serveur ne répond pas. Vérifiez votre connexion.')
  }
  if (!res.ok) throw new ApiError(`Erreur du serveur (${res.status}).`)
  return res.json() as Promise<T>
}

/** Lit les événements SSE d'une requête POST jusqu'à ce que le handler renvoie son résultat. */
export async function apiFlux<TEvent extends { type: string }, TResult>(
  chemin: string,
  init: RequestInit,
  traiter: (evenement: TEvent) => TResult | undefined,
): Promise<TResult> {
  let res: Response
  try {
    res = await fetch(`${API_URL}${chemin}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        ...init.headers,
      },
    })
  } catch {
    throw new ApiError('Le serveur ne répond pas. Vérifiez votre connexion.')
  }
  if (!res.ok) throw new ApiError(`Erreur du serveur (${res.status}).`)
  if (!res.body) throw new ApiError('Le serveur n’a pas ouvert le flux de progression.')

  const lecteur = res.body.getReader()
  const decodeur = new TextDecoder()
  let tampon = ''
  let resultat: TResult | undefined

  function traiterTrame(trame: string) {
    const donnees = trame
      .split('\n')
      .filter((ligne) => ligne.startsWith('data:'))
      .map((ligne) => ligne.slice(5).trimStart())
      .join('\n')
    if (!donnees) return

    let evenement: TEvent
    try {
      evenement = JSON.parse(donnees) as TEvent
    } catch (e: unknown) {
      if (e instanceof SyntaxError) {
        throw new ApiError('Le serveur a transmis une progression illisible.')
      }
      throw e
    }

    const valeur = traiter(evenement)
    if (valeur !== undefined) resultat = valeur
  }

  try {
    while (true) {
      const { done, value } = await lecteur.read()
      tampon += done ? decodeur.decode() : decodeur.decode(value, { stream: true })
      let separateur = tampon.indexOf('\n\n')
      while (separateur !== -1) {
        traiterTrame(tampon.slice(0, separateur))
        tampon = tampon.slice(separateur + 2)
        separateur = tampon.indexOf('\n\n')
      }
      if (done) break
    }
  } finally {
    lecteur.releaseLock()
  }

  if (resultat === undefined) {
    throw new ApiError('Le flux s’est terminé sans renvoyer le pré-devis.')
  }
  return resultat
}

/** Simule la latence réseau en mode mocks, pour voir les états de chargement. */
export const delai = <T>(valeur: T, ms = 400) =>
  new Promise<T>((resolve) => setTimeout(() => resolve(structuredClone(valeur)), ms))
