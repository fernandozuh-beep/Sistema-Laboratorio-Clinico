import io, os, re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
import models as m, security as sec, logic, catalogo as cat
from models import get_db

router = APIRouter()

# Delta-check: cambio % relevante vs resultado anterior del mismo paciente
DELTA = {"glucosa": 50, "creatinina": 50, "urea": 50, "sodio": 5, "potasio": 20,
         "cloro": 10, "hemoglobina": 20, "leucocitos": 50, "plaquetas": 50,
         "colesterol_total": 30, "trigliceridos": 50, "hdl": 30, "ldl": 30,
         "troponina_i": 100, "inr": 30, "tp": 20, "ttpa": 30, "hba1c": 15,
         "calcio": 10, "magnesio": 30, "fosforo": 30, "bilirrubina_total": 50,
         "ast": 100, "alt": 100, "albumina": 20, "proteinas_totales": 20,
         "pcr": 100, "lactato": 50, "hematocrito": 20, "eritrocitos": 20}
LOINC = {"hemoglobina": "718-7", "leucocitos": "6690-2", "plaquetas": "777-5",
         "glucosa": "2345-7", "creatinina": "14682-9", "urea": "3094-0",
         "colesterol_total": "2093-3", "trigliceridos": "2571-8", "hdl": "2085-9",
         "ldl": "13457-7", "sodio": "2951-2", "potasio": "6298-4", "cloro": "2075-0",
         "troponina_i": "10839-9", "inr": "34714-6", "tp": "5902-2", "ttpa": "3173-2",
         "hba1c": "4548-4", "hematocrito": "4544-3", "eritrocitos": "789-8",
         "calcio": "17861-6", "magnesio": "2601-3", "fosforo": "2777-1",
         "bilirrubina_total": "1975-2", "ast": "1920-8", "alt": "1742-6",
         "albumina": "1751-7", "proteinas_totales": "2885-2", "pcr": "1988-5",
         "lactato": "2524-7", "bnp": "30934-4", "nt_probnp": "33762-6",
         "ck": "2157-6", "ck_mb": "13969-1", "ldh": "2532-0", "tsh": "3016-3",
         "t4_libre": "3024-7", "beta_hcg": "2118-8", "dimero_d": "48065-7",
         "fibrinogeno": "3255-7", "procalcitonina": "75241-0", "vsg": "30341-2"}


def previos(db, orden, clave):
    """Resultados anteriores del paciente para un analito (más reciente primero)."""
    q = (db.query(m.Linea).join(m.Orden)
         .filter(m.Orden.paciente_id == orden.paciente_id, m.Orden.id != orden.id,
                 m.Orden.eliminado == False, m.Linea.clave == clave,
                 m.Linea.estado == "Con resultado", m.Linea.valor_num.isnot(None))
         .order_by(m.Orden.creado.desc(), m.Linea.id.desc()).all())
    return [(l.orden.creado, l.valor_num, l.flag) for l in q]


async def _alertas(db, orden, nuevas):
    """Alertas de crítico/delta por líneas recién capturadas."""
    import main
    for l in nuevas:
        if l.flag == "crítico":
            await main.hub.alert({"nivel": "critico", "folio": orden.folio,
                                  "paciente": orden.paciente.nombre,
                                  "mensaje": f"VALOR CRÍTICO: {l.nombre} = {l.valor_num} {l.unidad or ''} "
                                             f"({orden.folio}, {orden.paciente.nombre})"})
        umbral = DELTA.get(l.clave)
        if umbral and l.valor_num is not None:
            prev = previos(db, orden, l.clave)
            if prev and prev[0][1]:
                cambio = (l.valor_num - prev[0][1]) / abs(prev[0][1]) * 100
                if abs(cambio) >= umbral:
                    await main.hub.alert({"nivel": "delta", "folio": orden.folio,
                                          "paciente": orden.paciente.nombre,
                                          "mensaje": f"DELTA-CHECK: {l.nombre} {prev[0][1]} → {l.valor_num} "
                                                     f"({cambio:+.0f}%) en {orden.paciente.nombre}"})


