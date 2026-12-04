# Registro de órdenes y bitácora organizada por periodo (día/semana/mes/año).
# Registro: todos los roles que ven órdenes consultan lista y resumen;
# gráficas (stats) y exportar son solo del administrador, igual que la bitácora.
import csv
import io
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import joinedload, selectinload

import logic
import models as m
import security as sec
from models import get_db

router = APIRouter()

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun",
                "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
TURNOS = [(0, "Madrugada", "00:00–05:59"), (6, "Mañana", "06:00–11:59"),
          (12, "Tarde", "12:00–17:59"), (18, "Noche", "18:00–23:59")]
TOTAL_FILAS_MAX = 500   # si el periodo filtrado supera esto, las filas van por grupo bajo demanda
FILAS_GRUPO_MAX = 300


# ---------- Periodos y grupos ----------
def _fecha(s):
    if not s:
        return logic.hoy_local()
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise HTTPException(422, "Fecha no válida; usa AAAA-MM-DD")


def _lunes(f):
    return f - timedelta(days=f.weekday())


def _fin_mes(f):
    return date(f.year + (f.month == 12), f.month % 12 + 1, 1) - timedelta(days=1)


def rango_periodo(periodo, fecha):
    """(desde, hasta, etiqueta) del periodo que contiene a `fecha` (fechas locales)."""
    if periodo == "dia":
        return fecha, fecha, f"{DIAS[fecha.weekday()].capitalize()} {fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"
    if periodo == "semana":
        desde, hasta = _lunes(fecha), _lunes(fecha) + timedelta(days=6)
        if desde.month == hasta.month:
            etiqueta = f"Semana del {desde.day} al {hasta.day} de {MESES[hasta.month - 1]} de {hasta.year}"
        elif desde.year == hasta.year:
            etiqueta = (f"Semana del {desde.day} de {MESES[desde.month - 1]} "
                        f"al {hasta.day} de {MESES[hasta.month - 1]} de {hasta.year}")
        else:
            etiqueta = (f"Semana del {desde.day} de {MESES[desde.month - 1]} de {desde.year} "
                        f"al {hasta.day} de {MESES[hasta.month - 1]} de {hasta.year}")
        return desde, hasta, etiqueta
    if periodo == "mes":
        return fecha.replace(day=1), _fin_mes(fecha), f"{MESES[fecha.month - 1].capitalize()} de {fecha.year}"
    return date(fecha.year, 1, 1), date(fecha.year, 12, 31), str(fecha.year)


def _turno(hora):
    return max(t for t in TURNOS if hora >= t[0])


def clave_grupo(periodo, fecha_local, hora_local=0):
    if periodo == "dia":
        return f"{fecha_local.isoformat()}T{_turno(hora_local)[0]:02d}"
    if periodo == "semana":
        return fecha_local.isoformat()
    if periodo == "mes":
        return _lunes(fecha_local).isoformat()
    return f"{fecha_local.year}-{fecha_local.month:02d}"


def etiqueta_grupo(periodo, clave, desde, hasta):
    if periodo == "dia":
        h = int(clave[-2:])
        nombre, rango = next((n, r) for ini, n, r in TURNOS if ini == h)
        return f"{nombre} · {rango}"
    if periodo == "semana":
        f = date.fromisoformat(clave)
        return f"{DIAS[f.weekday()].capitalize()} {f.day} de {MESES[f.month - 1]}"
    if periodo == "mes":
        lunes = date.fromisoformat(clave)
        ini, fin = max(lunes, desde), min(lunes + timedelta(days=6), hasta)
        if ini.month == fin.month:
            return f"Semana del {ini.day} al {fin.day} de {MESES[fin.month - 1]}"
        return f"Semana del {ini.day} de {MESES[ini.month - 1]} al {fin.day} de {MESES[fin.month - 1]}"
    anio, mes = clave.split("-")
    return f"{MESES[int(mes) - 1].capitalize()} de {anio}"


