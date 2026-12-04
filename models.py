import os
from datetime import datetime, timezone
from sqlalchemy import (create_engine, Column, Integer, String, DateTime, Date, Float,
                        JSON, Boolean, ForeignKey, Text, UniqueConstraint)
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from sqlalchemy.pool import NullPool

# >>> CAMBIA TU_CONTRASEÑA (o define la variable de entorno DATABASE_URL)
# En producción la cadena debe empezar con postgresql+psycopg2://
URL = os.getenv("DATABASE_URL", "postgresql://postgres:ocac@localhost:5432/ocac_db")


def crear_engine(url):
    if url.startswith("postgresql"):
        # Producción (Vercel serverless + pooler de Supabase en modo sesión):
        # el pooler admite solo 15 clientes en total y cada instancia tibia
        # de Vercel retenía su propio QueuePool (5+10), agotando los lugares
        # (EMAXCONNSESSION, 2026-12-04). Con NullPool no se guarda ninguna
        # conexión entre peticiones: se abre al usarla y se cierra al soltarla,
        # que es la práctica estándar serverless con pooler externo.
        return create_engine(url, poolclass=NullPool,
                             connect_args={"connect_timeout": 10})
    return create_engine(url, pool_pre_ping=True)  # SQLite local / pruebas


engine = crear_engine(URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()
now = lambda: datetime.now(timezone.utc)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    nombre = Column(String(100))
    hashed_password = Column(String(255), nullable=False)
    rol = Column(String(20), default="medico")  # admin | medico | quimico | recepcion
    especialidad = Column(String(100), default="")
    activo = Column(Boolean, default=True)
    intentos = Column(Integer, default=0)
    bloqueado_hasta = Column(DateTime(timezone=True))


class Paciente(Base):
    __tablename__ = "pacientes"
    id = Column(Integer, primary_key=True)
    expediente = Column(String(30), unique=True, index=True, nullable=False)
    nombre = Column(String(120), nullable=False)
    sexo = Column(String(1), default="M")
    fecha_nac = Column(String(10))
    nss = Column(String(11), index=True)  # número de seguro social: opcional, no único


class Orden(Base):
    """Orden de laboratorio (giro a hospital).

    El estado visible se calcula desde las líneas (Pendiente / En proceso / Hecha);
    solo Entregada y Cancelada se guardan (estado_final) porque son acciones manuales.
    Las columnas tipo_analisis/resultados/estado/prioridad son del modelo anterior:
    se conservan dormidas tras la migración para no perder el rastro.
    """
    __tablename__ = "ordenes"
    __table_args__ = (UniqueConstraint("folio_fecha", "folio_num", name="uq_folio_dia"),)
    id = Column(Integer, primary_key=True)
    folio = Column(String(20), unique=True, index=True)       # DDMMAAAA-NNNNN
    folio_anterior = Column(String(20), index=True)           # folio previo a la migración
    folio_fecha = Column(Date, index=True)
    folio_num = Column(Integer)
    paciente_id = Column(Integer, ForeignKey("pacientes.id"), index=True)
    paciente = relationship("Paciente")
    solicitante = Column(String(100), default="")             # médico solicitante (obligatorio)
    creado_por = Column(String(50), default="")               # quién la capturó en el sistema
    sintomas = Column(JSON, default=list)
    diagnostico = Column(Text, default="")                    # diagnóstico presuntivo (obligatorio)
    prioridad_txt = Column(String(10), default="Rutina")      # Urgente | Rutina
    observaciones = Column(Text, default="")
    estado_final = Column(String(20), index=True)             # None | Entregada | Cancelada
    entregada_por = Column(String(50))
    entregada_en = Column(DateTime(timezone=True))
    cancelada_por = Column(String(50))
    cancelada_en = Column(DateTime(timezone=True))
    motivo_cancelacion = Column(Text)
    orden_original_id = Column(Integer, ForeignKey("ordenes.id"), index=True)
    motivo_correccion = Column(Text)
    sugeridos = Column(JSON)                                  # qué sugirió el motor vs qué se ordenó
    creado = Column(DateTime(timezone=True), default=now)
    actualizado = Column(DateTime(timezone=True), default=now, onupdate=now)
    eliminado = Column(Boolean, default=False)  # borrado lógico: nunca se pierde el rastro clínico
    # --- columnas del modelo anterior (dormidas tras la migración) ---
    tipo_analisis = Column(String(80))
    estado = Column(String(20), index=True)
    prioridad = Column(Integer, default=3)
    resultados = Column(JSON)
    lineas = relationship("Linea", back_populates="orden", cascade="all, delete-orphan",
                          order_by="Linea.orden_visual")


class Linea(Base):
    """Una línea de la orden: un elemento de análisis (suelto o dentro de un paquete)."""
    __tablename__ = "lineas"
    id = Column(Integer, primary_key=True)
    orden_id = Column(Integer, ForeignKey("ordenes.id"), index=True, nullable=False)
    orden = relationship("Orden", back_populates="lineas")
    clave = Column(String(60), index=True, nullable=False)    # clave del catálogo
    nombre = Column(String(120), nullable=False)
    grupo = Column(String(120))                               # paquete al que pertenece (si aplica)
    area = Column(String(60))
    serie = Column(String(30))                                # toma seriada: 0 h / Set 1 / Muestra 2…
    tipo_resultado = Column(String(20), default="numerico")   # numerico|cualitativo|semicuantitativo|descriptivo
    estado = Column(String(20), default="Sin resultado")      # Sin resultado|Con resultado|No realizada|No calculada
    valor_num = Column(Float)
    valor_txt = Column(String(2000))
    operador = Column(String(2))                              # < o > (límite de detección)
    unidad = Column(String(30), default="")
    flag = Column(String(20))                                 # normal|bajo|alto|crítico|anormal
    # Instantánea del rango aplicado al guardar el resultado (versionado §4.7)
    ref_min = Column(Float)
    ref_max = Column(Float)
    crit_bajo = Column(Float)
    crit_alto = Column(Float)
    rango_version = Column(Integer)
    ref_individualizada = Column(Boolean, default=True)
    calculado = Column(Boolean, default=False)
    motivo = Column(String(60))                               # motivo de No realizada / No calculada
    motivo_texto = Column(Text)                               # texto libre si motivo = Otro
    tipo_muestra = Column(String(80))
    glucosa_tipo = Column(String(20))                         # ayuno|casual|postprandial (solo glucosa)
    ayuno = Column(Boolean)                                   # solo triglicéridos / perfil de lípidos
    capturado_por = Column(String(50))
    capturado_en = Column(DateTime(timezone=True))
    orden_visual = Column(Integer, default=0)


class Rango(Base):
    """Rangos de referencia versionados (§4.7). Se siembran desde catalogo.py;
    una nueva versión (p. ej. troponina de alta sensibilidad) se carga sin
    rehacer el catálogo y los resultados guardados conservan su instantánea."""
    __tablename__ = "rangos"
    id = Column(Integer, primary_key=True)
    clave = Column(String(60), index=True, nullable=False)
    sexo = Column(String(1), default="*")                     # M | F | *
    edad_min_dias = Column(Integer, default=0)
    edad_max_dias = Column(Integer)                           # None = sin límite
    unidad = Column(String(30), default="")
    ref_min = Column(Float)
    ref_max = Column(Float)
    crit_bajo = Column(Float)
    crit_alto = Column(Float)
    version = Column(Integer, default=1)
    vigente_desde = Column(DateTime(timezone=True), default=now)


class ContadorFolio(Base):
    """Consecutivo diario de folios. Solo crece: un folio cancelado queda quemado."""
    __tablename__ = "contador_folio"
    fecha = Column(Date, primary_key=True)
    ultimo = Column(Integer, default=0)


class Auditoria(Base):
    __tablename__ = "auditoria"
    id = Column(Integer, primary_key=True)
    usuario = Column(String(50), nullable=False)
    accion = Column(String(120), nullable=False)
    folio = Column(String(20), index=True)
    datos_previos = Column(JSON)
    datos_nuevos = Column(JSON)
    fecha = Column(DateTime(timezone=True), default=now)
