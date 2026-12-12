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

# ==============================================================================
# 1. CREATE: Insertar un cliente nuevo (con el mismo esquema de clientes)
# ==============================================================================
print("\n--- 1. CREATE: Insertando nuevo cliente ---")
nuevo_cliente = {
    "_id": "cli_999",
    "nombre": "Camila Valdés",
    "email": "camila.valdes999@correo-ejemplo.com",
    "region": "Metropolitana",
    "fecha_registro": "2025-05-15T10:30:00"
}
# Limpiar por si el script se ejecuta más de una vez
db["clientes"].delete_one({"_id": "cli_999"})

res_insert = db["clientes"].insert_one(nuevo_cliente)
print(f"Cliente insertado con _id: {res_insert.inserted_id}")

# ==============================================================================
# 2. READ: Leer e imprimir el cliente recién creado
# ==============================================================================
print("\n--- 2. READ: Consultando cliente creado ---")
cliente_encontrado = db["clientes"].find_one({"_id": "cli_999"})
print("Documento recuperado:", cliente_encontrado)

# ==============================================================================
# 3. UPDATE: Actualizar el precio de un producto específico
# ==============================================================================
print("\n--- 3. UPDATE: Actualizando precio de un producto ---")
producto_objetivo = db["productos"].find_one({})
prod_id = producto_objetivo["_id"]
precio_anterior = producto_objetivo["precio"]
nuevo_precio = precio_anterior + 5000

print(f"Producto seleccionado: {prod_id} ({producto_objetivo.get('nombre')})")
print(f"Precio anterior: ${precio_anterior}")

res_update = db["productos"].update_one(
    {"_id": prod_id},
    {"$set": {"precio": nuevo_precio}}
)
producto_actualizado = db["productos"].find_one({"_id": prod_id})
print(f"Documentos modificados: {res_update.modified_count}")
print(f"Nuevo precio verificado en BD: ${producto_actualizado['precio']}")

# Restaurar precio original para no alterar los datos base
db["productos"].update_one(
    {"_id": prod_id},
    {"$set": {"precio": precio_anterior}}
)
print(f"(Precio restaurado a ${precio_anterior} para mantener integridad del caso)")

# ==============================================================================
# 4. DELETE: Eliminar el cliente creado en el paso 1
# ==============================================================================
print("\n--- 4. DELETE: Eliminando cliente de prueba ---")
res_delete = db["clientes"].delete_one({"_id": "cli_999"})
print(f"Documentos eliminados: {res_delete.deleted_count}")

verificacion = db["clientes"].find_one({"_id": "cli_999"})
print("Verificación tras eliminar:", verificacion)

client.close()