def grupo_actual(periodo, desde, hasta):
    """Clave del grupo que contiene hoy (el que se abre por defecto), o None."""
    hoy = logic.hoy_local()
    if not (desde <= hoy <= hasta):
        return None
    hora = datetime.now(logic.TZ).hour
    return clave_grupo(periodo, hoy, hora)


def _local(dt):
    if dt is None:
        return datetime.now(logic.TZ)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(logic.TZ)


# ---------- Órdenes del periodo ----------
def medico_servicio(solicitante):
    """«Dra. López · Urgencias» -> (Dra. López, Urgencias)."""
    partes = [p.strip() for p in (solicitante or "").split("·", 1)]
    return partes[0], (partes[1] if len(partes) > 1 else "")


def estudios_de(o):
    """Estudios solicitados: un paquete cuenta 1 (BHC = 1, no sus 20 elementos).
    Devuelve [(nombre, área)] en orden de captura, sin repetir."""
    vistos, estudios = set(), []
    for l in o.lineas:
        nombre = l.grupo or l.nombre
        if nombre not in vistos:
            vistos.add(nombre)
            estudios.append((nombre, l.area or "Sin área"))
    return estudios


def _texto_busqueda(o):
    partes = [o.folio, o.folio_anterior or "", o.paciente.nombre, o.paciente.expediente,
              o.paciente.nss or "", o.solicitante or ""]
    partes += [l.nombre for l in o.lineas] + [l.grupo or "" for l in o.lineas]
    return logic.normalizar(" ".join(partes))


def ordenes_periodo(db, desde, hasta, estado="", prioridad="", area="", medico="", q=""):
    todas = (db.query(m.Orden).join(m.Paciente)
             .options(joinedload(m.Orden.paciente), selectinload(m.Orden.lineas))
             .filter(m.Orden.eliminado == False,
                     m.Orden.folio_fecha >= desde, m.Orden.folio_fecha <= hasta)
             .order_by(m.Orden.creado.desc(), m.Orden.id.desc()).all())
    res = []
    for o in todas:
        if estado and logic.estado_orden(o) != estado:
            continue
        if prioridad and (o.prioridad_txt or "Rutina") != prioridad:
            continue
        if area and area not in {l.area for l in o.lineas}:
            continue
        if medico and medico_servicio(o.solicitante)[0] != medico:
            continue
        if q and logic.normalizar(q) not in _texto_busqueda(o):
            continue
        res.append(o)
    return res, todas


def fila_registro(o):
    loc = _local(o.creado)
    medico, servicio = medico_servicio(o.solicitante)
    estudios = estudios_de(o)
    hechas, total = logic.progreso(o)
    dias = logic.edad_dias(o.paciente.fecha_nac, o.creado)
    edad = f"{dias // 365} años" if dias is not None and dias >= 365 else (
        f"{dias // 30} meses" if dias is not None else "")
    return {"id": o.id, "folio": o.folio, "hora": loc.strftime("%H:%M"),
            "creado": o.creado.isoformat() if o.creado else None,
            "paciente": o.paciente.nombre, "expediente": o.paciente.expediente,
            "nss": o.paciente.nss, "sexo": o.paciente.sexo, "edad": edad,
            "analisis": [n for n, _ in estudios],
            "areas": sorted({a for _, a in estudios}),
            "solicitante": o.solicitante or "", "medico": medico, "servicio": servicio,
            "prioridad": o.prioridad_txt or "Rutina", "estado": logic.estado_orden(o),
            "progreso": [hechas, total], "critico": logic.hay_critico_lineas(o.lineas),
            "entregada_en": o.entregada_en.isoformat() if o.entregada_en else None,
            "entregada_hora": _local(o.entregada_en).strftime("%H:%M") if o.entregada_en else None}


