import json, os
from datetime import timedelta, timezone, datetime, date
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, text
import models as m, security as sec, logic, catalogo as cat
from models import get_db
import extras

app = FastAPI(title="MonOCAC — Sistema de Laboratorio Clínico")

# ---------- Alertas en tiempo real (WebSocket autenticado) ----------
class Hub:
    def __init__(s): s.c = []
    async def connect(s, w): await w.accept(); s.c.append(w)
    def drop(s, w):
        if w in s.c: s.c.remove(w)
    async def alert(s, msg):
        for w in list(s.c):
            try: await w.send_text(json.dumps(msg))
            except Exception: s.drop(w)
hub = Hub()


@app.websocket("/ws/alertas")
async def ws(w: WebSocket, token: str = Query(...)):
    try: sec.decode(token)
    except HTTPException:
        await w.close(code=4401); return
    await hub.connect(w)
    try:
        while True: await w.receive_text()
    except WebSocketDisconnect:
        hub.drop(w)


# ---------- Utilidades ----------
def audit(db, user, accion, folio=None, prev=None, new=None):
    db.add(m.Auditoria(usuario=user, accion=accion, folio=folio, datos_previos=prev, datos_nuevos=new))


def rangos_db(db, clave):
    rows = db.query(m.Rango).filter_by(clave=clave).order_by(m.Rango.version.desc()).all()
    if not rows:
        return None
    vmax = rows[0].version
    return [{"sexo": r.sexo, "edad_min_dias": r.edad_min_dias, "edad_max_dias": r.edad_max_dias,
             "ref_min": r.ref_min, "ref_max": r.ref_max, "crit_bajo": r.crit_bajo,
             "crit_alto": r.crit_alto, "version": r.version, "unidad": r.unidad}
            for r in rows if r.version == vmax]


def siguiente_folio(db, fecha):
    """Consecutivo diario atómico: nunca retrocede ni reutiliza (§4.1)."""
    num = db.execute(text(
        "INSERT INTO contador_folio (fecha, ultimo) VALUES (:f, 1) "
        "ON CONFLICT (fecha) DO UPDATE SET ultimo = contador_folio.ultimo + 1 "
        "RETURNING ultimo"), {"f": fecha}).scalar()
    if num > 99999:
        raise HTTPException(422, "Se superó el máximo de folios del día (99,999)")
    return num


def asignar_folio(db, orden, fecha=None):
    fecha = fecha or logic.hoy_local()
    num = siguiente_folio(db, fecha)
    orden.folio_fecha, orden.folio_num = fecha, num
    orden.folio = logic.formato_folio(fecha, num)


def acuses_de(db, ordenes):
    """Acuses por orden (folio actual y anterior a la migración)."""
    r = {}
    folios = {}
    for o in ordenes:
        folios[o.folio] = o.id
        if o.folio_anterior:
            folios[o.folio_anterior] = o.id
    if not folios:
        return r
    rows = db.query(m.Auditoria).filter(m.Auditoria.accion == "Alerta crítica acusada",
                                        m.Auditoria.folio.in_(list(folios))).order_by(m.Auditoria.id).all()
    for a in rows:
        d = a.datos_nuevos or {}
        if d.get("parametro"):
            r.setdefault(folios[a.folio], {})[d["parametro"]] = {
                "por": d.get("nombre") or a.usuario,
                "cuando": a.fecha.isoformat() if a.fecha else None}
    return r


def linea_out(l):
    return {"id": l.id, "clave": l.clave, "nombre": l.nombre, "grupo": l.grupo, "area": l.area,
            "serie": l.serie, "tipo": l.tipo_resultado, "estado": l.estado,
            "valor": l.valor_num, "valor_txt": l.valor_txt, "operador": l.operador,
            "unidad": l.unidad, "flag": l.flag, "ref_min": l.ref_min, "ref_max": l.ref_max,
            "crit_bajo": l.crit_bajo, "crit_alto": l.crit_alto,
            "ref_individualizada": l.ref_individualizada, "calculado": l.calculado,
            "motivo": l.motivo, "motivo_texto": l.motivo_texto, "tipo_muestra": l.tipo_muestra,
            "glucosa_tipo": l.glucosa_tipo, "ayuno": l.ayuno,
            "capturado_por": l.capturado_por,
            "capturado_en": l.capturado_en.isoformat() if l.capturado_en else None,
            "opciones": cat.ANALITOS.get(l.clave, {}).get("opciones")}


