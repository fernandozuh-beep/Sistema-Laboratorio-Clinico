# Catálogo clínico de MonOCAC — giro a hospital, Fase 1.
# Fuente: diseño clínico y de datos v3 (auditado), tablas 1.1 y 1.2 (filas Fase 1),
# catálogo operativo §2 y mapa diagnóstico §3. Los valores marcados (verificar) en el
# diseño se cargan tal cual; su validación sanitaria contra el inserto del reactivo
# es requisito de uso clínico, no de construcción del sistema.
# Fase 2 (LCR, toxicología, perfil de hierro, B12/folato, PTH, PSA, fármacos,
# orina de 24 h, gasometría venosa, etc.) se agrega después sin rehacer esta estructura.

# Bandas de edad en días (edad exacta a la fecha de la orden).
RN = (0, 28)            # recién nacido 0–28 días
M1_2 = (29, 60)         # 1–2 meses
M3_11 = (61, 364)       # 3–11 meses
M1_11 = (29, 364)       # 1–11 meses
A0_9 = (0, 3651)        # 0–9 años
A1_4 = (365, 1825)      # 1–4 años
A1_5 = (365, 2190)      # 1–5 años
A1_11 = (365, 4382)     # 1–11 años
A1_17 = (365, 6573)     # 1–17 años
A2_19 = (730, 7304)     # 2–19 años
A6_12 = (2191, 4747)    # 6–12 años
A10_19 = (3652, 7304)   # 10–19 años
A12_17 = (4383, 6573)   # 12–17 años
ADULTO = (6574, None)   # ≥18 años
TODAS = (0, None)
MENOR50 = (6574, 18261)
MAYOR50 = (18262, None)
MENOR75 = (6574, 27392)
MAYOR75 = (27393, None)
MAYOR60 = (21914, None)


def R(sexo, banda, rmin, rmax, cb=None, ca=None):
    """Fila de rango: (sexo 'M'|'F'|'*', edad_min_dias, edad_max_dias, ref_min, ref_max, crit_bajo, crit_alto)."""
    return (sexo, banda[0], banda[1], rmin, rmax, cb, ca)


SUERO = ("Suero", "Tubo tapa amarilla/roja (suero)")
EDTA = ("Sangre total EDTA", "Tubo tapa morada (EDTA)")
CITRATO = ("Plasma citrato", "Tubo tapa azul (citrato)")
ORINA = ("Orina", "Frasco estéril de orina")
ARTERIAL = ("Sangre arterial heparinizada", "Jeringa heparinizada (gasometría)")


def A(nombre, area, unidad="", tipo="numerico", muestra=SUERO, sinonimos=(), calculado=False,
      deps=(), opciones=None, normales=None, rangos=(), fase=1, plaus=None, negativo_ok=False,
      ayuno=False, glucosa_tipo=False):
    return {"nombre": nombre, "area": area, "unidad": unidad, "tipo": tipo,
            "muestra": muestra[0], "tubo": muestra[1], "sinonimos": list(sinonimos),
            "calculado": calculado, "deps": list(deps), "opciones": opciones,
            "normales": normales, "rangos": list(rangos), "fase": fase, "plaus": plaus,
            "negativo_ok": negativo_ok, "ayuno": ayuno, "glucosa_tipo": glucosa_tipo}


SEMI = ["Negativo", "Trazas", "+", "++", "+++"]
POSNEG = ["Negativo", "Positivo"]
HEM = "Hematología"; QUI = "Química clínica"; URG = "Urgencias"
URO = "Uroanálisis"; MIC = "Microbiología"; INM = "Inmunohematología"

