import os
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient

# ==============================================================================
# 0. CONEXIÓN A MONGODB ATLAS
# ==============================================================================
env_path = Path(__file__).resolve().parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(env_path)

uri = os.environ.get("MONGO_URI")
if not uri:
    raise ValueError("No se encontró MONGO_URI en el archivo .env")

client = MongoClient(uri)
db_origen = client["mercabox"]
db_destino = client["mercabox_analitica"]

print("=== INICIANDO PROCESO ETL: mercabox -> mercabox_analitica ===\n")

# Extracción de las 3 colecciones
df_clientes = pd.DataFrame(list(db_origen["clientes"].find()))
df_productos = pd.DataFrame(list(db_origen["productos"].find()))
df_pedidos = pd.DataFrame(list(db_origen["pedidos"].find()))

print(f"Registros extraídos -> Clientes: {len(df_clientes)} | Productos: {len(df_productos)} | Pedidos: {len(df_pedidos)}")

# ==============================================================================
# T1: ELIMINAR PEDIDOS DUPLICADOS (mismo cliente_id y misma fecha)
# ==============================================================================
pedidos_antes = len(df_pedidos)
df_pedidos = df_pedidos.drop_duplicates(subset=["cliente_id", "fecha"], keep="first").copy()
pedidos_despues = len(df_pedidos)
print(f"\n[T1] Pedidos antes: {pedidos_antes} -> después de eliminar duplicados: {pedidos_despues} (eliminados: {pedidos_antes - pedidos_despues})")

# ==============================================================================
# T2: NORMALIZAR REGIÓN EN CLIENTES (strip + title -> 7 regiones únicas)
# ==============================================================================
regiones_antes = df_clientes["region"].nunique()
df_clientes["region"] = df_clientes["region"].astype(str).str.strip().str.title()
regiones_despues = df_clientes["region"].nunique()
print(f"[T2] Regiones únicas antes: {regiones_antes} -> después: {regiones_despues}")
print(f"     Regiones limpias: {sorted(df_clientes['region'].unique())}")

# ==============================================================================
# T4 (Parte 1): CONVERTIR FECHAS A DATETIME Y EXTRAER MES (AAAA-MM)
# ==============================================================================
df_pedidos["fecha"] = pd.to_datetime(df_pedidos["fecha"])
df_pedidos["mes"] = df_pedidos["fecha"].dt.strftime("%Y-%m")

df_clientes["fecha_registro"] = pd.to_datetime(df_clientes["fecha_registro"])
print(f"[T4] Fechas convertidas a datetime y columna 'mes' generada (rango: {df_pedidos['mes'].min()} a {df_pedidos['mes'].max()})")

# Renombrar _id para evitar colisiones al cruzar tablas
df_pedidos = df_pedidos.rename(columns={"_id": "pedido_id"})
df_clientes = df_clientes.rename(columns={"_id": "cliente_id", "nombre": "cliente_nombre"})
df_productos = df_productos.rename(columns={"_id": "producto_id", "nombre": "producto"})

# Limpiar campo campana (nulos o vacíos -> "Sin campaña")
df_pedidos["campana"] = df_pedidos["campana"].fillna("Sin campaña").replace("", "Sin campaña")

# ==============================================================================
# T5: DESANIDAR ITEMS (explode + json_normalize) Y CRUZAR COLECCIONES
# ==============================================================================
items_explode = df_pedidos[["pedido_id", "cliente_id", "fecha", "mes", "estado", "campana", "items"]].explode("items").reset_index(drop=True)
items_norm = pd.json_normalize(items_explode["items"])

df_items = pd.concat([items_explode.drop(columns=["items"]), items_norm], axis=1)
print(f"[T5] Ítems desanidados totales (de pedidos únicos): {len(df_items)}")

# Cruzar con productos (traer producto y categoria)
df_items = df_items.merge(
    df_productos[["producto_id", "producto", "categoria"]],
    on="producto_id",
    how="left"
)

# Cruzar con clientes (traer cliente_nombre, region y fecha_registro)
df_items = df_items.merge(
    df_clientes[["cliente_id", "cliente_nombre", "region", "fecha_registro"]],
    on="cliente_id",
    how="left"
)