def out(o, db=None):
    hechas, total = logic.progreso(o)
    grupos = []
    for l in o.lineas:
        g = l.grupo or l.nombre
        if g not in grupos:
            grupos.append(g)
    original = db.get(m.Orden, o.orden_original_id) if (db and o.orden_original_id) else None
    corregida = None
    if db:
        c = db.query(m.Orden).filter_by(orden_original_id=o.id, eliminado=False).first()
        corregida = c.folio if c else None
    return {"id": o.id, "folio": o.folio, "folio_anterior": o.folio_anterior,
            "expediente": o.paciente.expediente, "paciente": o.paciente.nombre,
            "sexo": o.paciente.sexo, "fecha_nac": o.paciente.fecha_nac, "nss": o.paciente.nss,
            "edad": logic.edad_texto(o.paciente.fecha_nac, o.creado),
            "solicitante": o.solicitante, "creado_por": o.creado_por,
            "sintomas": o.sintomas or [], "diagnostico": o.diagnostico or "",
            "prioridad": o.prioridad_txt or "Rutina", "observaciones": o.observaciones or "",
            "estado": logic.estado_orden(o), "progreso": [hechas, total],
            "critico": logic.hay_critico_lineas(o.lineas),
            "analisis_resumen": grupos, "areas": sorted({l.area for l in o.lineas if l.area}),
            "lineas": [linea_out(l) for l in o.lineas],
            "orden_original": original.folio if original else None,
            "motivo_correccion": o.motivo_correccion, "corregida_por": corregida,
            "entregada_por": o.entregada_por,
            "entregada_en": o.entregada_en.isoformat() if o.entregada_en else None,
            "cancelada_por": o.cancelada_por, "motivo_cancelacion": o.motivo_cancelacion,
            "creado": o.creado.isoformat() if o.creado else None}


def get_o(db, id):
    o = db.get(m.Orden, id)
    if not o or o.eliminado:
        raise HTTPException(404, "Orden no encontrada")
    return o


def no_bloqueada(o):
    if o.estado_final == "Entregada":
        raise HTTPException(409, "Una orden entregada ya no se puede modificar")
    if o.estado_final == "Cancelada":
        raise HTTPException(409, "Una orden cancelada ya no se puede modificar")


def crear_lineas(orden, items, glucosa_tipo=None, ayuno=None):
    """items: [(clave, serie, grupo)] ya expandidos y deduplicados."""
    for i, (clave, serie, grupo) in enumerate(items):
        a = cat.ANALITOS[clave]
        orden.lineas.append(m.Linea(
            clave=clave, nombre=a["nombre"], grupo=grupo, area=a["area"], serie=serie,
            tipo_resultado=a["tipo"], unidad=a["unidad"], calculado=a["calculado"],
            estado="Sin resultado",
            tipo_muestra=a["muestra"], orden_visual=i,
            glucosa_tipo=(glucosa_tipo or "ayuno") if a["glucosa_tipo"] else None,
            ayuno=ayuno if a["ayuno"] else None))


def items_de_payload(d):
    if d.lineas:
        items, vistos = [], set()
        for it in d.lineas:
            clave = it.get("clave")
            if clave not in cat.ANALITOS:
                raise HTTPException(422, f"El análisis no existe en el catálogo: {clave}")
            k = (clave, it.get("serie"))
            if k not in vistos:
                vistos.add(k)
                items.append((clave, it.get("serie"), it.get("grupo")))
        return items
    claves = d.analisis or []
    for c in claves:
        if c not in cat.ANALITOS and c not in cat.PAQUETES and c not in cat.PREDEFINIDOS:
            raise HTTPException(422, f"El análisis no existe en el catálogo: {c}")
    return logic.expandir(claves)


# ---------- Esquemas ----------
class OrdenIn(BaseModel):
    expediente: str = Field(min_length=3, max_length=30)
    nombre: str = Field(min_length=3, max_length=120)
    sexo: str = Field("M", pattern="^[MF]$")
    fecha_nac: str | None = None
    nss: str | None = Field(None, pattern=r"^\d{11}$")
    solicitante: str = Field(min_length=2, max_length=100)
    sintomas: list[str] = []
    diagnostico: str = Field(min_length=3)
    prioridad: str = Field("Rutina", pattern="^(Urgente|Rutina)$")
    observaciones: str = ""
    analisis: list[str] = []
    lineas: list[dict] = []
    glucosa_tipo: str | None = Field(None, pattern="^(ayuno|casual|postprandial)$")
    ayuno: bool | None = None
    sugeridos: list[str] = []


class CapturaIn(BaseModel):
    lineas: list[dict]  # [{id, valor, operador?, confirmado?}]


class NoRealizadaIn(BaseModel):
    motivo: str = Field(pattern="^(Muestra insuficiente|Hemolizada|Rechazada|Otro)$")
    motivo_texto: str = ""


class CancelarIn(BaseModel):
    motivo: str = Field(min_length=3)


class CorreccionIn(BaseModel):
    motivo: str = Field(min_length=3)
    diagnostico: str = ""
    prioridad: str = Field("Urgente", pattern="^(Urgente|Rutina)$")
    analisis: list[str] = []
    lineas: list[dict] = []


class SolicitanteIn(BaseModel):
    solicitante: str = Field(min_length=2, max_length=100)
    motivo: str = Field(min_length=3)


class AcuseIn(BaseModel):
    parametro: str


class SugerenciasIn(BaseModel):
    diagnostico: str = ""
    sintomas: list[str] = []
    sexo: str = "M"
    fecha_nac: str | None = None


