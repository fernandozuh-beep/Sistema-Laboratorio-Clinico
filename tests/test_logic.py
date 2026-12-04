"""Pruebas de la lógica pura: rangos por sexo/edad, banderas, estados
calculados, deduplicación, sugerencias y plausibilidad (giro a hospital)."""
import logic

ADULTO = 40 * 365
NINO = 5 * 365


def bandera(clave, valor, sexo="M", dias=ADULTO):
    fila, _ = logic.rango_para(clave, sexo, dias)
    return logic.bandera(clave, valor, fila)


def test_valores_criticos():
    assert bandera("potasio", 7.8) == "crítico"
    assert bandera("potasio", 2.0) == "crítico"
    assert bandera("glucosa", 30) == "crítico"
    assert bandera("glucosa", 620) == "crítico"
    assert bandera("hemoglobina", 6.4) == "crítico"
    assert bandera("troponina_i", 0.85) == "crítico"


def test_fuera_de_rango_sin_ser_critico():
    assert bandera("potasio", 5.8) == "alto"
    assert bandera("potasio", 3.0) == "bajo"
    assert bandera("glucosa", 130) == "alto"
    assert bandera("potasio", 4.4) == "normal"
    assert bandera("glucosa", 95) == "normal"


def test_rangos_por_sexo():
    # Hemoglobina 12.5: baja en hombre (13.2–16.6), normal en mujer (11.6–15.0)
    assert bandera("hemoglobina", 12.5, sexo="M") == "bajo"
    assert bandera("hemoglobina", 12.5, sexo="F") == "normal"
    fila_m, _ = logic.rango_para("hemoglobina", "M", ADULTO)
    assert (fila_m["ref_min"], fila_m["ref_max"]) == (13.2, 16.6)


def test_rangos_por_edad():
    # Leucocitos 12.0 en niño de 5 años es normal; en adulto es alto
    assert bandera("leucocitos", 12.0, dias=NINO) == "normal"
    assert bandera("leucocitos", 12.0, dias=ADULTO) == "alto"


def test_sin_sexo_ni_edad_referencia_no_individualizada():
    fila, individualizada = logic.rango_para("hemoglobina", None, None)
    assert fila is not None and individualizada is False


def test_glucosa_segun_tipo_de_muestra():
    fila, _ = logic.rango_para("glucosa", "M", ADULTO)
    assert logic.bandera("glucosa", 150, fila, "ayuno") == "alto"
    assert logic.bandera("glucosa", 150, fila, "casual") == "normal"
    assert logic.bandera("glucosa", 210, fila, "casual") == "alto"


def test_expandir_deduplica_y_conserva_series():
    items = logic.expandir(["qs6", "perfil_lipidos"])
    claves = [c for c, _, _ in items]
    assert claves.count("colesterol_total") == 1 and claves.count("trigliceridos") == 1
    assert "ldl" in claves and "no_hdl" in claves
    serie = logic.expandir(["troponina_seriada"])
    assert [s for _, s, _ in serie] == ["0 h", "3 h", "6 h"]
    assert len(logic.expandir(["ego_completo"])) == 23
    assert len(logic.expandir(["bhc"])) == 20


def test_sugerencias_por_diagnostico():
    s = logic.sugerencias("Dolor torácico, sospecha de infarto", [], "M", ADULTO)
    assert "dolor_toracico" in s["nucleo"] and s["prioridad"] == "Urgente"
    s = logic.sugerencias("control de diabetes", [], "F", ADULTO)
    assert "control_diabetes" in s["nucleo"] and s["prioridad"] == "Rutina"


def test_sugerencia_beta_hcg_condicional():
    s = logic.sugerencias("infección urinaria, disuria", [], "F", 30 * 365)
    assert "beta_hcg" in s["nucleo"] + s["adicionales"]
    s = logic.sugerencias("infección urinaria, disuria", [], "M", 30 * 365)
    assert "beta_hcg" not in s["nucleo"] + s["adicionales"]
    s = logic.sugerencias("infección urinaria, disuria", [], "F", 70 * 365)
    assert "beta_hcg" not in s["nucleo"] + s["adicionales"]


def test_plausibilidad():
    assert logic.plausibilidad("glucosa", -5) == "valor_negativo"
    assert logic.plausibilidad("exceso_base_art", -8) is None  # negativo válido
    assert logic.plausibilidad("sodio", 40) == "implausible"
    assert logic.plausibilidad("sodio", 140) is None


def test_tfge_ckd_epi():
    v = logic.tfge(1.0, "M", ADULTO)
    assert v is not None and 80 < v < 110
    assert logic.tfge(0.5, "F", NINO) is None  # pediatría: otra fórmula
