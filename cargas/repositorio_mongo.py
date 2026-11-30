import hashlib
import os
from functools import lru_cache

from bson import ObjectId
from pymongo import MongoClient


@lru_cache(maxsize=1)
def coleccion():
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        raise ValueError("Falta configurar MONGODB_URI para conservar el original.")
    cliente = MongoClient(uri, serverSelectionTimeoutMS=5000)
    return cliente[os.environ.get("MONGODB_DB", "nuam")]["CsvOriginal"]


def guardar(carga, contenido):
    coleccion().insert_one(
        {
            "_id": ObjectId(carga.id_documento_mongo),
            "id_carga": carga.pk,
            "sha256": carga.hash_sha256,
            "contenido": contenido,
        }
    )


def recuperar(carga):
    doc = coleccion().find_one(
        {"_id": ObjectId(carga.id_documento_mongo), "id_carga": carga.pk}
    )
    if not doc or hashlib.sha256(doc["contenido"]).hexdigest() != carga.hash_sha256:
        raise ValueError("No se pudo verificar la integridad del original.")
    return doc["contenido"]