# ---------- Autenticación ----------
@app.post("/api/auth/login")
def login(f: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)):
    u = db.query(m.Usuario).filter_by(username=f.username).first()
    bh = u.bloqueado_hasta if u else None
    if bh and (bh if bh.tzinfo else bh.replace(tzinfo=timezone.utc)) > m.now():
        raise HTTPException(429, "Cuenta bloqueada 10 minutos por intentos fallidos")
    if not u or not u.activo or not sec.check_pw(f.password, u.hashed_password):
        if u:
            u.intentos += 1
            if u.intentos >= 5:
                u.bloqueado_hasta, u.intentos = m.now() + timedelta(minutes=10), 0
            audit(db, u.username, "Login fallido"); db.commit()
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    u.intentos = 0; audit(db, u.username, "Login"); db.commit()
    return {"access_token": sec.make_token(u.username, u.rol), "token_type": "bearer",
            "usuario": u.username, "nombre": u.nombre, "rol": u.rol,
            "especialidad": u.especialidad or ""}


# ---------- Catálogo y sugerencias ----------
@app.get("/api/catalogo")
def catalogo(u=Depends(sec.user)):
    return {
        "analitos": {k: {"nombre": a["nombre"], "area": a["area"], "unidad": a["unidad"],
                         "tipo": a["tipo"], "muestra": a["muestra"], "tubo": a["tubo"],
                         "sinonimos": a["sinonimos"], "calculado": a["calculado"],
                         "opciones": a["opciones"], "ayuno": a["ayuno"],
                         "glucosa_tipo": a["glucosa_tipo"]}
                     for k, a in cat.ANALITOS.items() if a["fase"] == 1},
        "paquetes": {k: {"nombre": p["nombre"], "area": p["area"], "sinonimos": p["sinonimos"],
                         "elementos": [{"clave": e[0] if isinstance(e, tuple) else e,
                                        "serie": e[1] if isinstance(e, tuple) else None}
                                       for e in p["elementos"]]}
                     for k, p in cat.PAQUETES.items() if p["fase"] == 1},
        "predefinidos": {k: {"nombre": v[0], "contenido": v[1]} for k, v in cat.PREDEFINIDOS.items()},
        "sintomas": cat.SINTOMAS,
    }


@app.post("/api/sugerencias")
def sugerencias(d: SugerenciasIn, u=Depends(sec.user)):
    dias = logic.edad_dias(d.fecha_nac, logic.hoy_local())
    return logic.sugerencias(d.diagnostico, d.sintomas, d.sexo, dias)


# ---------- Órdenes ----------
def _texto_busqueda(o):
    partes = [o.folio, o.folio_anterior or "", o.paciente.nombre, o.paciente.expediente,
              o.paciente.nss or "", o.solicitante or "", o.diagnostico or ""]
    partes += [l.nombre for l in o.lineas] + [l.clave for l in o.lineas]
    return logic.normalizar(" ".join(partes))


@app.get("/api/ordenes")
def listar(q: str = "", estado: str = "", prioridad: str = "", area: str = "",
           dia: str = "", desde: str = "", hasta: str = "", hechas: str = "",
           db=Depends(get_db), u=Depends(sec.user)):
    """Vista principal por defecto: hoy + pendientes de días anteriores, sin
    entregadas ni canceladas. La búsqueda y los filtros explícitos encuentran todo."""
    todas = (db.query(m.Orden).join(m.Paciente).filter(m.Orden.eliminado == False)
             .order_by(m.Orden.creado).limit(1000).all())
    hoy = logic.hoy_local()
    pendientes_anteriores = sum(
        1 for o in todas if not o.estado_final and logic.fecha_local(o.creado) < hoy)
    filtrando = bool(q or estado or dia or desde or hasta or hechas)
    res = []
    for o in todas:
        est = logic.estado_orden(o)
        if q:
            original = db.get(m.Orden, o.orden_original_id) if o.orden_original_id else None
            texto = _texto_busqueda(o) + " " + logic.normalizar(original.folio if original else "")
            if logic.normalizar(q) not in texto:
                continue
        elif not filtrando:
            if o.estado_final:
                continue
            if logic.fecha_local(o.creado) < hoy and est not in ("Pendiente", "En proceso", "Hecha"):
                continue
        if estado and est != estado:
            continue
        if hechas == "hechas" and est not in ("Hecha", "Entregada"):
            continue
        if hechas == "no_hechas" and est not in ("Pendiente", "En proceso"):
            continue
        if hechas == "canceladas" and est != "Cancelada":
            continue
        if dia and (o.folio_fecha is None or o.folio_fecha.isoformat() != dia):
            continue
        if desde and (o.folio_fecha is None or o.folio_fecha.isoformat() < desde):
            continue
        if hasta and (o.folio_fecha is None or o.folio_fecha.isoformat() > hasta):
            continue
        if prioridad and (o.prioridad_txt or "Rutina") != prioridad:
            continue
        if area and area not in {l.area for l in o.lineas}:
            continue
        res.append(o)

    def clave_orden(o):
        est = logic.estado_orden(o)
        if est == "Entregada":
            return (1, -(o.entregada_en.timestamp() if o.entregada_en else 0))
        if est == "Cancelada":
            return (2, -(o.cancelada_en.timestamp() if o.cancelada_en else 0))
        return (0, 0 if o.prioridad_txt == "Urgente" else 1, o.creado.timestamp() if o.creado else 0)
    res.sort(key=clave_orden)
    res = res[:300]
    ac = acuses_de(db, res)
    ordenes = []
    for o in res:
        d = out(o, db)
        d["acuses"] = ac.get(o.id, {})
        ordenes.append(d)
    return {"ordenes": ordenes, "total": len(ordenes),
            "entregadas": sum(1 for o in res if o.estado_final == "Entregada"),
            "pendientes_anteriores": pendientes_anteriores}