def resumen_registro(ordenes, desde, hasta):
    total = len(ordenes)
    entregadas = sum(1 for o in ordenes if o.estado_final == "Entregada")
    canceladas = sum(1 for o in ordenes if o.estado_final == "Cancelada")
    hechas = sum(1 for o in ordenes if logic.estado_orden(o) == "Hecha")
    urgentes = sum(1 for o in ordenes if (o.prioridad_txt or "Rutina") == "Urgente")
    estudios = sum(len(estudios_de(o)) for o in ordenes)
    dias = max(1, (min(hasta, logic.hoy_local()) - desde).days + 1)
    pct = lambda n: round(100 * n / total) if total else 0
    return {"ordenes": total, "entregadas": entregadas, "pct_entregadas": pct(entregadas),
            "por_entregar": total - entregadas - canceladas, "hechas": hechas,
            "canceladas": canceladas, "urgentes": urgentes, "pct_urgentes": pct(urgentes),
            "estudios": estudios, "promedio_dia": round(total / dias, 1),
            "estudios_por_orden": round(estudios / total, 1) if total else 0}


def _grupos_con_filas(items, periodo, desde, hasta, grupo_pedido, subtotales):
    """Agrupa items (ya ordenados del más reciente al más antiguo) y decide qué
    grupos llevan filas: todos si el total es manejable; si no, solo el grupo
    abierto por defecto o el pedido (el resto se pide al expandir)."""
    por_clave = {}
    for it in items:
        por_clave.setdefault(it["_clave"], []).append(it)
    abierto = grupo_actual(periodo, desde, hasta)
    if abierto not in por_clave:
        abierto = next(iter(por_clave), None)
    incluir_todas = len(items) <= TOTAL_FILAS_MAX
    grupos = []
    for clave in sorted(por_clave, reverse=True):
        filas = por_clave[clave]
        incluir = incluir_todas or clave == (grupo_pedido or abierto)
        g = {"clave": clave, "etiqueta": etiqueta_grupo(periodo, clave, desde, hasta),
             "es_actual": clave == grupo_actual(periodo, desde, hasta),
             **subtotales(filas),
             "filas": [f["fila"] for f in filas[:FILAS_GRUPO_MAX]] if incluir else None,
             "total_filas": len(filas), "truncado": incluir and len(filas) > FILAS_GRUPO_MAX}
        grupos.append(g)
    return grupos, abierto


@router.get("/api/registro")
def registro(periodo: str = Query("semana", pattern="^(dia|semana|mes|ano)$"),
             fecha: str = "", estado: str = "", prioridad: str = "", area: str = "",
             medico: str = "", q: str = "", grupo: str = "",
             db=Depends(get_db), u=Depends(sec.user)):
    desde, hasta, etiqueta = rango_periodo(periodo, _fecha(fecha))
    ordenes, del_periodo = ordenes_periodo(db, desde, hasta, estado, prioridad, area, medico, q)
    items = []
    for o in ordenes:
        loc = _local(o.creado)
        items.append({"_clave": clave_grupo(periodo, o.folio_fecha or loc.date(), loc.hour),
                      "fila": fila_registro(o), "orden": o})

    def subtotales(filas):
        os_ = [f["orden"] for f in filas]
        ent = sum(1 for o in os_ if o.estado_final == "Entregada")
        return {"ordenes": len(os_), "entregadas": ent,
                "urgentes": sum(1 for o in os_ if (o.prioridad_txt or "Rutina") == "Urgente"),
                "estudios": sum(len(estudios_de(o)) for o in os_),
                "pct_entregadas": round(100 * ent / len(os_)) if os_ else 0}

    grupos, abierto = _grupos_con_filas(items, periodo, desde, hasta, grupo or None, subtotales)
    return {"periodo": periodo, "desde": desde.isoformat(), "hasta": hasta.isoformat(),
            "etiqueta": etiqueta, "grupo_abierto": abierto,
            "resumen": resumen_registro(ordenes, desde, hasta), "grupos": grupos,
            "filtros": {"medicos": sorted({medico_servicio(o.solicitante)[0]
                                            for o in del_periodo if o.solicitante}),
                        "areas": sorted({l.area for o in del_periodo for l in o.lineas if l.area})}}