async def guardar_lineas(db, orden, items, usuario):
    """Captura de resultados por línea. items: [{id, valor, operador, confirmado}]."""
    import main
    por_id = {l.id: l for l in orden.lineas}
    dias = logic.edad_dias(orden.paciente.fecha_nac, orden.creado)
    a_confirmar, cambios = [], []
    for it in items:
        l = por_id.get(it.get("id"))
        if not l:
            raise HTTPException(422, "Una línea no pertenece a esta orden")
        a = cat.ANALITOS.get(l.clave, {})
        if a.get("calculado") and a.get("deps"):
            tg = next((x.valor_num for x in orden.lineas if x.clave == "trigliceridos"
                       and x.estado == "Con resultado"), None)
            if not (l.clave == "ldl" and tg is not None and tg > 400):
                raise HTTPException(422, f"{l.nombre} se calcula automáticamente")
        valor = it.get("valor")
        if l.tipo_resultado == "numerico":
            if isinstance(valor, str):
                mm = re.match(r"^\s*([<>]?)\s*(-?\d+(?:[.,]\d+)?)\s*$", valor)
                if not mm:
                    raise HTTPException(422, f"Valor no válido para {l.nombre}")
                it = {**it, "operador": mm.group(1) or None}
                valor = float(mm.group(2).replace(",", "."))
            if not isinstance(valor, (int, float)):
                raise HTTPException(422, f"Valor no válido para {l.nombre}")
            problema = logic.plausibilidad(l.clave, valor)
            if problema == "valor_negativo":
                raise HTTPException(422, f"{l.nombre} no puede ser negativo")
            if problema == "implausible" and not it.get("confirmado"):
                a_confirmar.append({"id": l.id, "nombre": l.nombre, "valor": valor})
                continue
        elif a.get("opciones") and valor not in a["opciones"]:
            raise HTTPException(422, f"Valor no válido para {l.nombre}")
        cambios.append((l, valor, it.get("operador")))
    if a_confirmar:
        raise HTTPException(422, {"codigo": "confirmar", "lineas": a_confirmar,
                                  "mensaje": "Valores fuera del rango plausible: confirma para guardarlos"})
    nuevas = []
    for l, valor, operador in cambios:
        prev = l.valor_num if l.tipo_resultado == "numerico" else l.valor_txt
        if l.tipo_resultado == "numerico":
            l.valor_num, l.valor_txt, l.operador = float(valor), None, operador
            logic.aplicar_rango(l, orden.paciente.sexo, dias, main.rangos_db(db, l.clave))
        else:
            l.valor_txt, l.valor_num = str(valor), None
            l.flag = logic.bandera_cualitativa(l.clave, l.valor_txt)
            l.ref_individualizada = True
        l.estado, l.motivo, l.motivo_texto = "Con resultado", None, None
        l.capturado_por, l.capturado_en = usuario, m.now()
        main.audit(db, usuario, "Resultado capturado", orden.folio,
                   {l.nombre: prev}, {l.nombre: valor})
        nuevas.append(l)
    logic.recalcular_calculadas(orden, orden.paciente.sexo, dias)
    logic.alertas_ego(orden.lineas)
    db.commit(); db.refresh(orden)
    await _alertas(db, orden, nuevas)
    return orden


async def marcar_no_realizada(db, orden, linea_id, motivo, motivo_texto, usuario):
    import main
    l = next((x for x in orden.lineas if x.id == linea_id), None)
    if not l:
        raise HTTPException(404, "Línea no encontrada")
    a = cat.ANALITOS.get(l.clave, {})
    if a.get("calculado") and a.get("deps"):
        raise HTTPException(422, f"{l.nombre} se resuelve automáticamente (No calculada)")
    prev = l.valor_num if l.tipo_resultado == "numerico" else l.valor_txt
    l.estado, l.motivo, l.motivo_texto = "No realizada", motivo, motivo_texto or None
    l.valor_num = l.valor_txt = l.flag = None
    l.capturado_por, l.capturado_en = usuario, m.now()
    dias = logic.edad_dias(orden.paciente.fecha_nac, orden.creado)
    logic.recalcular_calculadas(orden, orden.paciente.sexo, dias)
    main.audit(db, usuario, "Análisis no realizado", orden.folio,
               {l.nombre: prev}, {"analisis": l.nombre, "motivo": motivo, "motivo_texto": motivo_texto})
    db.commit(); db.refresh(orden)
    return orden