ANALITOS = {
    # ---------- Biometría hemática ----------
    "hemoglobina": A("Hemoglobina", HEM, "g/dL", muestra=EDTA, sinonimos=["hb"], plaus=(0, 30), rangos=[
        R("M", ADULTO, 13.2, 16.6, 7.0, 20.0), R("F", ADULTO, 11.6, 15.0, 7.0, 20.0),
        R("*", RN, 14.0, 22.0, 10.0, 24.0), R("*", M1_2, 9.0, 14.0, 7.0, 20.0),
        R("*", M3_11, 10.5, 13.5, 7.0, 20.0), R("*", A1_11, 11.5, 14.5, 7.0, 20.0),
        R("M", A12_17, 13.0, 16.0, 7.0, 20.0), R("F", A12_17, 12.0, 15.5, 7.0, 20.0)]),
    "hematocrito": A("Hematocrito", HEM, "%", muestra=EDTA, sinonimos=["hto"], rangos=[
        R("M", ADULTO, 38.3, 48.6, 20, 60), R("F", ADULTO, 35.5, 44.9, 20, 60),
        R("*", RN, 42, 65, 30, 70), R("*", M1_2, 28, 42, 20, 60),
        R("*", M3_11, 32, 40, 20, 60), R("*", A1_11, 33, 43, 20, 60)]),
    "eritrocitos": A("Eritrocitos", HEM, "×10⁶/µL", muestra=EDTA, rangos=[
        R("M", ADULTO, 4.35, 5.65), R("F", ADULTO, 3.92, 5.13),
        R("*", RN, 4.10, 6.10), R("*", M1_11, 3.50, 5.10), R("*", A1_11, 3.90, 5.30)]),
    "vcm": A("VCM", HEM, "fL", muestra=EDTA, rangos=[
        R("*", ADULTO, 80, 100), R("*", RN, 95, 120), R("*", M1_11, 72, 95),
        R("*", A1_5, 70, 86), R("*", A6_12, 77, 95)]),
    "hcm": A("HCM", HEM, "pg", muestra=EDTA, rangos=[
        R("*", ADULTO, 27, 33), R("*", RN, 31, 37), R("*", A1_11, 24, 30)]),
    "chcm": A("CHCM", HEM, "g/dL", muestra=EDTA, rangos=[R("*", TODAS, 32, 36)]),
    "rdw": A("RDW", HEM, "%", muestra=EDTA, rangos=[R("*", TODAS, 11.5, 14.5)]),
    "leucocitos": A("Leucocitos", HEM, "×10³/µL", muestra=EDTA, sinonimos=["wbc"], rangos=[
        R("*", ADULTO, 4.0, 11.0, 2.0, 30.0), R("*", RN, 9.0, 30.0, 2.0, 35.0),
        R("*", M1_11, 6.0, 17.5, 2.0, 30.0), R("*", A1_5, 5.5, 15.5, 2.0, 30.0),
        R("*", A6_12, 4.5, 13.5, 2.0, 30.0)]),
    "neutrofilos_abs": A("Neutrófilos absolutos", HEM, "×10³/µL", muestra=EDTA, rangos=[
        R("*", ADULTO, 1.8, 7.7, 0.5), R("*", RN, 6.0, 26.0, 0.5), R("*", (29, 1825), 1.5, 8.5, 0.5)]),
    "neutrofilos_pct": A("Neutrófilos %", HEM, "%", muestra=EDTA, rangos=[
        R("*", ADULTO, 40, 70), R("*", RN, 45, 80), R("*", (29, 1825), 20, 45)]),
    "linfocitos_abs": A("Linfocitos absolutos", HEM, "×10³/µL", muestra=EDTA, rangos=[
        R("*", ADULTO, 1.0, 4.8), R("*", RN, 2.0, 11.0), R("*", (29, 1825), 2.0, 9.0)]),
    "linfocitos_pct": A("Linfocitos %", HEM, "%", muestra=EDTA, rangos=[
        R("*", ADULTO, 20, 40), R("*", RN, 15, 35), R("*", (29, 1825), 40, 70)]),
    "monocitos_abs": A("Monocitos absolutos", HEM, "×10³/µL", muestra=EDTA, rangos=[R("*", TODAS, 0.2, 0.95)]),
    "monocitos_pct": A("Monocitos %", HEM, "%", muestra=EDTA, rangos=[R("*", TODAS, 2, 8)]),
    "eosinofilos_abs": A("Eosinófilos absolutos", HEM, "×10³/µL", muestra=EDTA, rangos=[R("*", TODAS, 0, 0.5)]),
    "eosinofilos_pct": A("Eosinófilos %", HEM, "%", muestra=EDTA, rangos=[R("*", TODAS, 1, 4)]),
    "basofilos_abs": A("Basófilos absolutos", HEM, "×10³/µL", muestra=EDTA, rangos=[R("*", TODAS, 0, 0.2)]),
    "basofilos_pct": A("Basófilos %", HEM, "%", muestra=EDTA, rangos=[R("*", TODAS, 0, 1)]),
    "plaquetas": A("Plaquetas", HEM, "×10³/µL", muestra=EDTA, sinonimos=["plt"], rangos=[
        R("*", ADULTO, 150, 450, 20, 1000), R("*", RN, 150, 450, 50, 1000),
        R("*", (29, 6573), 150, 450, 20, 1000)]),
    "vpm": A("Volumen plaquetario medio", HEM, "fL", muestra=EDTA, sinonimos=["vpm"], rangos=[R("*", TODAS, 7.5, 11.5)]),
    "reticulocitos_pct": A("Reticulocitos %", HEM, "%", muestra=EDTA, rangos=[
        R("*", ADULTO, 0.5, 2.5), R("*", RN, 2.0, 6.0), R("*", (29, 6573), 0.5, 2.5)]),
    "reticulocitos_abs": A("Reticulocitos absolutos", HEM, "×10³/µL", muestra=EDTA, rangos=[R("*", TODAS, 25, 85)]),
    "vsg": A("VSG", HEM, "mm/h", muestra=EDTA, sinonimos=["velocidad de sedimentación"], rangos=[
        R("M", MENOR50, None, 15), R("M", MAYOR50, None, 20),
        R("F", MENOR50, None, 20), R("F", MAYOR50, None, 30),
        R("*", (0, 6573), 0, 10)]),
    "frotis_eritrocitos": A("Frotis: morfología de eritrocitos", HEM, tipo="descriptivo", muestra=EDTA),
    "frotis_leucocitos": A("Frotis: morfología de leucocitos", HEM, tipo="descriptivo", muestra=EDTA),
    "frotis_plaquetas": A("Frotis: morfología de plaquetas", HEM, tipo="descriptivo", muestra=EDTA),
    "grupo_sanguineo": A("Grupo sanguíneo ABO", INM, tipo="cualitativo", muestra=EDTA,
                         opciones=["O", "A", "B", "AB"], sinonimos=["grupo y rh", "abo"]),
    "rh": A("Factor Rh (D)", INM, tipo="cualitativo", muestra=EDTA, opciones=["Positivo", "Negativo"]),
    "pruebas_cruzadas": A("Pruebas cruzadas", INM, tipo="cualitativo", muestra=EDTA,
                          opciones=["Compatible", "Incompatible"], sinonimos=["compatibilidad"]),
    # ---------- Química clínica ----------
    "glucosa": A("Glucosa sérica", QUI, "mg/dL", sinonimos=["glucosa"], plaus=(0, 2000), glucosa_tipo=True, rangos=[
        R("*", ADULTO, 70, 100, 40, 500), R("*", RN, 40, 60, 30, 250),
        R("*", M1_11, 60, 100, 40, 500), R("*", (730, 6573), 70, 100, 40, 500)]),
    "urea": A("Urea", QUI, "mg/dL", rangos=[
        R("*", ADULTO, 15, 45, None, 200), R("*", A1_17, 11, 36, None, 200),
        R("*", MAYOR60, 15, 50, None, 200)]),
    "creatinina": A("Creatinina", QUI, "mg/dL", plaus=(0, 30), rangos=[
        R("M", ADULTO, 0.74, 1.35, None, 5.0), R("F", ADULTO, 0.59, 1.04, None, 5.0),
        R("*", RN, 0.30, 1.00, None, 2.5), R("*", M1_11, 0.20, 0.40, None, 2.5),
        R("*", A1_11, 0.30, 0.70, None, 2.5), R("*", A12_17, 0.50, 1.00, None, 2.5)]),
    "acido_urico": A("Ácido úrico", QUI, "mg/dL", rangos=[
        R("M", ADULTO, 3.4, 7.0), R("F", ADULTO, 2.4, 6.0), R("*", A1_11, 2.0, 5.5)]),
    "bun": A("BUN", QUI, "mg/dL", calculado=True, deps=["urea"], rangos=[
        R("*", ADULTO, 7, 20, None, 100), R("*", A1_17, 5, 18, None, 100)]),
    "tfge": A("TFGe (CKD-EPI 2021)", QUI, "mL/min/1.73 m²", calculado=True, deps=["creatinina"],
              sinonimos=["tfg", "filtrado glomerular"], rangos=[R("*", ADULTO, 90, None)]),
    "colesterol_total": A("Colesterol total", QUI, "mg/dL", ayuno=True, rangos=[
        R("*", ADULTO, None, 200), R("*", A2_19, None, 170)]),
    "trigliceridos": A("Triglicéridos", QUI, "mg/dL", ayuno=True, rangos=[
        R("*", ADULTO, None, 150, None, 1000), R("*", A0_9, None, 75, None, 1000),
        R("*", A10_19, None, 90, None, 1000)]),
    "hdl": A("HDL", QUI, "mg/dL", ayuno=True, rangos=[
        R("M", ADULTO, 40, None), R("F", ADULTO, 50, None), R("*", A2_19, 45, None)]),
    "ldl": A("LDL", QUI, "mg/dL", calculado=True, deps=["colesterol_total", "hdl", "trigliceridos"],
             ayuno=True, rangos=[R("*", ADULTO, None, 100), R("*", A2_19, None, 110)]),
    "vldl": A("VLDL", QUI, "mg/dL", calculado=True, deps=["trigliceridos"], ayuno=True,
              rangos=[R("*", TODAS, None, 30)]),
    "no_hdl": A("Colesterol no-HDL", QUI, "mg/dL", calculado=True, deps=["colesterol_total", "hdl"],
                ayuno=True, rangos=[R("*", ADULTO, None, 130), R("*", A2_19, None, 120)]),
    "sodio": A("Sodio", QUI, "mmol/L", sinonimos=["na"], plaus=(80, 200), rangos=[
        R("*", ADULTO, 135, 145, 120, 160), R("*", RN, 133, 146, 120, 160),
        R("*", (29, 6573), 135, 145, 120, 160)]),
    "potasio": A("Potasio", QUI, "mmol/L", sinonimos=["k"], plaus=(0, 15), rangos=[
        R("*", ADULTO, 3.5, 5.1, 2.5, 6.2), R("*", RN, 3.7, 5.9, 2.5, 6.2),
        R("*", M1_11, 4.1, 5.3, 2.5, 6.2), R("*", (365, 6573), 3.5, 5.1, 2.5, 6.2)]),
    "cloro": A("Cloro", QUI, "mmol/L", sinonimos=["cl"], rangos=[
        R("*", (29, None), 98, 107, 80, 125), R("*", RN, 96, 110, 80, 125)]),
    "calcio": A("Calcio total", QUI, "mg/dL", rangos=[
        R("*", ADULTO, 8.6, 10.2, 6.5, 13.0), R("*", RN, 7.6, 10.4, 6.5, 13.0),
        R("*", A1_11, 9.0, 11.0, 6.5, 13.0)]),
    "magnesio": A("Magnesio", QUI, "mg/dL", sinonimos=["mg"], rangos=[R("*", TODAS, 1.7, 2.2, 1.0, 4.9)]),
    "fosforo": A("Fósforo", QUI, "mg/dL", rangos=[
        R("*", ADULTO, 2.5, 4.5, 1.0), R("*", RN, 4.5, 9.0, 1.0), R("*", A1_11, 4.0, 7.0, 1.0)]),
    "bicarbonato": A("CO₂ total / Bicarbonato sérico", QUI, "mmol/L", sinonimos=["bicarbonato", "co2"],
                     rangos=[R("*", ADULTO, 22, 29, 10, 40), R("*", (0, 364), 19, 25, 10, 40),
                             R("*", (365, 6573), 22, 29, 10, 40)]),
    "brecha_anionica": A("Brecha aniónica", QUI, "mmol/L", calculado=True,
                         deps=["sodio", "cloro", "bicarbonato"], sinonimos=["anion gap"],
                         rangos=[R("*", TODAS, 8, 16, None, 24)]),
    "osmolaridad": A("Osmolaridad sérica", QUI, "mOsm/kg", calculado=True,
                     deps=["sodio", "glucosa", "bun"], rangos=[R("*", TODAS, 275, 295, 250, 320)]),
    "bilirrubina_total": A("Bilirrubina total", QUI, "mg/dL", rangos=[
        R("*", ADULTO, 0.1, 1.2, None, 15.0), R("*", RN, 0.1, 12.0, None, 15.0),
        R("*", (29, 6573), 0.1, 1.2, None, 15.0)]),
    "bilirrubina_directa": A("Bilirrubina directa", QUI, "mg/dL", rangos=[R("*", TODAS, 0.0, 0.3)]),
    "bilirrubina_indirecta": A("Bilirrubina indirecta", QUI, "mg/dL", calculado=True,
                               deps=["bilirrubina_total", "bilirrubina_directa"],
                               rangos=[R("*", TODAS, 0.0, 0.9)]),
    "ast": A("AST (TGO)", QUI, "U/L", sinonimos=["tgo"], rangos=[
        R("M", ADULTO, 8, 48), R("F", ADULTO, 8, 43), R("*", (0, 6573), 8, 60)]),
    "alt": A("ALT (TGP)", QUI, "U/L", sinonimos=["tgp"], rangos=[
        R("M", ADULTO, 7, 55), R("F", ADULTO, 7, 45), R("*", (0, 6573), 7, 45)]),
    "fosfatasa_alcalina": A("Fosfatasa alcalina", QUI, "U/L", sinonimos=["fa"], rangos=[
        R("M", ADULTO, 45, 115), R("F", ADULTO, 35, 104), R("*", (0, 6573), 100, 390)]),
    "ggt": A("GGT", QUI, "U/L", rangos=[
        R("M", ADULTO, 8, 61), R("F", ADULTO, 5, 36), R("*", RN, 5, 180), R("*", (29, 6573), 5, 61)]),
    "proteinas_totales": A("Proteínas totales", QUI, "g/dL", rangos=[
        R("*", ADULTO, 6.0, 8.3), R("*", RN, 4.6, 7.4), R("*", (29, 6573), 6.0, 8.3)]),
    "albumina": A("Albúmina", QUI, "g/dL", rangos=[
        R("*", ADULTO, 3.5, 5.0, 2.0), R("*", RN, 2.8, 4.4, 2.0), R("*", (29, 6573), 3.5, 5.0, 2.0)]),
    "globulinas": A("Globulinas", QUI, "g/dL", calculado=True, deps=["proteinas_totales", "albumina"],
                    rangos=[R("*", TODAS, 2.0, 3.5)]),
    "ldh": A("LDH", QUI, "U/L", rangos=[R("*", ADULTO, 140, 280), R("*", (0, 6573), 150, 360)]),
    "amilasa": A("Amilasa", QUI, "U/L", rangos=[R("*", TODAS, 30, 110)]),
    "lipasa": A("Lipasa", QUI, "U/L", rangos=[R("*", TODAS, 13, 60)]),
    "ck_total": A("CK total", QUI, "U/L", sinonimos=["cpk"], rangos=[
        R("M", ADULTO, 39, 308), R("F", ADULTO, 26, 192), R("*", (0, 6573), 26, 308)]),
    "ck_mb": A("CK-MB", QUI, "ng/mL", rangos=[R("*", TODAS, None, 5.0)]),
    "troponina_i": A("Troponina I", URG, "ng/mL", sinonimos=["troponina"], rangos=[
        R("*", TODAS, 0, 0.04, None, 0.4)]),
    "bnp": A("BNP", URG, "pg/mL", rangos=[R("*", TODAS, None, 100)]),
    "nt_probnp": A("NT-proBNP", URG, "pg/mL", rangos=[
        R("*", MENOR75, None, 125), R("*", MAYOR75, None, 450), R("*", (0, 6573), None, 125)]),
    "pcr": A("Proteína C reactiva", QUI, "mg/dL", sinonimos=["pcr"], rangos=[R("*", TODAS, None, 0.5)]),
    "procalcitonina": A("Procalcitonina", URG, "ng/mL", sinonimos=["pct"], rangos=[
        R("*", TODAS, None, 0.10, None, 2.0)]),
    "lactato": A("Lactato", URG, "mmol/L", muestra=ARTERIAL, rangos=[R("*", TODAS, 0.5, 2.2, None, 4.0)]),
    "dimero_d": A("Dímero D", HEM, "ng/mL FEU", muestra=CITRATO, rangos=[R("*", TODAS, None, 500)]),
    "fibrinogeno": A("Fibrinógeno", HEM, "mg/dL", muestra=CITRATO, rangos=[R("*", TODAS, 200, 400, 100)]),
    "inr": A("INR", HEM, "", muestra=CITRATO, rangos=[
        R("*", ADULTO, 0.8, 1.2, None, 5.0), R("*", (0, 3), 1.0, 1.6, None, 5.0),
        R("*", (4, 6573), 0.8, 1.2, None, 5.0)]),
    "tp": A("TP", HEM, "seg", muestra=CITRATO, sinonimos=["tiempo de protrombina"], rangos=[
        R("*", ADULTO, 11, 13.5), R("*", (0, 3), 12, 16), R("*", (4, 6573), 11, 13.5)]),
    "ttpa": A("TTPa", HEM, "seg", muestra=CITRATO, rangos=[
        R("*", ADULTO, 25, 35, None, 70), R("*", (0, 3), 30, 45, None, 70),
        R("*", (4, 6573), 25, 35, None, 70)]),
    "hba1c": A("Hemoglobina glucosilada (HbA1c)", QUI, "%", muestra=EDTA, sinonimos=["hba1c"],
               rangos=[R("*", TODAS, 4.0, 5.6, None, 14.0)]),
    "tsh": A("TSH", QUI, "mIU/L", rangos=[R("*", TODAS, 0.4, 4.0, 0.01, 50)]),
    "t4_libre": A("T4 libre", QUI, "ng/dL", rangos=[R("*", TODAS, 0.8, 1.8)]),
    "t3_libre": A("T3 libre", QUI, "pg/mL", rangos=[R("*", TODAS, 2.3, 4.2)]),
    "beta_hcg": A("β-hCG cuantitativa", QUI, "mIU/mL", sinonimos=["hcg", "embarazo"], rangos=[
        R("F", ADULTO, None, 5.0), R("M", ADULTO, None, 2.0), R("*", (0, 6573), None, 2.0)]),
    "albumina_creatinina_orina": A("Albúmina/creatinina urinaria", URO, "mg/g", muestra=ORINA,
                                   rangos=[R("*", TODAS, None, 30)]),
    # ---------- Gasometría arterial ----------
    "ph_art": A("Gasometría arterial: pH", URG, "", muestra=ARTERIAL, plaus=(6.5, 8.0),
                rangos=[R("*", TODAS, 7.35, 7.45, 7.20, 7.60)]),
    "pco2_art": A("Gasometría arterial: pCO₂", URG, "mmHg", muestra=ARTERIAL,
                  rangos=[R("*", TODAS, 35, 45, 20, 70)]),
    "po2_art": A("Gasometría arterial: pO₂", URG, "mmHg", muestra=ARTERIAL, rangos=[
        R("*", ADULTO, 80, 100, 40), R("*", RN, 60, 80, 40), R("*", (29, 6573), 80, 100, 40)]),
    "hco3_art": A("Gasometría arterial: HCO₃⁻", URG, "mmol/L", muestra=ARTERIAL, calculado=True,
                  deps=[], rangos=[R("*", TODAS, 22, 26, 10, 40)]),
    "exceso_base_art": A("Gasometría arterial: exceso de base", URG, "mmol/L", muestra=ARTERIAL,
                         calculado=True, deps=[], negativo_ok=True,
                         rangos=[R("*", TODAS, -2, 2, -10, 10)]),
    "sao2": A("Gasometría arterial: SaO₂", URG, "%", muestra=ARTERIAL,
              rangos=[R("*", TODAS, 95, 100, 80)]),
}