# ---------- Gráficas y exportar (solo administrador) ----------
def _slots_barras(periodo, desde, hasta):
    """[(clave, etiqueta, sub, es_actual, futuro)] del eje de la gráfica."""
    hoy = logic.hoy_local()
    if periodo == "dia":
        hora = datetime.now(logic.TZ).hour
        return [(f"{h:02d}", f"{h:02d}", "", desde == hoy and h == hora, False) for h in range(24)]
    if periodo == "semana":
        return [((desde + timedelta(days=i)).isoformat(), DIAS_CORTOS[i],
                 str((desde + timedelta(days=i)).day), desde + timedelta(days=i) == hoy,
                 desde + timedelta(days=i) > hoy) for i in range(7)]
    if periodo == "mes":
        slots, lunes = [], _lunes(desde)
        while lunes <= hasta:
            ini, fin = max(lunes, desde), min(lunes + timedelta(days=6), hasta)
            slots.append((lunes.isoformat(), f"{ini.day}–{fin.day}", MESES_CORTOS[fin.month - 1],
                          ini <= hoy <= fin, ini > hoy))
            lunes += timedelta(days=7)
        return slots
    return [(f"{desde.year}-{mes:02d}", MESES_CORTOS[mes - 1].capitalize(), "",
             desde.year == hoy.year and mes == hoy.month,
             date(desde.year, mes, 1) > hoy) for mes in range(1, 13)]


@router.get("/api/registro/stats")
def registro_stats(periodo: str = Query("semana", pattern="^(dia|semana|mes|ano)$"),
                   fecha: str = "", estado: str = "", prioridad: str = "", area: str = "",
                   medico: str = "", q: str = "",
                   db=Depends(get_db), u=Depends(sec.roles("admin"))):
    desde, hasta, _ = rango_periodo(periodo, _fecha(fecha))
    ordenes, _ = ordenes_periodo(db, desde, hasta, estado, prioridad, area, medico, q)
    conteo = {}
    for o in ordenes:
        loc = _local(o.creado)
        if periodo == "dia":
            clave = f"{loc.hour:02d}"
        else:
            clave = clave_grupo(periodo, o.folio_fecha or loc.date(), loc.hour)
        c = conteo.setdefault(clave, {"entregadas": 0, "por_entregar": 0, "canceladas": 0})
        if o.estado_final == "Entregada":
            c["entregadas"] += 1
        elif o.estado_final == "Cancelada":
            c["canceladas"] += 1
        else:
            c["por_entregar"] += 1
    barras = []
    for clave, etiqueta, sub, actual, futuro in _slots_barras(periodo, desde, hasta):
        c = conteo.get(clave, {"entregadas": 0, "por_entregar": 0, "canceladas": 0})
        barras.append({"etiqueta": etiqueta, "sub": sub, "es_actual": actual, "futuro": futuro,
                       **c, "total": sum(c.values())})
    estudios = [e for o in ordenes for e in estudios_de(o)]
    total_est = len(estudios) or 1
    top = Counter(n for n, _ in estudios).most_common(5)
    por_area = Counter(a for _, a in estudios).most_common()
    por_estado = Counter(logic.estado_orden(o) for o in ordenes)
    servicios = Counter(medico_servicio(o.solicitante)[1] or "Sin servicio" for o in ordenes)
    top_serv = servicios.most_common(6)
    resto = sum(n for _, n in servicios.most_common()[6:])
    if resto:
        top_serv.append(("Otros", resto))
    total = len(ordenes) or 1
    titulos = {"dia": "Órdenes por hora", "semana": "Órdenes por día",
               "mes": "Órdenes por semana", "ano": "Órdenes por mes"}
    return {"barras_titulo": titulos[periodo], "barras": barras,
            "top_analisis": [{"nombre": n, "estudios": c, "pct": round(100 * c / total_est)}
                             for n, c in top],
            "por_area": [{"area": a, "estudios": c, "pct": round(100 * c / total_est)}
                         for a, c in por_area],
            "por_estado": [{"estado": e, "ordenes": por_estado[e],
                            "pct": round(100 * por_estado[e] / total)}
                           for e in logic.ESTADOS if por_estado.get(e)],
            "por_servicio": [{"servicio": s, "ordenes": c, "pct": round(100 * c / total)}
                             for s, c in top_serv]}


