# MercaBox - Analítica de Ventas NoSQL

Proyecto de ingeniería y analítica de datos implementado sobre MongoDB Atlas y Python. El sistema ingesta datos transaccionales crudos (`mercabox`), ejecuta un pipeline ETL idempotente para generar una capa analítica curada (`mercabox_analitica`) y expone métricas de negocio mediante una API REST en Flask y un tablero ejecutivo en MongoDB Atlas Charts.

## Estructura del Proyecto

```text
Mercabox/
├── .env.example          # Plantilla para la cadena de conexión de MongoDB Atlas
├── .gitignore            # Exclusión de credenciales (.env) y archivos temporales
├── README.md             # Documentación e instrucciones de uso
├── requirements.txt      # Dependencias de Python
├── clientes.json         # Datos maestros de clientes
├── productos.json        # Catálogo maestro de productos
├── pedidos.json          # Registro inicial de pedidos
├── cargar.py             # Carga inicial de archivos JSON a MongoDB Atlas
├── consultas.py          # Consultas analíticas y agregaciones sobre datos crudos
├── crud.py               # Validación de operaciones CRUD
├── agregar_pedidos.py    # Carga incremental de nuevos pedidos
├── etl.py                # Pipeline ETL de limpieza, cruce y desnormalización
└── api.py                # API REST en Flask para consulta de KPIs y rankings