import os
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify
from pymongo import MongoClient

# ==============================================================================
# 0. CONFIGURACIÓN Y CONEXIÓN A MONGODB ATLAS
# ==============================================================================
env_path = Path(__file__).resolve().parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(env_path)

uri = os.environ.get("MONGO_URI")
if not uri:
    raise ValueError("No se encontró MONGO_URI en el archivo .env")

client = MongoClient(uri)
db = client["mercabox_analitica"]

app = Flask(__name__)
app.json.ensure_ascii = False  # Permite mostrar tildes y caracteres en español correctamente

# ==============================================================================
# RUTA DE BIENVENIDA (OPCIONAL PARA NAVEGACIÓN RÁPIDA)
# ==============================================================================
@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "servicio": "API MercaBox Analítica",
        "endpoints_disponibles": [
            "GET /kpis",
            "GET /top-productos"
        ]
    })

# ==============================================================================
# ENDPOINT 1: GET /kpis
# ==============================================================================
@app.route("/kpis", methods=["GET"])
def obtener_kpis():
    # 1. Ventas totales y Ticket promedio (solo pedidos con estado == "Completado")
    pipeline_completados = [
        {"$match": {"estado": "Completado"}},
        {
            "$group": {
                "_id": None,
                "ventas_totales": {"$sum": "$total"},
                "ticket_promedio": {"$avg": "$total"}
            }
        }
    ]
    res_completados = list(db["pedidos_limpios"].aggregate(pipeline_completados))
    ventas_totales = res_completados[0]["ventas_totales"] if res_completados else 0
    ticket_promedio = res_completados[0]["ticket_promedio"] if res_completados else 0

    # 2. Tasa de conversión % y Pedidos de clientes nuevos % (sobre todos los pedidos limpios)
    pipeline_tasas = [
        {
            "$group": {
                "_id": None,
                "tasa_conversion_pct": {"$avg": {"$multiply": ["$completado", 100]}},
                "pedidos_clientes_nuevos_pct": {"$avg": {"$multiply": ["$cliente_nuevo", 100]}}
            }
        }
    ]
    res_tasas = list(db["pedidos_limpios"].aggregate(pipeline_tasas))
    tasa_conversion = res_tasas[0]["tasa_conversion_pct"] if res_tasas else 0
    pedidos_clientes_nuevos = res_tasas[0]["pedidos_clientes_nuevos_pct"] if res_tasas else 0

    return jsonify({
        "ventas_totales": round(ventas_totales, 2),
        "ticket_promedio": round(ticket_promedio, 2),
        "tasa_conversion_porcentaje": round(tasa_conversion, 2),
        "pedidos_clientes_nuevos_porcentaje": round(pedidos_clientes_nuevos, 2)
    })

# ==============================================================================
# ENDPOINT 2: GET /top-productos
# ==============================================================================
@app.route("/top-productos", methods=["GET"])
def obtener_top_productos():
    pipeline_top = [
        {
            "$group": {
                "_id": "$producto",
                "monto_total_vendido": {"$sum": "$monto"},
                "unidades_vendidas": {"$sum": "$cantidad"}
            }
        },
        {"$sort": {"monto_total_vendido": -1}},
        {"$limit": 5},
        {
            "$project": {
                "_id": 0,
                "producto": "$_id",
                "monto_total_vendido": {"$round": ["$monto_total_vendido", 2]},
                "unidades_vendidas": 1
            }
        }
    ]
    top_productos = list(db["detalle_ventas"].aggregate(pipeline_top))
    return jsonify(top_productos)

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)