@router.get("/api/registro/exportar")
def registro_exportar(periodo: str = Query("semana", pattern="^(dia|semana|mes|ano)$"),
                      fecha: str = "", estado: str = "", prioridad: str = "", area: str = "",
                      medico: str = "", q: str = "",
                      db=Depends(get_db), u=Depends(sec.roles("admin"))):
    desde, hasta, _ = rango_periodo(periodo, _fecha(fecha))
    ordenes, _ = ordenes_periodo(db, desde, hasta, estado, prioridad, area, medico, q)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Folio", "Fecha", "Hora", "Paciente", "Expediente", "NSS", "Sexo", "Edad",
                "Médico solicitante", "Servicio", "Prioridad", "Estado", "Estudios", "Áreas",
                "Diagnóstico presuntivo", "Entregada el", "Entregada por"])
    for o in reversed(ordenes):  # del más antiguo al más reciente
        f = fila_registro(o)
        loc = _local(o.creado)
        w.writerow([o.folio, loc.strftime("%d/%m/%Y"), f["hora"], o.paciente.nombre,
                    o.paciente.expediente, o.paciente.nss or "", o.paciente.sexo or "",
                    f["edad"], f["medico"], f["servicio"], f["prioridad"], f["estado"],
                    "; ".join(f["analisis"]), "; ".join(f["areas"]), o.diagnostico or "",
                    _local(o.entregada_en).strftime("%d/%m/%Y %H:%M") if o.entregada_en else "",
                    o.entregada_por or ""])
    nombre = f"registro-{periodo}-{desde.isoformat()}_{hasta.isoformat()}.csv"
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


# ---------- Bitácora (solo administrador, conservación indefinida) ----------
def detalle_evento(a):
    """Detalle/motivo visible del evento, desde lo guardado en la auditoría.
    Cierra el pendiente #10 del diseño: los motivos ya no quedan ocultos."""
    n, p, acc = a.datos_nuevos or {}, a.datos_previos or {}, a.accion
    if acc == "Orden cancelada":
        return f"Motivo: {n['motivo']}" if n.get("motivo") else ""
    if acc == "Orden de corrección creada":
        base = f"Corrige a {n.get('orden_original', '')}"
        return f"{base}: {n['motivo']}" if n.get("motivo") else base
    if acc == "Solicitante reasignado en corrección":
        base = f"{p.get('solicitante', '')} → {n.get('solicitante', '')}"
        return f"{base}: {n['motivo']}" if n.get("motivo") else base
    if acc == "Alerta crítica acusada":
        return (f"{n.get('parametro', '')} {n.get('valor', '')} {n.get('unidad', '')}"
                f" · acusó {n.get('nombre', a.usuario)}").strip()
    if acc == "Análisis no realizado":
        base = f"{n.get('analisis', '')} — {n.get('motivo', '')}"
        return f"{base}: {n['motivo_texto']}" if n.get("motivo_texto") else base
    if acc == "Resultado capturado":
        return "; ".join(f"{k} = {v}" + (f" (antes {p[k]})" if p.get(k) is not None else "")
                         for k, v in n.items())
    if acc == "Orden creada":
        partes = [x for x in [n.get("solicitante"), n.get("prioridad"), n.get("diagnostico")] if x]
        return " · ".join(str(x) for x in partes)
    if acc == "Orden editada":
        cambios = [f"{k}: {p.get(k, '')} → {n[k]}" for k in ("solicitante", "prioridad", "diagnostico")
                   if n.get(k) and n.get(k) != p.get(k)]
        return "; ".join(cambios)
    if acc == "Orden entregada":
        return "Ningún análisis de la orden se realizó" if n.get("ningun_analisis_realizado") else ""
    if acc == "Orden eliminada":
        return f"Estado al eliminar: {p['estado']}" if p.get("estado") else ""
    if acc == "Resultados HL7 recibidos":
        params = n.get("parametros") or []
        return ", ".join(params)
    if acc in ("Usuario creado", "Usuario editado", "Usuario activado", "Usuario desactivado"):
        return " · ".join(str(x) for x in [n.get("username"), n.get("rol")] if x)
    if acc in ("Login", "Login fallido"):
        return ""
    return "; ".join(f"{k}: {v}" for k, v in n.items()
                     if isinstance(v, (str, int, float)) and v != "")