@app.post("/api/ordenes", status_code=201)
def crear(d: OrdenIn, db=Depends(get_db), u=Depends(sec.roles("admin", "medico", "recepcion"))):
    items = items_de_payload(d)
    if not items:
        raise HTTPException(422, "Selecciona al menos un análisis")
    p = db.query(m.Paciente).filter_by(expediente=d.expediente).first()
    if not p:
        p = m.Paciente(expediente=d.expediente, nombre=d.nombre, sexo=d.sexo,
                       fecha_nac=d.fecha_nac, nss=d.nss)
        db.add(p); db.flush()
    else:
        p.nombre, p.sexo, p.fecha_nac = d.nombre, d.sexo, d.fecha_nac
        if d.nss:
            p.nss = d.nss
    o = m.Orden(paciente_id=p.id, solicitante=d.solicitante, creado_por=u["sub"],
                sintomas=d.sintomas, diagnostico=d.diagnostico, prioridad_txt=d.prioridad,
                observaciones=d.observaciones,
                sugeridos={"sugeridos": d.sugeridos, "ordenados": [i[0] for i in items]})
    asignar_folio(db, o)
    crear_lineas(o, items, d.glucosa_tipo, d.ayuno)
    db.add(o); db.flush()
    audit(db, u["sub"], "Orden creada", o.folio, None,
          {"solicitante": d.solicitante, "creado_por": u["sub"], "prioridad": d.prioridad,
           "diagnostico": d.diagnostico, "analisis": [i[0] for i in items]})
    db.commit(); db.refresh(o)
    return out(o, db)


@app.put("/api/ordenes/{id}")
def editar(id: int, d: OrdenIn, db=Depends(get_db), u=Depends(sec.roles("admin", "medico", "recepcion"))):
    o = get_o(db, id)
    no_bloqueada(o)
    items = items_de_payload(d)
    if not items:
        raise HTTPException(422, "Selecciona al menos un análisis")
    prev = {"solicitante": o.solicitante, "prioridad": o.prioridad_txt,
            "diagnostico": o.diagnostico, "obs": o.observaciones}
    demo_cambio = (o.paciente.sexo != d.sexo or o.paciente.fecha_nac != d.fecha_nac)
    o.paciente.nombre, o.paciente.sexo, o.paciente.fecha_nac = d.nombre, d.sexo, d.fecha_nac
    if d.nss:
        o.paciente.nss = d.nss
    o.solicitante, o.sintomas, o.diagnostico = d.solicitante, d.sintomas, d.diagnostico
    o.prioridad_txt, o.observaciones = d.prioridad, d.observaciones
    # Líneas: se conservan las resueltas; se agregan/quitan las sin resultado.
    actuales = {(l.clave, l.serie): l for l in o.lineas}
    deseadas = {(c, s): g for c, s, g in items}
    for k, l in list(actuales.items()):
        if k not in deseadas:
            if l.estado in logic.RESUELTAS:
                raise HTTPException(422, f"No se puede quitar {l.nombre}: ya tiene resultado o motivo")
            o.lineas.remove(l)
    for (c, s), g in deseadas.items():
        if (c, s) not in actuales:
            crear_lineas(o, [(c, s, g)], d.glucosa_tipo, d.ayuno)
    for i, l in enumerate(o.lineas):
        l.orden_visual = i
        if l.clave == "glucosa" and d.glucosa_tipo:
            l.glucosa_tipo = d.glucosa_tipo
        if cat.ANALITOS.get(l.clave, {}).get("ayuno") and d.ayuno is not None:
            l.ayuno = d.ayuno
    dias = logic.edad_dias(o.paciente.fecha_nac, o.creado)
    if demo_cambio:  # recálculo de rangos/banderas antes de entregar (§4.5)
        for l in o.lineas:
            if l.estado == "Con resultado" and l.valor_num is not None and not l.calculado:
                logic.aplicar_rango(l, o.paciente.sexo, dias, rangos_db(db, l.clave))
    logic.recalcular_calculadas(o, o.paciente.sexo, dias)
    logic.alertas_ego(o.lineas)
    audit(db, u["sub"], "Orden editada", o.folio, prev,
          {"solicitante": d.solicitante, "prioridad": d.prioridad, "diagnostico": d.diagnostico})
    db.commit(); db.refresh(o)
    return out(o, db)


@app.delete("/api/ordenes/{id}")
def borrar(id: int, db=Depends(get_db), u=Depends(sec.roles("admin"))):
    o = get_o(db, id)
    if o.estado_final == "Entregada":
        raise HTTPException(409, "Una orden entregada no se puede eliminar; su folio queda en el registro")
    o.eliminado = True
    audit(db, u["sub"], "Orden eliminada", o.folio, {"estado": logic.estado_orden(o)}, None)
    db.commit()
    return {"ok": True}


