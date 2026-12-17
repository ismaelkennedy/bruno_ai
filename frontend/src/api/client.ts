// Client HTTP unique : tous les appels à l'API passent par ici.

export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS !== 'false' // mocks par défaut
const API_URL = import.meta.env.VITE_API_URL ?? ''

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

/** Simule la latence réseau en mode mocks, pour voir les états de chargement. */
export const delai = <T>(valeur: T, ms = 400) =>
  new Promise<T>((resolve) => setTimeout(() => resolve(structuredClone(valeur)), ms))
