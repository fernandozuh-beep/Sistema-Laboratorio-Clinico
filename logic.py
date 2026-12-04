# Lógica clínica de MonOCAC (giro a hospital, Fase 1): rangos por sexo/edad,
# banderas, analitos calculados con cascada «No calculada», estados calculados
# desde las líneas, folio diario y motor de sugerencias por diagnóstico.
import re
import unicodedata
from datetime import datetime, date, timezone
from zoneinfo import ZoneInfo

import catalogo as cat

TZ = ZoneInfo("America/Mexico_City")
ESTADOS = ["Pendiente", "En proceso", "Hecha", "Entregada", "Cancelada"]
PRIORIDADES = ["Urgente", "Rutina"]
MOTIVOS_NO_REALIZADA = ["Muestra insuficiente", "Hemolizada", "Rechazada", "Otro"]
RESUELTAS = ("Con resultado", "No realizada", "No calculada")


def hoy_local():
    return datetime.now(TZ).date()


def fecha_local(dt):
    """Fecha local del hospital de un datetime (UTC o naive=UTC) guardado."""
    if dt is None:
        return hoy_local()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ).date()


def formato_folio(fecha, num):
    return f"{fecha:%d%m%Y}-{num:05d}"


def edad_dias(fecha_nac, referencia):
    """Edad exacta en días a la fecha de la orden; None si falta la fecha."""
    if not fecha_nac:
        return None
    try:
        n = datetime.strptime(str(fecha_nac)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None
    ref = referencia.date() if isinstance(referencia, datetime) else (referencia or hoy_local())
    d = (ref - n).days
    return d if d >= 0 else None


def edad_texto(fecha_nac, referencia=None):
    d = edad_dias(fecha_nac, referencia or hoy_local())
    if d is None:
        return None
    if d < 28:
        return f"{d} días"
    if d < 365:
        m = d // 30
        return f"{m} {'mes' if m == 1 else 'meses'}"
    a = d // 365
    return f"{a} {'año' if a == 1 else 'años'}"


def _ancho(fila):
    return (fila[2] if fila[2] is not None else 10 ** 9) - fila[1]


def rango_para(clave, sexo, dias, rangos_db=None):
    """Fila de rango aplicable: sexo exacto antes que '*', banda de edad más estrecha.
    Devuelve (fila_dict, individualizada). Sin sexo/edad: rango adulto general."""
    filas = rangos_db if rangos_db is not None else [
        {"sexo": s, "edad_min_dias": a, "edad_max_dias": b, "ref_min": rmin, "ref_max": rmax,
         "crit_bajo": cb, "crit_alto": ca, "version": 1, "unidad": cat.ANALITOS[clave]["unidad"]}
        for (s, a, b, rmin, rmax, cb, ca) in cat.ANALITOS.get(clave, {}).get("rangos", [])]
    if not filas:
        return None, True
    individualizada = bool(sexo) and dias is not None
    if not individualizada:
        # Rango adulto general: banda que incluye la adultez, preferir '*'.
        cands = [f for f in filas if f["edad_min_dias"] <= 6574
                 and (f["edad_max_dias"] is None or f["edad_max_dias"] >= 6574)]
        cands.sort(key=lambda f: (f["sexo"] != "*", _ancho((0, f["edad_min_dias"], f["edad_max_dias"]))))
        return (cands[0] if cands else filas[0]), False
    cands = [f for f in filas if f["sexo"] in (sexo, "*")
             and f["edad_min_dias"] <= dias
             and (f["edad_max_dias"] is None or dias <= f["edad_max_dias"])]
    if not cands:  # fuera de toda banda: la banda adulta del sexo o general
        cands = [f for f in filas if f["sexo"] in (sexo, "*")]
        cands.sort(key=lambda f: (f["sexo"] != sexo, -f["edad_min_dias"]))
        return cands[0], True
    cands.sort(key=lambda f: (f["sexo"] != sexo,
                              _ancho((0, f["edad_min_dias"], f["edad_max_dias"]))))
    return cands[0], True


def bandera(clave, valor, fila, glucosa_tipo=None):
    """crítico > fuera de rango > normal. Glucosa: corte según tipo de muestra."""
    if valor is None or fila is None:
        return None
    if clave == "glucosa" and glucosa_tipo in ("casual", "postprandial"):
        corte = 200 if glucosa_tipo == "casual" else 140
        if fila["crit_bajo"] is not None and valor < fila["crit_bajo"]:
            return "crítico"
        if fila["crit_alto"] is not None and valor > fila["crit_alto"]:
            return "crítico"
        return "alto" if valor >= corte else "normal"
    if fila["crit_bajo"] is not None and valor < fila["crit_bajo"]:
        return "crítico"
    if fila["crit_alto"] is not None and valor > fila["crit_alto"]:
        return "crítico"
    if fila["ref_min"] is not None and valor < fila["ref_min"]:
        return "bajo"
    if fila["ref_max"] is not None and valor > fila["ref_max"]:
        return "alto"
    return "normal"


def bandera_cualitativa(clave, valor_txt):
    a = cat.ANALITOS.get(clave, {})
    if valor_txt is None or a.get("tipo") == "descriptivo":
        return None
    normales = a.get("normales")
    if normales is None:
        return None
    return "normal" if valor_txt in normales else "anormal"


def tfge(creatinina, sexo, dias):
    """CKD-EPI 2021 (sin factor racial). None en pediatría (otra fórmula, Fase 2)."""
    if not creatinina or dias is None or dias < 6574:
        return None
    edad = dias / 365.25
    k, alfa = (0.7, -0.241) if sexo == "F" else (0.9, -0.302)
    r = creatinina / k
    v = 142 * (min(r, 1) ** alfa) * (max(r, 1) ** -1.200) * (0.9938 ** edad)
    if sexo == "F":
        v *= 1.012
    return round(v, 1)


def expandir(claves):
    """Claves de paquete/analito/predefinido → [(clave, serie, grupo)] sin duplicados
    (las tomas seriadas se conservan porque llevan serie distinta)."""
    out, vistos = [], set()

    def agregar(clave, serie, grupo):
        if clave in cat.PREDEFINIDOS:
            for c in cat.PREDEFINIDOS[clave][1]:
                agregar(c, serie, grupo or cat.PREDEFINIDOS[clave][0])
        elif clave in cat.PAQUETES:
            for el in cat.PAQUETES[clave]["elementos"]:
                c, s = el if isinstance(el, tuple) else (el, None)
                agregar(c, s, grupo or cat.PAQUETES[clave]["nombre"])
        elif clave in cat.ANALITOS:
            k = (clave, serie)
            if k not in vistos:
                vistos.add(k)
                out.append((clave, serie, grupo))

    for c in claves or []:
        if isinstance(c, dict):
            agregar(c.get("clave"), c.get("serie"), c.get("grupo"))
        else:
            agregar(c, None, None)
    return out


def estado_orden(orden):
    if orden.estado_final:
        return orden.estado_final
    lineas = orden.lineas or []
    if not lineas:
        return "Pendiente"
    resueltas = sum(1 for l in lineas if l.estado in RESUELTAS)
    if resueltas == 0:
        return "Pendiente"
    if resueltas < len(lineas):
        return "En proceso"
    return "Hecha"


def progreso(orden):
    lineas = orden.lineas or []
    return sum(1 for l in lineas if l.estado in RESUELTAS), len(lineas)


def hay_critico_lineas(lineas):
    return any(l.flag == "crítico" and l.estado == "Con resultado" for l in lineas or [])


def aplicar_rango(linea, sexo, dias, rangos_db=None):
    """Fija la instantánea de rango y la bandera de una línea con valor numérico."""
    fila, indiv = rango_para(linea.clave, sexo, dias, rangos_db)
    if fila:
        linea.ref_min, linea.ref_max = fila["ref_min"], fila["ref_max"]
        linea.crit_bajo, linea.crit_alto = fila["crit_bajo"], fila["crit_alto"]
        linea.rango_version = fila.get("version", 1)
        linea.unidad = fila.get("unidad") or linea.unidad
    linea.ref_individualizada = indiv
    linea.flag = bandera(linea.clave, linea.valor_num, fila, linea.glucosa_tipo)


def recalcular_calculadas(orden, sexo, dias, rangos_db=None):
    """Cascada de analitos calculados (§4.5/4.7): con deps resueltas calcula;
    si un base es No realizada/No calculada o la fórmula no aplica → No calculada."""
    valores = {}
    for l in orden.lineas:
        if l.estado == "Con resultado" and l.valor_num is not None and not l.calculado:
            valores.setdefault(l.clave, l.valor_num)
    for _ in range(3):  # osmolaridad depende de bun (calculado): iterar hasta estabilizar
        cambio = False
        for l in orden.lineas:
            a = cat.ANALITOS.get(l.clave, {})
            if not a.get("calculado") or not a.get("deps"):
                continue
            deps = [x for x in orden.lineas if x.clave in a["deps"]]
            # LDL capturado directo (TG > 400): no sobrescribir un valor manual.
            if l.clave == "ldl" and l.estado == "Con resultado" and l.capturado_por not in (None, "sistema"):
                continue
            faltan = [d for d in a["deps"] if d not in valores]
            no_real = [x for x in deps if x.estado in ("No realizada", "No calculada")]
            if no_real:
                nuevo = ("No calculada", None, f"Depende de {no_real[0].nombre.lower()}, no realizado")
            elif faltan:
                nuevo = ("Sin resultado", None, None)
            else:
                if l.clave == "tfge":
                    v = tfge(valores.get("creatinina"), sexo, dias)
                    if v is None:
                        nuevo = ("No calculada", None, "TFGe pediátrica: otra fórmula (verificar)")
                    else:
                        nuevo = ("Con resultado", v, None)
                else:
                    v = cat.FORMULAS[l.clave](valores)
                    if v is None:
                        nuevo = ("No calculada", None,
                                 "TG > 400 mg/dL: requiere LDL directo" if l.clave == "ldl"
                                 else "La fórmula no aplica con estos valores")
                    else:
                        nuevo = ("Con resultado", round(v, 2), None)
            if (l.estado, l.valor_num) != (nuevo[0], nuevo[1]):
                cambio = True
            l.estado, l.valor_num = nuevo[0], nuevo[1]
            l.motivo = nuevo[2] if nuevo[0] == "No calculada" else None
            if nuevo[0] == "Con resultado":
                l.capturado_por = "sistema"
                aplicar_rango(l, sexo, dias, rangos_db)
                valores[l.clave] = nuevo[1]
            else:
                l.flag = None
                valores.pop(l.clave, None)
        if not cambio:
            break


def alertas_ego(lineas):
    """Hallazgos EGO de alto riesgo (§2.3): suben a bandera crítica."""
    por_clave = {l.clave: l for l in lineas or []}
    cet, glu = por_clave.get("ego_cetonas"), por_clave.get("ego_glucosa")
    if cet and glu and cet.valor_txt == "+++" and glu.valor_txt == "+++":
        cet.flag = glu.flag = "crítico"
    cil = por_clave.get("ego_cilindros")
    if cil and cil.valor_txt and re.search(r"hem[áa]tic|leucocitari", cil.valor_txt, re.I):
        cil.flag = "crítico"
    tub = por_clave.get("ego_cel_tubulares")
    if tub and tub.valor_txt == "Abundantes":
        tub.flag = "crítico"


def normalizar(texto):
    t = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def sugerencias(diagnostico, sintomas, sexo, dias):
    """Motor de sugerencias (§3): fusiona reglas sin duplicar; β-hCG solo
    mujeres 10–55 años. Devuelve claves de paquete/analito y prioridad sugerida."""
    texto = normalizar(diagnostico) + " " + normalizar(" ".join(sintomas or []))
    nucleo, adicionales, prioridad = [], [], "Rutina"
    for regla in cat.REGLAS:
        if any(kw in texto for kw in regla["kw"]):
            for c in regla["nucleo"]:
                if c not in nucleo:
                    nucleo.append(c)
            for c in regla["adicionales"]:
                if c not in adicionales and c not in nucleo:
                    adicionales.append(c)
            if regla["prioridad"] == "Urgente":
                prioridad = "Urgente"
    adicionales = [c for c in adicionales if c not in nucleo]
    edad = (dias or 0) / 365.25
    if not (sexo == "F" and 10 <= edad <= 55):
        nucleo = [c for c in nucleo if c != "beta_hcg"]
        adicionales = [c for c in adicionales if c != "beta_hcg"]
    return {"nucleo": nucleo, "adicionales": adicionales, "prioridad": prioridad}


def plausibilidad(clave, valor):
    """None si es plausible; mensaje si requiere confirmación (§4.7)."""
    a = cat.ANALITOS.get(clave, {})
    if valor is None:
        return None
    if valor < 0 and not a.get("negativo_ok"):
        return "valor_negativo"
    plaus = a.get("plaus")
    if plaus and not (plaus[0] <= valor <= plaus[1]):
        return "implausible"
    return None