@router.get("/api/ordenes/{id}/historial")
def historial(id: int, db=Depends(get_db), u=Depends(sec.user)):
    import main
    o = main.get_o(db, id)
    claves = []
    for l in o.lineas:
        if l.tipo_resultado == "numerico" and l.clave not in claves:
            claves.append(l.clave)
    serie = {}
    for clave in claves:
        puntos = [{"fecha": f.isoformat(), "valor": v, "flag": fl}
                  for f, v, fl in reversed(previos(db, o, clave))]
        actual = next((l.valor_num for l in o.lineas if l.clave == clave
                       and l.estado == "Con resultado" and l.valor_num is not None), None)
        if actual is not None:
            puntos.append({"fecha": o.creado.isoformat(), "valor": actual,
                           "flag": next(l.flag for l in o.lineas if l.clave == clave)})
        if puntos:
            serie[cat.ANALITOS[clave]["nombre"]] = puntos
    return {"paciente": o.paciente.nombre, "series": serie}


# ---------- Interoperabilidad: HL7 del analizador y FHIR ----------
@router.post("/api/hl7")
async def hl7(req: Request, db=Depends(get_db), x_api_key: str = Header(default="")):
    if x_api_key != os.getenv("OCAC_ANALYZER_KEY", "analizador-demo-2026"):
        return Response("MSH|^~\\&|MonOCAC\rMSA|AE|clave de analizador inválida\r", status_code=401)
    cuerpo = (await req.body()).decode("utf-8", "ignore").replace("\n", "\r")
    folio, resultados = None, {}
    por_loinc = {v: k for k, v in LOINC.items()}
    por_nombre = {logic.normalizar(a["nombre"]): k for k, a in cat.ANALITOS.items()}
    for seg in cuerpo.split("\r"):
        f = seg.split("|")
        if f[0] == "OBR" and len(f) > 3:
            folio = f[3].strip()
        elif f[0] == "OBX" and len(f) > 5 and f[2].upper() == "NM":
            codigo = f[3].split("^")[0].strip()
            clave = por_loinc.get(codigo) or por_nombre.get(logic.normalizar(f[3].split("^")[-1]))
            try:
                if clave:
                    resultados[clave] = float(f[5])
            except ValueError:
                pass
    o = (db.query(m.Orden).filter(m.Orden.eliminado == False,
                                  (m.Orden.folio == folio) | (m.Orden.folio_anterior == folio))
         .first()) if folio else None
    if not o:
        return Response("MSH|^~\\&|MonOCAC\rMSA|AE|folio no encontrado\r", status_code=404)
    if o.estado_final:
        return Response(f"MSH|^~\\&|MonOCAC\rMSA|AE|orden {o.estado_final.lower()}\r", status_code=409)
    items = []
    for clave, valor in resultados.items():
        l = next((x for x in o.lineas if x.clave == clave and x.estado == "Sin resultado"), None)
        if l and not (cat.ANALITOS[clave].get("calculado") and cat.ANALITOS[clave].get("deps")):
            items.append({"id": l.id, "valor": valor, "confirmado": True})
    if items:
        await guardar_lineas(db, o, items, "analizador")
    import main
    main.audit(db, "analizador", "Resultados HL7 recibidos", o.folio, None,
               {"parametros": [cat.ANALITOS[c]["nombre"] for c in resultados]})
    db.commit()
    return Response(f"MSH|^~\\&|MonOCAC\rMSA|AA|{o.folio} procesado\r")


@router.get("/api/ordenes/{id}/fhir")
def fhir(id: int, db=Depends(get_db), u=Depends(sec.user)):
    import main
    o = main.get_o(db, id)
    estado = "final" if o.estado_final == "Entregada" else "preliminary"
    entradas = [{"resource": {"resourceType": "Patient", "id": o.paciente.expediente,
                              "name": [{"text": o.paciente.nombre}],
                              "gender": "male" if o.paciente.sexo == "M" else "female",
                              "birthDate": o.paciente.fecha_nac}}]
    refs = []
    for l in o.lineas:
        if l.estado != "Con resultado":
            continue
        obs = {"resourceType": "Observation", "id": f"obs-{l.id}", "status": estado,
               "code": {"coding": [{"system": "http://loinc.org", "code": LOINC.get(l.clave, ""),
                                    "display": l.nombre}], "text": l.nombre},
               "subject": {"reference": f"Patient/{o.paciente.expediente}"}}
        if l.valor_num is not None:
            obs["valueQuantity"] = {"value": l.valor_num, "unit": l.unidad or ""}
            if l.ref_min is not None or l.ref_max is not None:
                obs["referenceRange"] = [{"low": {"value": l.ref_min}, "high": {"value": l.ref_max}}]
            if l.flag:
                obs["interpretation"] = [{"text": l.flag}]
        else:
            obs["valueString"] = l.valor_txt
        entradas.append({"resource": obs})
        refs.append({"reference": f"Observation/obs-{l.id}"})
    grupos = []
    for l in o.lineas:
        g = l.grupo or l.nombre
        if g not in grupos:
            grupos.append(g)
    entradas.append({"resource": {"resourceType": "DiagnosticReport", "id": o.folio,
                                  "status": estado, "code": {"text": ", ".join(grupos)},
                                  "subject": {"reference": f"Patient/{o.paciente.expediente}"},
                                  "result": refs}})
    return {"resourceType": "Bundle", "type": "collection", "entry": entradas}