# ---------- EGO (23 elementos) y microbiología ----------
ANALITOS.update({
    "ego_color": A("EGO: color", URO, tipo="cualitativo", muestra=ORINA,
                   opciones=["Amarillo claro", "Amarillo", "Ámbar", "Anaranjado", "Rojizo", "Café", "Verde", "Incoloro"],
                   normales=["Amarillo claro", "Amarillo", "Ámbar"]),
    "ego_aspecto": A("EGO: aspecto", URO, tipo="cualitativo", muestra=ORINA,
                     opciones=["Transparente", "Ligeramente turbio", "Turbio", "Muy turbio"],
                     normales=["Transparente"]),
    "ego_densidad": A("EGO: densidad", URO, "", muestra=ORINA, plaus=(1.0, 1.06),
                      rangos=[R("*", TODAS, 1.005, 1.030)]),
    "ego_ph": A("EGO: pH", URO, "", muestra=ORINA, plaus=(3, 10), rangos=[R("*", TODAS, 4.5, 8.0)]),
    "ego_glucosa": A("EGO: glucosa", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_proteinas": A("EGO: proteínas", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_bilirrubina": A("EGO: bilirrubina", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_urobilinogeno": A("EGO: urobilinógeno", URO, "mg/dL", muestra=ORINA, rangos=[R("*", TODAS, None, 1.0)]),
    "ego_cetonas": A("EGO: cetonas", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_sangre": A("EGO: sangre/hemoglobina", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_nitritos": A("EGO: nitritos", URO, tipo="cualitativo", muestra=ORINA, opciones=POSNEG, normales=["Negativo"]),
    "ego_esterasa": A("EGO: esterasa leucocitaria", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_ascorbico": A("EGO: ácido ascórbico", URO, tipo="semicuantitativo", muestra=ORINA, opciones=SEMI, normales=["Negativo"]),
    "ego_leucocitos": A("EGO: leucocitos (sedimento)", URO, "/campo 40×", muestra=ORINA, rangos=[R("*", TODAS, 0, 5)]),
    "ego_eritrocitos": A("EGO: eritrocitos (sedimento)", URO, "/campo 40×", muestra=ORINA, rangos=[R("*", TODAS, 0, 3)]),
    "ego_cel_escamosas": A("EGO: células epiteliales escamosas", URO, tipo="semicuantitativo", muestra=ORINA,
                           opciones=["Escasas", "Moderadas", "Abundantes"], normales=["Escasas", "Moderadas"]),
    "ego_cel_tubulares": A("EGO: células epiteliales tubulares/transicionales", URO, tipo="semicuantitativo",
                           muestra=ORINA, opciones=["Ausentes", "Escasas", "Moderadas", "Abundantes"],
                           normales=["Ausentes", "Escasas"]),
    "ego_cilindros": A("EGO: cilindros", URO, tipo="descriptivo", muestra=ORINA),
    "ego_cristales": A("EGO: cristales", URO, tipo="descriptivo", muestra=ORINA),
    "ego_bacterias": A("EGO: bacterias", URO, tipo="semicuantitativo", muestra=ORINA,
                       opciones=["Ausentes", "Escasas", "Moderadas", "Abundantes"], normales=["Ausentes", "Escasas"]),
    "ego_levaduras": A("EGO: levaduras/hifas", URO, tipo="semicuantitativo", muestra=ORINA,
                       opciones=["Ausentes", "Escasas", "Moderadas", "Abundantes"], normales=["Ausentes"]),
    "ego_parasitos": A("EGO: parásitos (Trichomonas)", URO, tipo="cualitativo", muestra=ORINA,
                       opciones=POSNEG, normales=["Negativo"]),
    "ego_moco": A("EGO: moco", URO, tipo="semicuantitativo", muestra=ORINA,
                  opciones=["Ausente", "Escaso", "Moderado", "Abundante"], normales=["Ausente", "Escaso"]),
    "urocultivo_recuento": A("Urocultivo: recuento", MIC, "UFC/mL", muestra=ORINA),
    "urocultivo_microorganismo": A("Urocultivo: microorganismo", MIC, tipo="descriptivo", muestra=ORINA),
    "urocultivo_antibiograma": A("Urocultivo: antibiograma", MIC, tipo="descriptivo", muestra=ORINA),
    "hemocultivo_resultado": A("Hemocultivo: resultado", MIC, tipo="cualitativo",
                               muestra=("Sangre (frascos aerobio/anaerobio)", "Frascos de hemocultivo"),
                               opciones=["Negativo", "Positivo"], normales=["Negativo"]),
    "hemocultivo_microorganismo": A("Hemocultivo: microorganismo", MIC, tipo="descriptivo",
                                    muestra=("Sangre (frascos aerobio/anaerobio)", "Frascos de hemocultivo")),
    "hemocultivo_antibiograma": A("Hemocultivo: antibiograma", MIC, tipo="descriptivo",
                                  muestra=("Sangre (frascos aerobio/anaerobio)", "Frascos de hemocultivo")),
    "coproparasitoscopico": A("Coproparasitoscópico", MIC, tipo="descriptivo",
                              muestra=("Heces", "Frasco de heces")),
    "dengue_ns1": A("Dengue NS1", MIC, tipo="cualitativo", opciones=POSNEG, normales=["Negativo"]),
    "dengue_igm": A("Dengue IgM", MIC, tipo="cualitativo", opciones=POSNEG, normales=["Negativo"]),
    "dengue_igg": A("Dengue IgG", MIC, tipo="cualitativo", opciones=POSNEG, normales=["Negativo"]),
    "anti_vha_igm": A("Anti-VHA IgM (hepatitis A)", MIC, tipo="cualitativo", opciones=POSNEG, normales=["Negativo"]),
    "hbsag": A("HBsAg (hepatitis B)", MIC, tipo="cualitativo", opciones=POSNEG, normales=["Negativo"]),
    "anti_vhc": A("Anti-VHC (hepatitis C)", MIC, tipo="cualitativo", opciones=POSNEG, normales=["Negativo"]),
})

EGO_FISICO = ["ego_color", "ego_aspecto", "ego_densidad", "ego_ph"]
EGO_QUIMICO = ["ego_glucosa", "ego_proteinas", "ego_bilirrubina", "ego_urobilinogeno", "ego_cetonas",
               "ego_sangre", "ego_nitritos", "ego_esterasa", "ego_ascorbico"]
EGO_SEDIMENTO = ["ego_leucocitos", "ego_eritrocitos", "ego_cel_escamosas", "ego_cel_tubulares",
                 "ego_cilindros", "ego_cristales", "ego_bacterias", "ego_levaduras",
                 "ego_parasitos", "ego_moco"]
SERIE_BLANCA = ["leucocitos", "neutrofilos_abs", "neutrofilos_pct", "linfocitos_abs", "linfocitos_pct",
                "monocitos_abs", "monocitos_pct", "eosinofilos_abs", "eosinofilos_pct",
                "basofilos_abs", "basofilos_pct"]
BHC = (["hemoglobina", "hematocrito", "eritrocitos", "vcm", "hcm", "chcm", "rdw"] + SERIE_BLANCA
       + ["plaquetas", "vpm"])  # 20 elementos


def P(nombre, area, elementos, sinonimos=(), fase=1):
    """Paquete de pedido. elementos: claves o tuplas (clave, serie)."""
    return {"nombre": nombre, "area": area, "elementos": list(elementos),
            "sinonimos": list(sinonimos), "fase": fase}


PAQUETES = {
    "bhc": P("Biometría hemática completa (BHC)", HEM, BHC, ["bh", "bhc", "biometría", "hemograma"]),
    "hb_hto": P("Hemoglobina y hematocrito", HEM, ["hemoglobina", "hematocrito"], ["hb hto"]),
    "leucocitos_diferencial": P("Leucocitos con diferencial", HEM, SERIE_BLANCA, ["diferencial"]),
    "reticulocitos": P("Reticulocitos", HEM, ["reticulocitos_pct", "reticulocitos_abs"]),
    "frotis": P("Frotis de sangre periférica", HEM,
                ["frotis_eritrocitos", "frotis_leucocitos", "frotis_plaquetas"]),
    "grupo_rh": P("Grupo sanguíneo y Rh", INM, ["grupo_sanguineo", "rh"], ["grupo y rh"]),
    "qs3": P("Química sanguínea de 3 (QS-3)", QUI, ["glucosa", "urea", "creatinina"], ["qs", "qs3", "química"]),
    "qs4": P("Química sanguínea de 4 (QS-4)", QUI, ["glucosa", "urea", "creatinina", "acido_urico"], ["qs4"]),
    "qs6": P("Química sanguínea de 6 (QS-6)", QUI,
             ["glucosa", "urea", "creatinina", "acido_urico", "colesterol_total", "trigliceridos"], ["qs6"]),
    "perfil_lipidos": P("Perfil de lípidos", QUI,
                        ["colesterol_total", "trigliceridos", "hdl", "ldl", "vldl", "no_hdl"], ["lípidos"]),
    "electrolitos_basicos": P("Electrolitos séricos básicos", QUI, ["sodio", "potasio", "cloro"], ["electrolitos"]),
    "electrolitos_extendidos": P("Electrolitos extendidos", QUI,
                                 ["sodio", "potasio", "cloro", "calcio", "magnesio", "fosforo",
                                  "bicarbonato", "brecha_anionica"]),
    "perfil_renal": P("Perfil renal", QUI, ["creatinina", "urea", "bun", "acido_urico", "tfge"], ["renal"]),
    "perfil_hepatico": P("Perfil hepático", QUI,
                         ["bilirrubina_total", "bilirrubina_directa", "bilirrubina_indirecta", "ast", "alt",
                          "fosfatasa_alcalina", "ggt", "proteinas_totales", "albumina", "globulinas"],
                         ["hepático", "pfh", "función hepática"]),
    "perfil_pancreatico": P("Perfil pancreático", QUI, ["amilasa", "lipasa"]),
    "marcadores_miocardicos": P("Marcadores de daño miocárdico", URG, ["troponina_i", "ck_total", "ck_mb"]),
    "troponina_seriada": P("Troponina I seriada (0/3/6 h)", URG,
                           [("troponina_i", "0 h"), ("troponina_i", "3 h"), ("troponina_i", "6 h")],
                           ["troponina seriada"]),
    "gasometria_arterial": P("Gasometría arterial", URG,
                             ["ph_art", "pco2_art", "po2_art", "hco3_art", "exceso_base_art", "sao2"],
                             ["gasometría", "gases arteriales"]),
    "tiempos_coagulacion": P("Tiempos de coagulación", HEM, ["inr", "tp", "ttpa"], ["coagulación", "tp ttpa"]),
    "perfil_tiroideo": P("Perfil tiroideo", QUI, ["tsh", "t4_libre", "t3_libre"], ["tiroides"]),
    "ego_completo": P("Examen general de orina (EGO completo)", URO,
                      EGO_FISICO + EGO_QUIMICO + EGO_SEDIMENTO, ["ego", "orina", "uroanálisis"]),
    "ego_fisico_quimico": P("EGO físico-químico (sin sedimento)", URO, EGO_FISICO + EGO_QUIMICO,
                            ["ego tira", "tira reactiva"]),
    "urocultivo": P("Urocultivo", MIC,
                    ["urocultivo_recuento", "urocultivo_microorganismo", "urocultivo_antibiograma"]),
    "hemocultivo": P("Hemocultivo (1 set)", MIC,
                     ["hemocultivo_resultado", "hemocultivo_microorganismo", "hemocultivo_antibiograma"]),
    "hemocultivos_x2": P("Hemocultivos ×2 sets", MIC,
                         [("hemocultivo_resultado", "Set 1"), ("hemocultivo_microorganismo", "Set 1"),
                          ("hemocultivo_antibiograma", "Set 1"), ("hemocultivo_resultado", "Set 2"),
                          ("hemocultivo_microorganismo", "Set 2"), ("hemocultivo_antibiograma", "Set 2")]),
    "coproparasitoscopico_seri": P("Coproparasitoscópico seriado (3 muestras)", MIC,
                                   [("coproparasitoscopico", "Muestra 1"), ("coproparasitoscopico", "Muestra 2"),
                                    ("coproparasitoscopico", "Muestra 3")], ["copro", "parasitoscópico"]),
    "panel_dengue": P("Panel Dengue", MIC, ["dengue_ns1", "dengue_igm", "dengue_igg"], ["dengue"]),
    "panel_hepatitis": P("Panel Hepatitis viral aguda", MIC, ["anti_vha_igm", "hbsag", "anti_vhc"],
                         ["hepatitis viral"]),
}

# Paquetes predefinidos de un clic (§2.6 v3): contenido en claves de paquete/analito.
PREDEFINIDOS = {
    "prequirurgico": ("Prequirúrgico", ["bhc", "qs3", "electrolitos_basicos", "tiempos_coagulacion", "grupo_rh", "ego_completo"]),
    "ingreso_urgencias": ("Ingreso a urgencias", ["bhc", "qs6", "electrolitos_extendidos", "ego_completo"]),
    "dolor_toracico": ("Dolor torácico", ["troponina_seriada", "bhc", "qs3", "electrolitos_basicos", "tiempos_coagulacion"]),
    "sepsis": ("Sepsis", ["bhc", "pcr", "procalcitonina", "lactato", "hemocultivos_x2", "qs3",
                          "electrolitos_basicos", "perfil_hepatico", "ego_completo", "urocultivo", "tiempos_coagulacion"]),
    "control_diabetes": ("Control de diabetes", ["glucosa", "hba1c", "perfil_lipidos", "perfil_renal",
                                                 "ego_completo", "albumina_creatinina_orina"]),
    "chequeo_general": ("Chequeo general preventivo", ["bhc", "glucosa", "hba1c", "perfil_lipidos",
                                                       "perfil_renal", "perfil_hepatico", "tsh", "ego_completo"]),
    "abdomen_agudo": ("Abdomen agudo quirúrgico", ["bhc", "pcr", "qs3", "electrolitos_basicos",
                                                   "tiempos_coagulacion", "grupo_rh", "ego_completo"]),
    "sangrado_tubo_digestivo": ("Sangrado de tubo digestivo", ["bhc", "grupo_rh", "pruebas_cruzadas",
                                                               "tiempos_coagulacion", "qs3",
                                                               "electrolitos_basicos", "perfil_hepatico"]),
}

SINTOMAS = ["Fiebre", "Dolor torácico", "Disnea", "Tos", "Dolor abdominal", "Vómito", "Diarrea",
            "Cefalea", "Convulsión", "Sangrado", "Edema", "Ictericia", "Palidez", "Fatiga",
            "Disuria", "Poliuria", "Pérdida de peso", "Mareo", "Confusión", "Dolor lumbar",
            "Exantema", "Dolor en hipocondrio derecho", "Alteración del estado de conciencia",
            "Oliguria", "Equimosis", "Rigidez de nuca", "Dolor retroocular", "Melena", "Hematemesis"]

# Mapa diagnóstico → sugeridos (§3.2 v3, solo Fase 1; nucleo/adicionales en claves
# de paquete o analito). prioridad: sugerencia editable por el médico.
def _regla(kw, nucleo, adicionales, prioridad="Rutina"):
    return {"kw": kw, "nucleo": nucleo, "adicionales": adicionales, "prioridad": prioridad}

REGLAS = [
    _regla(["dolor toracico", "dolor precordial", "infarto", "sca", "iam", "sindrome coronario"],
           ["dolor_toracico"], ["perfil_lipidos", "ck_total", "ck_mb", "gasometria_arterial", "dimero_d", "magnesio"], "Urgente"),
    _regla(["disnea", "insuficiencia cardiaca", "edema agudo pulmonar", "falla cardiaca"],
           ["nt_probnp", "troponina_i", "bhc", "qs3", "electrolitos_basicos"],
           ["gasometria_arterial", "perfil_hepatico", "tsh", "ego_completo", "dimero_d"], "Urgente"),
    _regla(["tromboembolia", "tep", "trombosis venosa", "tvp"],
           ["dimero_d", "gasometria_arterial", "troponina_i", "bhc", "tiempos_coagulacion"],
           ["nt_probnp", "creatinina", "perfil_hepatico"], "Urgente"),
    _regla(["sepsis", "choque septico", "infeccion grave", "fiebre sin foco"],
           ["sepsis"], ["gasometria_arterial", "fibrinogeno", "perfil_renal"], "Urgente"),
    _regla(["infeccion urinaria", "disuria", "pielonefritis", "cistitis"],
           ["ego_completo", "urocultivo", "bhc", "creatinina"], ["beta_hcg", "pcr", "glucosa"]),
    _regla(["neumonia", "infeccion respiratoria", "tos con fiebre"],
           ["bhc", "pcr", "procalcitonina", "gasometria_arterial", "qs3", "electrolitos_basicos"],
           ["hemocultivos_x2"], "Urgente"),
    _regla(["cetoacidosis", "hiperglucemia", "descompensacion diabetica", "hiperosmolar"],
           ["glucosa", "electrolitos_extendidos", "gasometria_arterial", "ego_completo", "bhc", "perfil_renal"],
           ["hba1c", "perfil_lipidos", "osmolaridad", "perfil_hepatico"], "Urgente"),
    _regla(["control de diabetes", "seguimiento metabolico", "diabetes control"],
           ["control_diabetes"], ["tsh", "bhc"]),
    _regla(["hipoglucemia", "alteracion del estado de conciencia", "coma"],
           ["glucosa", "electrolitos_extendidos", "perfil_renal", "perfil_hepatico", "gasometria_arterial", "bhc", "ego_completo"],
           ["tsh", "troponina_i"], "Urgente"),
    _regla(["convulsion", "evento vascular cerebral", "evc", "deficit neurologico", "ictus"],
           ["glucosa", "electrolitos_extendidos", "perfil_renal", "bhc", "tiempos_coagulacion", "fibrinogeno"],
           ["perfil_hepatico", "gasometria_arterial", "troponina_i", "ego_completo"], "Urgente"),
    _regla(["insuficiencia renal", "oliguria", "anuria", "lesion renal"],
           ["perfil_renal", "electrolitos_extendidos", "gasometria_arterial", "ego_completo", "bhc"],
           ["albumina_creatinina_orina", "ck_total", "perfil_hepatico"], "Urgente"),
    _regla(["sindrome nefrotico", "proteinuria", "edema generalizado"],
           ["ego_completo", "albumina", "proteinas_totales", "perfil_lipidos", "perfil_renal", "albumina_creatinina_orina"],
           ["hbsag", "anti_vhc"]),
    _regla(["ictericia", "hepatitis", "hepatopatia"],
           ["perfil_hepatico", "bhc", "tiempos_coagulacion", "panel_hepatitis"],
           ["amilasa", "lipasa", "glucosa", "ego_completo"]),
    _regla(["colecistitis", "colangitis", "hipocondrio derecho"],
           ["bhc", "perfil_hepatico", "pcr", "amilasa", "lipasa", "qs3", "electrolitos_basicos", "tiempos_coagulacion"],
           ["procalcitonina", "hemocultivos_x2", "grupo_rh", "ego_completo"], "Urgente"),
    _regla(["pancreatitis"],
           ["amilasa", "lipasa", "bhc", "perfil_hepatico", "qs3", "electrolitos_extendidos", "trigliceridos"],
           ["pcr", "lactato", "gasometria_arterial", "ego_completo", "beta_hcg"], "Urgente"),
    _regla(["apendicitis", "abdomen agudo"],
           ["abdomen_agudo"], ["lactato", "perfil_hepatico", "amilasa", "lipasa", "beta_hcg"], "Urgente"),
    _regla(["sangrado de tubo digestivo", "hematemesis", "melena", "hematoquezia", "cirrosis"],
           ["sangrado_tubo_digestivo"], ["fibrinogeno", "lactato", "gasometria_arterial"], "Urgente"),
    _regla(["anemia", "palidez", "sindrome anemico", "fatiga"],
           ["bhc", "reticulocitos", "frotis"],
           ["perfil_renal", "perfil_hepatico", "tsh", "grupo_rh"]),
    _regla(["sangrado activo", "hemorragia", "equimosis", "trombocitopenia"],
           ["bhc", "tiempos_coagulacion", "fibrinogeno", "grupo_rh"],
           ["perfil_hepatico", "perfil_renal", "frotis", "pruebas_cruzadas"], "Urgente"),
    _regla(["anticoagulacion", "control de inr", "warfarina"],
           ["inr", "bhc"], ["ttpa", "perfil_renal"]),
    _regla(["dengue", "fiebre con exantema", "dolor retroocular"],
           ["bhc", "panel_dengue"], ["ast", "alt", "albumina", "electrolitos_basicos", "ego_completo"], "Urgente"),
    _regla(["vomito", "diarrea", "deshidratacion", "gastroenteritis"],
           ["electrolitos_extendidos", "perfil_renal", "glucosa", "gasometria_arterial", "bhc"],
           ["ego_completo", "coproparasitoscopico_seri"], "Urgente"),
    _regla(["preeclampsia", "eclampsia", "hipertension gestacional"],
           ["bhc", "ego_completo", "perfil_renal", "perfil_hepatico", "ldh", "acido_urico", "albumina_creatinina_orina"],
           ["tiempos_coagulacion", "fibrinogeno", "grupo_rh"], "Urgente"),
    _regla(["hemorragia obstetrica", "embarazo ectopico", "aborto", "sangrado primer trimestre"],
           ["beta_hcg", "bhc", "grupo_rh", "tiempos_coagulacion", "pruebas_cruzadas"],
           ["fibrinogeno", "qs3", "electrolitos_basicos", "ego_completo"], "Urgente"),
    _regla(["crisis hipertensiva", "emergencia hipertensiva", "hipertension"],
           ["perfil_renal", "electrolitos_basicos", "ego_completo", "bhc", "glucosa"],
           ["troponina_i", "nt_probnp", "perfil_lipidos", "tsh"], "Urgente"),
    _regla(["trauma", "politraumatizado", "politrauma"],
           ["bhc", "grupo_rh", "pruebas_cruzadas", "gasometria_arterial", "lactato", "electrolitos_basicos",
            "perfil_renal", "tiempos_coagulacion", "fibrinogeno", "glucosa"],
           ["ck_total", "ego_completo", "beta_hcg"], "Urgente"),
    _regla(["intoxicacion", "sobredosis", "envenenamiento"],
           ["gasometria_arterial", "electrolitos_extendidos", "perfil_renal", "perfil_hepatico", "glucosa"],
           ["ck_total"], "Urgente"),
    _regla(["rabdomiolisis", "aplastamiento"],
           ["ck_total", "perfil_renal", "electrolitos_extendidos", "ego_completo"],
           ["gasometria_arterial", "perfil_hepatico", "troponina_i"], "Urgente"),
    _regla(["pie diabetico", "celulitis", "infeccion de piel", "tejidos blandos"],
           ["bhc", "glucosa", "pcr", "qs3", "electrolitos_basicos"],
           ["hba1c", "procalcitonina", "hemocultivo"], "Urgente"),
    _regla(["hipotiroidismo", "hipertiroidismo", "bocio", "tiroides"],
           ["perfil_tiroideo", "bhc", "glucosa"], ["perfil_lipidos"]),
    _regla(["dislipidemia", "riesgo cardiovascular", "colesterol alto"],
           ["perfil_lipidos", "glucosa", "perfil_renal", "perfil_hepatico"], ["hba1c", "tsh"]),
    _regla(["meningitis", "rigidez de nuca", "cefalea con fiebre"],
           ["bhc", "pcr", "procalcitonina", "glucosa", "electrolitos_basicos", "tiempos_coagulacion", "hemocultivos_x2"],
           [], "Urgente"),
    _regla(["preoperatorio", "prequirurgico", "ingreso quirurgico"],
           ["prequirurgico"], ["perfil_hepatico", "beta_hcg"]),
    _regla(["chequeo general", "chequeo", "sin sintomas", "revision general"],
           ["chequeo_general"], []),
    _regla(["fiebre"],
           ["bhc", "pcr", "ego_completo"], ["hemocultivos_x2", "panel_dengue", "procalcitonina"], "Urgente"),
]

# Analitos calculados: fórmula sobre valores de la misma orden (§4.7 v3).
# Cada función recibe dict clave->valor y devuelve float o None si no aplica.
FORMULAS = {
    "bun": lambda v: v["urea"] / 2.1428,
    "bilirrubina_indirecta": lambda v: max(0.0, v["bilirrubina_total"] - v["bilirrubina_directa"]),
    "globulinas": lambda v: v["proteinas_totales"] - v["albumina"],
    "vldl": lambda v: v["trigliceridos"] / 5 if v["trigliceridos"] <= 400 else None,
    "ldl": lambda v: (v["colesterol_total"] - v["hdl"] - v["trigliceridos"] / 5
                      if v["trigliceridos"] <= 400 else None),
    "no_hdl": lambda v: v["colesterol_total"] - v["hdl"],
    "brecha_anionica": lambda v: v["sodio"] - (v["cloro"] + v["bicarbonato"]),
    "osmolaridad": lambda v: 2 * v["sodio"] + v["glucosa"] / 18 + v["bun"] / 2.8,
}
# tfge y saturación de transferrina (Fase 2) se calculan en logic (necesitan edad/sexo).