@router.get("/api/auditoria")
def auditoria(periodo: str = Query("semana", pattern="^(dia|semana|mes|ano)$"),
              fecha: str = "", usuario: str = "", accion: str = "", q: str = "",
              grupo: str = "", db=Depends(get_db), u=Depends(sec.roles("admin"))):
    desde, hasta, etiqueta = rango_periodo(periodo, _fecha(fecha))
    ini = datetime.combine(desde, time.min, logic.TZ).astimezone(timezone.utc)
    fin = datetime.combine(hasta + timedelta(days=1), time.min, logic.TZ).astimezone(timezone.utc)
    eventos = (db.query(m.Auditoria)
               .filter(m.Auditoria.fecha >= ini, m.Auditoria.fecha < fin)
               .order_by(m.Auditoria.fecha.desc(), m.Auditoria.id.desc()).all())
    filtrados = []
    for a in eventos:
        if usuario and a.usuario != usuario:
            continue
        if accion and a.accion != accion:
            continue
        detalle = detalle_evento(a)
        if q and logic.normalizar(q) not in logic.normalizar(
                " ".join([a.folio or "", a.usuario, a.accion, detalle])):
            continue
        loc = _local(a.fecha)
        filtrados.append({"_clave": clave_grupo(periodo, loc.date(), loc.hour),
                          "fila": {"id": a.id, "hora": loc.strftime("%H:%M"),
                                   "fecha": a.fecha.isoformat() if a.fecha else None,
                                   "usuario": a.usuario, "accion": a.accion,
                                   "folio": a.folio, "detalle": detalle},
                          "accion": a.accion})
    por_accion = Counter(f["accion"] for f in filtrados)
    resumen = {"eventos": len(filtrados),
               "creadas": por_accion.get("Orden creada", 0),
               "capturas": por_accion.get("Resultado capturado", 0)
                           + por_accion.get("Análisis no realizado", 0),
               "entregas": por_accion.get("Orden entregada", 0),
               "cancelaciones": por_accion.get("Orden cancelada", 0),
               "correcciones": por_accion.get("Orden de corrección creada", 0),
               "acuses": por_accion.get("Alerta crítica acusada", 0)}
    grupos, abierto = _grupos_con_filas(
        filtrados, periodo, desde, hasta, grupo or None,
        lambda filas: {"eventos": len(filas)})
    return {"periodo": periodo, "desde": desde.isoformat(), "hasta": hasta.isoformat(),
            "etiqueta": etiqueta, "grupo_abierto": abierto, "resumen": resumen,
            "grupos": grupos,
            "filtros": {"usuarios": sorted({a.usuario for a in eventos}),
                        "acciones": [{"accion": acc, "eventos": n} for acc, n in
                                     Counter(a.accion for a in eventos).most_common()]}}