@app.put("/api/ordenes/{id}/resultados")
async def capturar(id: int, d: CapturaIn, db=Depends(get_db), u=Depends(sec.roles("admin", "quimico"))):
    o = get_o(db, id)
    no_bloqueada(o)
    return out(await extras.guardar_lineas(db, o, d.lineas, u["sub"]), db)


@app.post("/api/ordenes/{id}/lineas/{linea_id}/no-realizada")
async def no_realizada(id: int, linea_id: int, d: NoRealizadaIn, db=Depends(get_db),
                       u=Depends(sec.roles("admin", "quimico"))):
    o = get_o(db, id)
    no_bloqueada(o)
    if d.motivo == "Otro" and len(d.motivo_texto.strip()) < 3:
        raise HTTPException(422, "El motivo «Otro» exige un texto que lo explique")
    return out(await extras.marcar_no_realizada(db, o, linea_id, d.motivo, d.motivo_texto, u["sub"]), db)


@app.post("/api/ordenes/{id}/entregar")
async def entregar(id: int, db=Depends(get_db), u=Depends(sec.roles("admin", "quimico"))):
    o = get_o(db, id)
    no_bloqueada(o)
    est = logic.estado_orden(o)
    if est != "Hecha":
        hechas, total = logic.progreso(o)
        raise HTTPException(422, f"Faltan {total - hechas} resultados por resolver para entregar")
    o.estado_final, o.entregada_por, o.entregada_en = "Entregada", u["sub"], m.now()
    ninguna = all(l.estado == "No realizada" for l in o.lineas)
    audit(db, u["sub"], "Orden entregada", o.folio, {"estado": est},
          {"estado": "Entregada", "ningun_analisis_realizado": ninguna})
    db.commit(); db.refresh(o)
    if logic.hay_critico_lineas(o.lineas):
        await hub.alert({"nivel": "critico", "folio": o.folio, "paciente": o.paciente.nombre,
                         "mensaje": f"Resultado crítico entregado: avisar al médico ({o.solicitante or 'sin asignar'})"})
    return out(o, db)


@app.post("/api/ordenes/{id}/cancelar")
def cancelar(id: int, d: CancelarIn, db=Depends(get_db), u=Depends(sec.user)):
    o = get_o(db, id)
    if o.estado_final == "Entregada":
        raise HTTPException(409, "Una orden entregada no se puede cancelar")
    if o.estado_final == "Cancelada":
        raise HTTPException(422, "La orden ya está cancelada")
    est = logic.estado_orden(o)
    if u["rol"] in ("medico", "recepcion") and est != "Pendiente":
        raise HTTPException(403, "Médico y recepción solo cancelan órdenes pendientes; "
                                 "en proceso la cancela el químico o el administrador")
    if u["rol"] not in ("admin", "medico", "quimico", "recepcion"):
        raise HTTPException(403, "Tu rol no tiene permiso para esta acción")
    o.estado_final, o.cancelada_por, o.cancelada_en = "Cancelada", u["sub"], m.now()
    o.motivo_cancelacion = d.motivo
    audit(db, u["sub"], "Orden cancelada", o.folio, {"estado": est},
          {"estado": "Cancelada", "motivo": d.motivo})
    db.commit(); db.refresh(o)
    return out(o, db)


@app.post("/api/ordenes/{id}/correccion", status_code=201)
def correccion(id: int, d: CorreccionIn, db=Depends(get_db), u=Depends(sec.roles("admin", "medico"))):
    original = get_o(db, id)
    if original.estado_final != "Entregada":
        raise HTTPException(422, "Solo se corrige una orden ya entregada")
    items = items_de_payload(d)
    if not items:
        raise HTTPException(422, "Selecciona al menos un análisis a corregir")
    o = m.Orden(paciente_id=original.paciente_id, solicitante=original.solicitante,
                creado_por=u["sub"], sintomas=original.sintomas,
                diagnostico=d.diagnostico or original.diagnostico,
                prioridad_txt=d.prioridad, orden_original_id=original.id,
                motivo_correccion=d.motivo)
    asignar_folio(db, o)
    crear_lineas(o, items)
    db.add(o); db.flush()
    audit(db, u["sub"], "Orden de corrección creada", o.folio, None,
          {"orden_original": original.folio, "motivo": d.motivo,
           "solicitante": original.solicitante, "creado_por": u["sub"]})
    db.commit(); db.refresh(o)
    return out(o, db)


@app.put("/api/ordenes/{id}/solicitante")
def cambiar_solicitante(id: int, d: SolicitanteIn, db=Depends(get_db), u=Depends(sec.roles("admin"))):
    """Excepción §4.8: solo el administrador reasigna el solicitante de una
    corrección (médico original no disponible), con motivo en bitácora."""
    o = get_o(db, id)
    no_bloqueada(o)
    if not o.orden_original_id:
        raise HTTPException(422, "El solicitante solo se reasigna así en órdenes de corrección")
    prev = o.solicitante
    o.solicitante = d.solicitante
    audit(db, u["sub"], "Solicitante reasignado en corrección", o.folio,
          {"solicitante": prev}, {"solicitante": d.solicitante, "motivo": d.motivo})
    db.commit(); db.refresh(o)
    return out(o, db)


