"""Solo para pruebas locales sin MongoDB: arranca la API de Métricas con una base falsa en memoria.
Uso:  cd metrics-api && python tests/run_with_mongomock.py
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import uvicorn
from mongomock_motor import AsyncMongoMockClient

from app.core import database as db
from app.main import app

app.state.use_default_db = False
db.set_collection(AsyncMongoMockClient()["metrics"]["views"])
uvicorn.run(app, host="127.0.0.1", port=8002, log_level="warning")
