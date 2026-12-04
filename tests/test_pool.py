"""Pool de conexiones: en producción (Postgres tras el pooler de Supabase en
modo sesión, límite de 15 clientes) el engine no debe retener conexiones
entre peticiones, porque cada instancia serverless de Vercel guardaba su
propio pool y entre todas agotaban los lugares (EMAXCONNSESSION)."""
from sqlalchemy.pool import NullPool

import models


def test_postgres_usa_nullpool():
    # create_engine no abre conexión: seguro sin un Postgres real
    e = models.crear_engine("postgresql+psycopg2://u:p@localhost:5432/db")
    try:
        assert isinstance(e.pool, NullPool)
    finally:
        e.dispose()


def test_sqlite_conserva_pool_normal(tmp_path):
    e = models.crear_engine(f"sqlite:///{tmp_path}/local.db")
    try:
        assert not isinstance(e.pool, NullPool)
    finally:
        e.dispose()
