import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()
with GraphDatabase.driver(os.getenv("NEO4J_URI"),
        auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD"))) as db:
    db.verify_connectivity()
    print("Connexion OK")