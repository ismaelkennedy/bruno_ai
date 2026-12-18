"""Vérifie à la main la connexion au graphe Neo4j (script, pas un test automatique).

    uv run python tests/verifier_neo4j.py

Passe par la même fonction que l'API (rag.lire) : NEO4J_ACCES=https dans .env permet de
se connecter même si le réseau bloque le port 7687 (Wi-Fi d'école ou d'entreprise).
Le nom ne commence pas par « test_ » : pytest ne le lance pas, il a besoin du vrai graphe.
"""
from backend.app.rag.rag import lire


def main():
    produits = lire("MATCH (p:Produit) RETURN count(p) AS nombre")[0]["nombre"]
    regles = lire("MATCH (r:Regle) RETURN count(r) AS nombre")[0]["nombre"]
    print(f"Connexion OK : {produits} produit(s) et {regles} règle(s) dans le graphe.")


if __name__ == "__main__":
    main()