@app.post("/api/ordenes/{id}/acuse")
def acusar(id: int, d: AcuseIn, db=Depends(get_db), u=Depends(sec.roles("admin", "medico", "quimico"))):
    o = get_o(db, id)
    if o.estado_final == "Entregada":
        raise HTTPException(422, "La orden ya fue entregada")
    if o.estado_final == "Cancelada":
        raise HTTPException(422, "La orden está cancelada")
    linea = next((l for l in o.lineas if l.nombre == d.parametro or l.clave == d.parametro), None)
    if not linea or linea.flag != "crítico" or linea.estado != "Con resultado":
        raise HTTPException(422, "Ese parámetro no está en valor crítico")
    ya = acuses_de(db, [o]).get(o.id, {}).get(linea.nombre)
    if ya:
        return {"ok": True, "acuse": ya, "repetido": True}
    usr = db.query(m.Usuario).filter_by(username=u["sub"]).first()
    info = {"parametro": linea.nombre, "valor": linea.valor_num, "unidad": linea.unidad,
            "solicitante": o.solicitante, "nombre": usr.nombre if usr else u["sub"]}
    audit(db, u["sub"], "Alerta crítica acusada", o.folio, None, info)
    db.commit()
    return {"ok": True, "acuse": {"por": info["nombre"], "cuando": m.now().isoformat()}}


@app.get("/api/stats")
def stats(db=Depends(get_db), u=Depends(sec.user)):
    ordenes = db.query(m.Orden).filter(m.Orden.eliminado == False).all()
    est = {}
    for o in ordenes:
        est[logic.estado_orden(o)] = est.get(logic.estado_orden(o), 0) + 1
    crit = sum(1 for o in ordenes if not o.estado_final and logic.hay_critico_lineas(o.lineas))
    hoy = sum(1 for o in ordenes if o.folio_fecha == logic.hoy_local())
    return {"estados": est, "criticas": crit, "total": len(ordenes), "hoy": hoy}


@app.get("/api/auditoria")
def auditoria(db=Depends(get_db), u=Depends(sec.roles("admin"))):
    r = db.query(m.Auditoria).order_by(m.Auditoria.id.desc()).limit(200).all()
    return [{"fecha": a.fecha.isoformat(), "usuario": a.usuario, "accion": a.accion, "folio": a.folio}
            for a in r]


# ---------- Migración ligera al arrancar (PostgreSQL en producción, SQLite en local) ----------
LEGACY = {  # tipo_analisis anterior -> claves de elemento
    "Biometría hemática": ["hemoglobina", "leucocitos", "plaquetas"],
    "Química sanguínea": ["glucosa", "creatinina", "urea"],
    "Perfil de lípidos": ["colesterol_total", "trigliceridos", "hdl"],
    "Electrolitos séricos": ["sodio", "potasio", "cloro"],
    "Troponina I": ["troponina_i"],
    "Tiempos de coagulación": ["inr", "tp", "ttpa"],
    "Hemoglobina glucosilada": ["hba1c"],
}
LEGACY_PARAM = {"Hemoglobina": "hemoglobina", "Leucocitos": "leucocitos", "Plaquetas": "plaquetas",
                "Glucosa": "glucosa", "Creatinina": "creatinina", "Urea": "urea",
                "Colesterol total": "colesterol_total", "Triglicéridos": "trigliceridos",
                "HDL": "hdl", "Sodio": "sodio", "Potasio": "potasio", "Cloro": "cloro",
                "Troponina I": "troponina_i", "INR": "inr", "TP": "tp", "TTPa": "ttpa", "HbA1c": "hba1c"}