# ---------- PDF de resultados ----------
@router.get("/api/ordenes/{id}/pdf")
def pdf(id: int, db=Depends(get_db), u=Depends(sec.user)):
    import main
    o = main.get_o(db, id)
    if not any(l.estado in logic.RESUELTAS for l in o.lineas):
        raise HTTPException(422, "Aún no hay resultados para imprimir")
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.units import mm
    from reportlab.lib.colors import HexColor, white
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_RIGHT
    TEAL, INDIGO, INK, MUT = HexColor("#0f766e"), HexColor("#4f46e5"), HexColor("#1e293b"), HexColor("#64748b")
    ROJO, AMBAR, VERDE = HexColor("#dc2626"), HexColor("#d97706"), HexColor("#16a34a")
    est = logic.estado_orden(o)
    buf = io.BytesIO()

    def pie(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5); canvas.setFillColor(MUT)
        canvas.drawString(36, 26, f"MonOCAC · Folio {o.folio} · Documento generado electrónicamente")
        canvas.drawRightString(LETTER[0] - 36, 26, f"Página {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=36, rightMargin=36,
                            topMargin=36, bottomMargin=40,
                            title=f"Resultados {o.folio}", author="MonOCAC")
    s_t = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17, textColor=INK, leading=20)
    s_s = ParagraphStyle("s", fontName="Helvetica", fontSize=9, textColor=MUT, leading=12)
    s_c = ParagraphStyle("c", fontName="Helvetica", fontSize=9, textColor=INK, leading=12.5)
    s_cb = ParagraphStyle("cb", parent=s_c, fontName="Helvetica-Bold")
    s_r = ParagraphStyle("r", parent=s_c, alignment=TA_RIGHT)
    logo = os.path.join(os.path.dirname(__file__), "static", "logo.png")
    izq = []
    if os.path.exists(logo):
        izq.append(Image(logo, width=14 * mm, height=14 * mm))
    izq.append([Paragraph("MonOCAC", s_t),
                Paragraph("Sistema de monitoreo y análisis clínico", s_s)])
    head = Table([[izq, [Paragraph("RESULTADOS DE LABORATORIO", ParagraphStyle("h", parent=s_r, fontName="Helvetica-Bold", textColor=TEAL, fontSize=10)),
                         Paragraph(f"Folio <b>{o.folio}</b>", s_r),
                         Paragraph(f"Solicitud: {o.creado:%d/%m/%Y %H:%M}", s_r)]]],
                 colWidths=[300, 240])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    el = [head, Spacer(1, 4), HRFlowable(width="100%", thickness=2, color=TEAL),
          HRFlowable(width="100%", thickness=1, color=INDIGO), Spacer(1, 10)]
    if est != "Entregada":
        texto = ("RESULTADO PRELIMINAR — ORDEN EN PROCESO" if est == "En proceso"
                 else "RESULTADO PRELIMINAR — NO ENTREGADO")
        banda = Table([[Paragraph(f"<b>{texto}</b>", ParagraphStyle("b", parent=s_c, textColor=white, alignment=1))]],
                      colWidths=[540])
        banda.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), AMBAR),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        el += [banda, Spacer(1, 10)]
    if all(l.estado == "No realizada" for l in o.lineas):
        banda = Table([[Paragraph("<b>NINGÚN ANÁLISIS DE ESTA ORDEN SE REALIZÓ</b> — ver motivos por análisis",
                                  ParagraphStyle("b2", parent=s_c, textColor=white, alignment=1))]],
                      colWidths=[540])
        banda.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), ROJO),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        el += [banda, Spacer(1, 10)]
    edad = logic.edad_texto(o.paciente.fecha_nac, o.creado) or "—"
    sexo = "Masculino" if o.paciente.sexo == "M" else "Femenino" if o.paciente.sexo == "F" else "—"
    datos = [[Paragraph("Paciente", s_s), Paragraph(f"<b>{o.paciente.nombre}</b>", s_c),
              Paragraph("Solicitante", s_s), Paragraph(o.solicitante or "—", s_c)],
             [Paragraph("Expediente", s_s), Paragraph(o.paciente.expediente, s_c),
              Paragraph("Diagnóstico presuntivo", s_s), Paragraph(o.diagnostico or "—", s_c)],
             [Paragraph("Sexo / Edad", s_s), Paragraph(f"{sexo} · {edad}", s_c),
              Paragraph("Prioridad", s_s), Paragraph(o.prioridad_txt or "Rutina", s_c)],
             [Paragraph("NSS", s_s), Paragraph(o.paciente.nss or "—", s_c),
              Paragraph("Entrega", s_s),
              Paragraph(f"{o.entregada_en:%d/%m/%Y %H:%M}" if o.entregada_en else "Pendiente", s_c)]]
    if o.orden_original_id:
        original = db.get(m.Orden, o.orden_original_id)
        datos.append([Paragraph("Corrección de", s_s),
                      Paragraph(f"Folio {original.folio if original else ''}", s_c),
                      Paragraph("Motivo", s_s), Paragraph(o.motivo_correccion or "—", s_c)])
    t = Table(datos, colWidths=[85, 185, 110, 160])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HexColor("#f1f5f9")),
                           ("BOX", (0, 0), (-1, -1), 0.6, HexColor("#cbd5e1")),
                           ("INNERGRID", (0, 0), (-1, -1), 0.4, HexColor("#e2e8f0")),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    el += [t, Spacer(1, 12)]
    filas = [[Paragraph("<b>Análisis</b>", s_cb), Paragraph("<b>Resultado</b>", s_cb),
              Paragraph("<b>Unidad</b>", s_cb), Paragraph("<b>Referencia</b>", s_cb),
              Paragraph("<b>Interpretación</b>", s_cb)]]
    estilos = [("BACKGROUND", (0, 0), (-1, 0), HexColor("#e0f2f1")),
               ("LINEBELOW", (0, 0), (-1, 0), 1, TEAL),
               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
               ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    grupo_actual = None
    for l in o.lineas:
        g = l.grupo or l.nombre
        if g != grupo_actual:
            grupo_actual = g
            filas.append([Paragraph(f"<b>{g}</b>", ParagraphStyle("g", parent=s_c, textColor=TEAL)), "", "", "", ""])
            estilos.append(("SPAN", (0, len(filas) - 1), (-1, len(filas) - 1)))
            estilos.append(("BACKGROUND", (0, len(filas) - 1), (-1, len(filas) - 1), HexColor("#f8fafc")))
        nombre = l.nombre + (f" ({l.serie})" if l.serie else "")
        if l.calculado:
            nombre += " · calculado"
        if l.glucosa_tipo:
            nombre += f" · muestra {l.glucosa_tipo}"
        if l.ayuno is not None:
            nombre += " · con ayuno" if l.ayuno else " · sin ayuno"
        if l.estado == "Con resultado":
            valor = (f"{l.operador or ''}{l.valor_num:g}" if l.valor_num is not None else (l.valor_txt or ""))
            ref = "—"
            if l.ref_min is not None or l.ref_max is not None:
                ref = f"{l.ref_min if l.ref_min is not None else '—'} – {l.ref_max if l.ref_max is not None else '—'}"
                if not l.ref_individualizada:
                    ref += " *"
            interp = {"crítico": "CRÍTICO", "alto": "Alto", "bajo": "Bajo",
                      "anormal": "Anormal", "normal": "Normal"}.get(l.flag, "—")
            color = {"crítico": ROJO, "alto": AMBAR, "bajo": AMBAR, "anormal": AMBAR}.get(l.flag, VERDE)
            filas.append([Paragraph(nombre, s_c),
                          Paragraph(f"<b>{valor}</b>", ParagraphStyle("v", parent=s_c, textColor=color)),
                          Paragraph(l.unidad or "", s_c), Paragraph(ref, s_c),
                          Paragraph(interp, ParagraphStyle("i", parent=s_c, textColor=color))])
        elif l.estado == "No realizada":
            motivo = l.motivo or ""
            if l.motivo_texto:
                motivo = f"{motivo}: {l.motivo_texto}" if motivo else l.motivo_texto
            filas.append([Paragraph(nombre, s_c), Paragraph("<b>No realizada</b>", s_c),
                          Paragraph("", s_c), Paragraph("", s_c),
                          Paragraph(motivo, ParagraphStyle("m", parent=s_c, textColor=MUT))])
        elif l.estado == "No calculada":
            filas.append([Paragraph(nombre, s_c), Paragraph("<b>No calculada</b>", s_c),
                          Paragraph("", s_c), Paragraph("", s_c),
                          Paragraph(l.motivo or "", ParagraphStyle("m2", parent=s_c, textColor=MUT))])
        else:
            filas.append([Paragraph(nombre, s_c), Paragraph("Pendiente", s_c),
                          Paragraph("", s_c), Paragraph("", s_c), Paragraph("", s_c)])
    tabla = Table(filas, colWidths=[200, 90, 70, 90, 90], repeatRows=1)
    tabla.setStyle(TableStyle(estilos))
    el.append(tabla)
    if any(not l.ref_individualizada and l.estado == "Con resultado" for l in o.lineas):
        el += [Spacer(1, 6), Paragraph("* Referencia no individualizada: faltan sexo o fecha de nacimiento del paciente.", s_s)]
    el += [Spacer(1, 26)]
    validador = o.entregada_por or ""
    firma = Table([[Paragraph("_________________________<br/>Químico responsable" +
                              (f"<br/>{validador}" if validador else ""), s_c),
                    Paragraph(f"Estado de la orden: <b>{est}</b><br/>"
                              f"Impreso: {datetime.now():%d/%m/%Y %H:%M}", s_r)]],
                  colWidths=[270, 270])
    el.append(firma)
    doc.build(el, onFirstPage=pie, onLaterPages=pie)
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="resultados-{o.folio}.pdf"'})


# ---------- Gestión de usuarios (solo administrador) ----------
class UsuarioIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-z0-9._-]+$")
    nombre: str = Field(min_length=3, max_length=100)
    rol: str = Field(pattern="^(admin|medico|quimico|recepcion)$")
    especialidad: str = Field("", max_length=100)
    password: str = Field("", max_length=100)