# ==============================================================================
# T3: CONVERTIR precio_unitario Y cantidad A NUMÉRICO
# ==============================================================================
tipos_antes = df_items["precio_unitario"].apply(type).value_counts().to_dict()
df_items["precio_unitario"] = pd.to_numeric(df_items["precio_unitario"], errors="coerce").fillna(0)
df_items["cantidad"] = pd.to_numeric(df_items["cantidad"], errors="coerce").fillna(0).astype(int)
print(f"[T3] Tipos de precio_unitario antes: {tipos_antes} -> después: {df_items['precio_unitario'].dtype}")

# ==============================================================================
# T6: CALCULAR MÉTRICAS (monto, total del pedido, completado, cliente_nuevo)
# ==============================================================================
# 1. Monto por ítem
df_items["monto"] = df_items["cantidad"] * df_items["precio_unitario"]

# 2. Total por pedido (suma de monto de sus ítems)
totales_pedido = df_items.groupby("pedido_id", as_index=False)["monto"].sum().rename(columns={"monto": "total"})

# Armar DataFrame base para pedidos_limpios cruzando pedidos + clientes + total
df_pedidos_limpios = df_pedidos.merge(
    df_clientes[["cliente_id", "cliente_nombre", "region", "fecha_registro"]],
    on="cliente_id",
    how="left"
).merge(
    totales_pedido,
    on="pedido_id",
    how="left"
)
df_pedidos_limpios["total"] = df_pedidos_limpios["total"].fillna(0)

# 3. Indicador completado (1 si estado == 'Completado', si no 0)
df_pedidos_limpios["completado"] = (df_pedidos_limpios["estado"] == "Completado").astype(int)

# 4. Indicador cliente_nuevo (1 si año de registro == 2025, si no 0)
df_pedidos_limpios["cliente_nuevo"] = (df_pedidos_limpios["fecha_registro"].dt.year == 2025).astype(int)

print(f"[T6] Métricas calculadas -> Pedidos completados: {df_pedidos_limpios['completado'].sum()} de {len(df_pedidos_limpios)} | Pedidos de clientes nuevos (2025): {df_pedidos_limpios['cliente_nuevo'].sum()}")

# ==============================================================================
# PREPARAR COLECCIONES FINALES CON CAMPOS OBLIGATORIOS
# ==============================================================================
cols_pedidos_limpios = [
    "pedido_id", "cliente_id", "cliente_nombre", "region",
    "fecha", "mes", "estado", "campana", "total",
    "completado", "cliente_nuevo"
]
pedidos_limpios_final = df_pedidos_limpios[cols_pedidos_limpios].copy()

# Filtrar detalle_ventas: SOLO ítems de pedidos con estado "Completado"
cols_detalle_ventas = [
    "pedido_id", "mes", "region", "campana",
    "producto", "categoria", "cantidad", "precio_unitario", "monto"
]
detalle_ventas_final = df_items[df_items["estado"] == "Completado"][cols_detalle_ventas].copy()

# Convertir DataFrames a diccionarios (manteniendo fecha como objeto datetime nativo de Python para MongoDB Date)
records_pedidos = pedidos_limpios_final.to_dict(orient="records")
for rec in records_pedidos:
    rec["fecha"] = rec["fecha"].to_pydatetime()

records_detalle = detalle_ventas_final.to_dict(orient="records")

# ==============================================================================
# CARGA A mercabox_analitica (idempotente: reemplaza sin duplicar)
# ==============================================================================
db_destino["pedidos_limpios"].drop()
if records_pedidos:
    db_destino["pedidos_limpios"].insert_many(records_pedidos)

db_destino["detalle_ventas"].drop()
if records_detalle:
    db_destino["detalle_ventas"].insert_many(records_detalle)

print("\n=== CARGA FINALIZADA EN mercabox_analitica ===")
print(f"Colección 'pedidos_limpios': {db_destino['pedidos_limpios'].count_documents({})} documentos")
print(f"Colección 'detalle_ventas':  {db_destino['detalle_ventas'].count_documents({})} documentos")

client.close()