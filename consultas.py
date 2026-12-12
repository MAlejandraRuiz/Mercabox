import os
from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient

# Cargar .env desde la carpeta actual o la carpeta padre
env_path = Path(__file__).resolve().parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(env_path)

uri = os.environ.get("MONGO_URI")
if not uri:
    raise ValueError("No se encontró MONGO_URI en el archivo .env")

client = MongoClient(uri)
db = client["mercabox"]

# Seleccionar automáticamente un cliente que tenga al menos un pedido "Completado"
pedido_ejemplo = db["pedidos"].find_one({"estado": "Completado"})
cliente_objetivo = pedido_ejemplo["cliente_id"] if pedido_ejemplo else "cli_169"

# ==============================================================================
# Q1: Filtro y proyección (pedidos "Completado" de un cliente -> fecha y estado)
# ==============================================================================
print(f"\n--- Q1: Pedidos 'Completado' del cliente {cliente_objetivo} ---")
q1_resultados = db["pedidos"].find(
    {"cliente_id": cliente_objetivo, "estado": "Completado"},
    {"_id": 0, "fecha": 1, "estado": 1}
)
for doc in q1_resultados:
    print(doc)

# ==============================================================================
# Q2: $unwind de items -> Top 5 productos con más unidades vendidas
# ==============================================================================
print("\n--- Q2: Top 5 productos con más unidades vendidas ---")
pipeline_q2 = [
    {"$unwind": "$items"},
    {
        "$group": {
            "_id": "$items.producto_id",
            "total_unidades": {"$sum": "$items.cantidad"}
        }
    },
    {"$sort": {"total_unidades": -1}},
    {"$limit": 5},
    {
        "$lookup": {
            "from": "productos",
            "localField": "_id",
            "foreignField": "_id",  # En productos el ID está en _id
            "as": "info_producto"
        }
    },
    {"$unwind": {"path": "$info_producto", "preserveNullAndEmptyArrays": True}},
    {
        "$project": {
            "_id": 0,
            "producto_id": "$_id",
            "nombre": "$info_producto.nombre",
            "total_unidades": 1
        }
    }
]
for doc in db["pedidos"].aggregate(pipeline_q2):
    print(doc)

# ==============================================================================
# Q3: $group por mes (extrayendo AAAA-MM con $substr) -> total vendido por mes
# ==============================================================================
print("\n--- Q3: Total vendido por mes ---")
pipeline_q3 = [
    {"$unwind": "$items"},
    {
        "$group": {
            "_id": {"$substr": ["$fecha", 0, 7]},
            "total_vendido": {
                "$sum": {
                    "$multiply": [
                        "$items.cantidad",
                        {"$toDouble": "$items.precio_unitario"}
                    ]
                }
            }
        }
    },
    {"$sort": {"_id": 1}},
    {
        "$project": {
            "_id": 0,
            "mes": "$_id",
            "total_vendido": {"$round": ["$total_vendido", 2]}
        }
    }
]
for doc in db["pedidos"].aggregate(pipeline_q3):
    print(doc)

# ==============================================================================
# Q4: $lookup entre pedidos y clientes -> contar pedidos por región
# ==============================================================================
print("\n--- Q4: Cantidad de pedidos por región ---")
pipeline_q4 = [
    {
        "$lookup": {
            "from": "clientes",
            "localField": "cliente_id",
            "foreignField": "_id",  # Cruza cliente_id de pedidos con _id de clientes
            "as": "cliente_info"
        }
    },
    {"$unwind": "$cliente_info"},
    {
        "$group": {
            "_id": "$cliente_info.region",
            "cantidad_pedidos": {"$sum": 1}
        }
    },
    {"$sort": {"cantidad_pedidos": -1}},
    {
        "$project": {
            "_id": 0,
            "region": "$_id",
            "cantidad_pedidos": 1
        }
    }
]
for doc in db["pedidos"].aggregate(pipeline_q4):
    print(doc)

client.close()