def uout(u):
    return {"id": u.id, "username": u.username, "nombre": u.nombre, "rol": u.rol,
            "especialidad": u.especialidad or "", "activo": u.activo}


@router.get("/api/usuarios")
def usuarios(db=Depends(get_db), u=Depends(sec.roles("admin"))):
    return [uout(x) for x in db.query(m.Usuario).order_by(m.Usuario.id).all()]


@router.post("/api/usuarios", status_code=201)
def crear_usuario(d: UsuarioIn, db=Depends(get_db), u=Depends(sec.roles("admin"))):
    import main
    if len(d.password) < 8:
        raise HTTPException(422, "La contraseña debe tener al menos 8 caracteres")
    if db.query(m.Usuario).filter_by(username=d.username).first():
        raise HTTPException(422, "Ese usuario ya existe")
    x = m.Usuario(username=d.username, nombre=d.nombre, rol=d.rol, especialidad=d.especialidad,
                  hashed_password=sec.hash_pw(d.password))
    db.add(x)
    main.audit(db, u["sub"], "Usuario creado", None, None, {"username": d.username, "rol": d.rol})
    db.commit(); db.refresh(x)
    return uout(x)


@router.put("/api/usuarios/{id}")
def editar_usuario(id: int, d: UsuarioIn, db=Depends(get_db), u=Depends(sec.roles("admin"))):
    import main
    x = db.get(m.Usuario, id)
    if not x:
        raise HTTPException(404, "Usuario no encontrado")
    prev = uout(x)
    x.nombre, x.rol, x.especialidad = d.nombre, d.rol, d.especialidad
    if d.password:
        if len(d.password) < 8:
            raise HTTPException(422, "La contraseña debe tener al menos 8 caracteres")
        x.hashed_password = sec.hash_pw(d.password)
    main.audit(db, u["sub"], "Usuario editado", None, prev, uout(x))
    db.commit()
    return uout(x)


@router.post("/api/usuarios/{id}/activo")
def activo_usuario(id: int, db=Depends(get_db), u=Depends(sec.roles("admin"))):
    import main
    x = db.get(m.Usuario, id)
    if not x:
        raise HTTPException(404, "Usuario no encontrado")
    if x.username == u["sub"]:
        raise HTTPException(422, "No puedes desactivar tu propia cuenta")
    x.activo = not x.activo
    main.audit(db, u["sub"], "Usuario activado" if x.activo else "Usuario desactivado",
               None, None, {"username": x.username})
    db.commit()
    return uout(x)