def _add_col(tabla, col, ddl):
    try:
        with m.engine.begin() as c:
            if m.engine.dialect.name == "postgresql":
                c.exec_driver_sql(f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS {col} {ddl}")
            else:
                cols = [r[1] for r in c.exec_driver_sql(f"PRAGMA table_info({tabla})")]
                if col not in cols:
                    c.exec_driver_sql(f"ALTER TABLE {tabla} ADD COLUMN {col} {ddl}")
    except Exception:
        pass


def migrar():
    m.Base.metadata.create_all(bind=m.engine)
    _add_col("usuarios", "especialidad", "VARCHAR(100) DEFAULT ''")
    _add_col("pacientes", "nss", "VARCHAR(11)")
    for col, ddl in [("folio_anterior", "VARCHAR(20)"), ("folio_fecha", "DATE"),
                     ("folio_num", "INTEGER"), ("creado_por", "VARCHAR(50)"),
                     ("sintomas", "JSON"), ("diagnostico", "TEXT"),
                     ("prioridad_txt", "VARCHAR(10)"), ("estado_final", "VARCHAR(20)"),
                     ("entregada_por", "VARCHAR(50)"), ("entregada_en", "TIMESTAMP"),
                     ("cancelada_por", "VARCHAR(50)"), ("cancelada_en", "TIMESTAMP"),
                     ("motivo_cancelacion", "TEXT"), ("orden_original_id", "INTEGER"),
                     ("motivo_correccion", "TEXT"), ("sugeridos", "JSON")]:
        _add_col("ordenes", col, ddl)
    db = m.SessionLocal()
    try:
        # Prioridades: Crítica/Urgente -> Urgente; Rutina -> Rutina
        # (folio_fecha vacío = orden del modelo anterior aún sin migrar)
        for o in db.query(m.Orden).filter(
                (m.Orden.prioridad_txt.is_(None)) |
                ((m.Orden.folio_fecha.is_(None)) & (m.Orden.tipo_analisis.isnot(None)))).all():
            o.prioridad_txt = "Urgente" if (o.prioridad or 3) <= 2 else "Rutina"
        # Entregadas anteriores quedan bloqueadas como Entregada
        for o in db.query(m.Orden).filter(m.Orden.estado == "Entregado",
                                          m.Orden.estado_final.is_(None)).all():
            o.estado_final, o.entregada_en = "Entregada", o.actualizado or o.creado
            val = (db.query(m.Auditoria).filter_by(folio=o.folio, accion="Estado → Entregado")
                   .first())
            o.entregada_por = val.usuario if val else None
        db.commit()
        # Órdenes del modelo anterior -> líneas
        for o in db.query(m.Orden).filter(m.Orden.tipo_analisis.isnot(None)).all():
            if o.lineas:
                continue
            claves = LEGACY.get(o.tipo_analisis, [])
            valores = {LEGACY_PARAM.get(k, k): v for k, v in (o.resultados or {}).items()}
            dias = logic.edad_dias(o.paciente.fecha_nac, o.creado)
            for i, clave in enumerate(claves):
                a = cat.ANALITOS[clave]
                l = m.Linea(clave=clave, nombre=a["nombre"], grupo=o.tipo_analisis, area=a["area"],
                            tipo_resultado=a["tipo"], unidad=a["unidad"], tipo_muestra=a["muestra"],
                            estado="Sin resultado", orden_visual=i,
                            glucosa_tipo="ayuno" if a["glucosa_tipo"] else None)
                if clave in valores:
                    l.estado, l.valor_num = "Con resultado", valores[clave]
                    l.capturado_en = o.actualizado or o.creado
                    logic.aplicar_rango(l, o.paciente.sexo, dias)
                elif o.estado_final == "Entregada":
                    l.estado = "No realizada"
                    l.motivo_texto = "Sin registro en el sistema anterior"
                o.lineas.append(l)
            if not o.diagnostico:
                o.diagnostico = "Sin diagnóstico registrado (orden anterior a la migración)"
            if o.sintomas is None:
                o.sintomas = []
        db.commit()
        # Folios retroactivos DDMMAAAA-NNNNN por fecha local y orden de creación
        pendientes = (db.query(m.Orden).filter(m.Orden.folio_fecha.is_(None))
                      .order_by(m.Orden.creado, m.Orden.id).all())
        if pendientes:
            maximos = dict(db.query(m.Orden.folio_fecha, func.max(m.Orden.folio_num))
                           .filter(m.Orden.folio_fecha.isnot(None))
                           .group_by(m.Orden.folio_fecha).all())
            for o in pendientes:
                fecha = logic.fecha_local(o.creado)
                num = maximos.get(fecha, 0) + 1
                maximos[fecha] = num
                o.folio_anterior, o.folio_fecha, o.folio_num = o.folio, fecha, num
                o.folio = logic.formato_folio(fecha, num)
            db.commit()
            for fecha, ultimo in maximos.items():
                db.execute(text(
                    "INSERT INTO contador_folio (fecha, ultimo) VALUES (:f, :u) "
                    "ON CONFLICT (fecha) DO UPDATE SET ultimo = GREATEST(contador_folio.ultimo, :u)"
                    if m.engine.dialect.name == "postgresql" else
                    "INSERT INTO contador_folio (fecha, ultimo) VALUES (:f, :u) "
                    "ON CONFLICT (fecha) DO UPDATE SET ultimo = MAX(contador_folio.ultimo, :u)"),
                    {"f": fecha, "u": ultimo})
            db.commit()
        try:
            with m.engine.begin() as c:
                c.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS uq_folio_dia "
                                  "ON ordenes (folio_fecha, folio_num)")
        except Exception:
            pass
        # Rangos versionados: siembra inicial desde el catálogo
        if not db.query(m.Rango).count():
            for clave, a in cat.ANALITOS.items():
                for (sexo, emin, emax, rmin, rmax, cb, ca) in a["rangos"]:
                    db.add(m.Rango(clave=clave, sexo=sexo, edad_min_dias=emin, edad_max_dias=emax,
                                   unidad=a["unidad"], ref_min=rmin, ref_max=rmax,
                                   crit_bajo=cb, crit_alto=ca, version=1))
            db.commit()
    finally:
        db.close()


# ---------- Datos de demostración (solo si la BD está vacía) ----------
def seed():
    db = m.SessionLocal()
    if db.query(m.Usuario).count():
        db.close(); return
    for un, nom, rol, esp in [("admin", "Administrador MonOCAC", "admin", ""),
                              ("dra.lopez", "Dra. Mariana López", "medico", "Medicina interna"),
                              ("qfb.ramirez", "QFB Luis Ramírez", "quimico", ""),
                              ("recepcion", "Ana Torres", "recepcion", "")]:
        db.add(m.Usuario(username=un, nombre=nom, rol=rol, especialidad=esp,
                         hashed_password=sec.hash_pw("Ocac2026!")))
    pac = [("EXP-0001", "Carlos Hernández Ruiz", "M", "1958-03-12", "12345678901"),
           ("EXP-0002", "María Fernanda Soto", "F", "1990-07-25", None),
           ("EXP-0003", "José Luis Morales", "M", "1972-11-02", "10987654321"),
           ("EXP-0004", "Guadalupe Ortega", "F", "1965-01-30", None),
           ("EXP-0005", "Ricardo Flores", "M", "2001-09-14", None),
           ("EXP-0006", "Sofía Cabrera", "F", "1984-05-19", None)]
    ps = []
    for e, n, s, f, nss in pac:
        p = m.Paciente(expediente=e, nombre=n, sexo=s, fecha_nac=f, nss=nss)
        db.add(p); ps.append(p)
    db.flush()
    hoy = logic.hoy_local()

    def orden(pi, analisis, prioridad, solicitante, diagnostico, sintomas, valores=None,
              entregada=False, dias_atras=0, grupo=None):
        creado = m.now() - timedelta(days=dias_atras)
        o = m.Orden(paciente_id=ps[pi].id, solicitante=solicitante, creado_por="recepcion",
                    sintomas=sintomas, diagnostico=diagnostico, prioridad_txt=prioridad,
                    creado=creado, actualizado=creado)
        asignar_folio(db, o, hoy - timedelta(days=dias_atras))
        items = logic.expandir(analisis)
        crear_lineas(o, items, glucosa_tipo="ayuno", ayuno=True)
        if grupo:
            for l in o.lineas:
                l.grupo = grupo
        dias = logic.edad_dias(ps[pi].fecha_nac, creado)
        for l in o.lineas:
            if valores and l.clave in valores and l.estado == "Sin resultado":
                l.estado, l.valor_num = "Con resultado", valores.pop(l.clave)
                l.capturado_por, l.capturado_en = "qfb.ramirez", creado
                logic.aplicar_rango(l, ps[pi].sexo, dias)
        logic.recalcular_calculadas(o, ps[pi].sexo, dias)
        if entregada:
            o.estado_final, o.entregada_por, o.entregada_en = "Entregada", "qfb.ramirez", creado
        db.add(o); db.flush()
        return o

    orden(0, ["troponina_seriada"], "Urgente", "Dra. López · Urgencias",
          "Dolor torácico, sospecha de síndrome coronario agudo", ["Dolor torácico"],
          {"troponina_i": 0.85})
    orden(1, ["hemoglobina", "leucocitos", "plaquetas"], "Rutina", "Dra. López",
          "Chequeo general", [], {"hemoglobina": 13.1, "leucocitos": 6.8, "plaquetas": 260},
          entregada=True, grupo="Biometría hemática")
    orden(2, ["qs3"], "Urgente", "Dr. Vega · Medicina interna", "Control de diabetes", ["Poliuria"],
          {"glucosa": 182, "creatinina": 1.1, "urea": 38})
    orden(3, ["perfil_lipidos"], "Rutina", "Dra. López", "Dislipidemia, riesgo cardiovascular", [],
          {"colesterol_total": 238, "trigliceridos": 190, "hdl": 45}, entregada=True)
    orden(4, ["electrolitos_basicos"], "Urgente", "Dr. Vega", "Vómito y diarrea, deshidratación",
          ["Vómito", "Diarrea"], {"sodio": 131, "potasio": 5.8, "cloro": 99})
    orden(5, ["hba1c"], "Rutina", "Dra. López", "Control de diabetes", [])
    orden(0, ["tiempos_coagulacion"], "Urgente", "Dr. Vega · UCI", "Anticoagulación, control de INR", [])
    orden(2, ["hemoglobina", "leucocitos", "plaquetas"], "Urgente", "Dr. Vega · UCI",
          "Anemia, palidez", ["Palidez", "Fatiga"],
          {"hemoglobina": 6.4, "leucocitos": 12.5, "plaquetas": 90}, grupo="Biometría hemática")
    orden(1, ["perfil_lipidos"], "Rutina", "Dra. López", "Chequeo general", [])
    orden(3, ["qs3"], "Rutina", "Dra. López", "Chequeo general", [],
          {"glucosa": 96, "creatinina": 0.9, "urea": 30})
    for d, hb, gl in [(30, 13.8, 110), (14, 12.1, 135), (7, 10.2, 150)]:  # historial (tendencias)
        orden(2, ["hemoglobina", "leucocitos", "plaquetas"], "Rutina", "Dr. Vega",
              "Anemia en estudio", ["Fatiga"],
              {"hemoglobina": hb, "leucocitos": 7.1, "plaquetas": 230},
              entregada=True, dias_atras=d, grupo="Biometría hemática")
        orden(2, ["qs3"], "Rutina", "Dr. Vega", "Control de diabetes", [],
              {"glucosa": gl, "creatinina": 1.0, "urea": 33}, entregada=True, dias_atras=d)
    db.commit(); db.close()


migrar()
seed()

app.include_router(extras.router)
app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True), name="web")
