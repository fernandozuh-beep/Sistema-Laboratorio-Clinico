"""Pruebas de la sección Registro (lista/resumen para todos los roles,
gráficas y exportar solo administrador) y de la bitácora por periodo
con motivos visibles (pendiente #10 del diseño)."""
import logic
from conftest import buscar


def _crear(client, headers, paciente="Paciente Registro"):
    import uuid
    r = client.post("/api/ordenes", headers=headers, json={
        "expediente": "EXP-REG-" + uuid.uuid4().hex[:8], "nombre": paciente, "sexo": "F",
        "fecha_nac": "1990-01-01", "solicitante": "Dra. López · Urgencias",
        "diagnostico": "Control de registro", "prioridad": "Urgente",
        "analisis": ["bhc", "qs6"]})
    assert r.status_code == 201, r.text
    return r.json()


def test_registro_periodos_y_grupos(client, admin):
    for periodo in ("dia", "semana", "mes", "ano"):
        r = client.get("/api/registro", params={"periodo": periodo}, headers=admin)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["periodo"] == periodo and d["etiqueta"]
        # Los subtotales de grupo cuadran con el resumen del periodo
        assert sum(g["ordenes"] for g in d["grupos"]) == d["resumen"]["ordenes"]
        assert sum(g["estudios"] for g in d["grupos"]) == d["resumen"]["estudios"]
    assert client.get("/api/registro", params={"periodo": "trimestre"},
                      headers=admin).status_code == 422
    assert client.get("/api/registro").status_code == 401


def test_registro_hoy_incluye_orden_nueva(client, recepcion, medico):
    o = _crear(client, recepcion)
    hoy = logic.hoy_local().isoformat()
    d = client.get("/api/registro", params={"periodo": "dia", "fecha": hoy},
                   headers=medico).json()
    filas = [f for g in d["grupos"] for f in (g["filas"] or [])]
    fila = next(f for f in filas if f["folio"] == o["folio"])
    assert fila["medico"] == "Dra. López" and fila["servicio"] == "Urgencias"
    assert len(fila["analisis"]) == 2  # BHC y QS-6 cuentan como 2 estudios
    # Un día sin órdenes devuelve resumen en cero, sin grupos
    d = client.get("/api/registro", params={"periodo": "dia", "fecha": "2020-01-01"},
                   headers=medico).json()
    assert d["resumen"]["ordenes"] == 0 and d["grupos"] == []


def test_registro_filtros(client, admin, recepcion):
    o = _crear(client, recepcion, paciente="Paciente Filtro Registro")
    d = client.get("/api/registro", params={"periodo": "dia", "q": "filtro registro"},
                   headers=admin).json()
    assert d["resumen"]["ordenes"] == 1
    d = client.get("/api/registro", params={"periodo": "dia", "estado": "Entregada",
                                            "q": o["folio"]}, headers=admin).json()
    assert d["resumen"]["ordenes"] == 0  # la nueva está Pendiente
    d = client.get("/api/registro", params={"periodo": "dia", "prioridad": "Urgente",
                                            "medico": "Dra. López", "q": o["folio"]},
                   headers=admin).json()
    assert d["resumen"]["ordenes"] == 1


def test_stats_y_exportar_solo_admin(client, admin, medico, quimico, recepcion):
    for headers in (medico, quimico, recepcion):
        assert client.get("/api/registro/stats", headers=headers).status_code == 403
        assert client.get("/api/registro/exportar", headers=headers).status_code == 403
        # La lista/resumen sí la ven todos los roles (vista A)
        assert client.get("/api/registro", headers=headers).status_code == 200
    r = client.get("/api/registro/stats", params={"periodo": "semana"}, headers=admin)
    assert r.status_code == 200
    d = r.json()
    assert len(d["barras"]) == 7 and d["barras_titulo"] == "Órdenes por día"
    assert sum(b["total"] for b in d["barras"]) == \
        client.get("/api/registro", params={"periodo": "semana"},
                   headers=admin).json()["resumen"]["ordenes"]
    # Cada barra se segmenta por estado: el desglose suma el total de la barra
    # y, acumulado en el periodo, cuadra con la dona «Por estado»
    for b in d["barras"]:
        assert set(b["estados"]) == set(logic.ESTADOS)
        assert sum(b["estados"].values()) == b["total"]
    por_estado = {e["estado"]: e["ordenes"] for e in d["por_estado"]}
    for estado in logic.ESTADOS:
        assert sum(b["estados"][estado] for b in d["barras"]) == \
            por_estado.get(estado, 0)
    r = client.get("/api/registro/exportar", params={"periodo": "ano"}, headers=admin)
    assert r.status_code == 200
    assert r.text.startswith("\ufeffFolio,Fecha,Hora,Paciente")
    assert "Médico solicitante" in r.text.splitlines()[0]
    assert "attachment" in r.headers["content-disposition"]


def test_bitacora_solo_admin_y_motivos_visibles(client, admin, medico, recepcion, quimico):
    assert client.get("/api/auditoria", headers=medico).status_code == 403
    assert client.get("/api/auditoria").status_code == 401
    # Cancelación con motivo: debe verse en la bitácora (pendiente #10)
    o = _crear(client, recepcion, paciente="Paciente Bitacora")
    r = client.post(f"/api/ordenes/{o['id']}/cancelar", headers=recepcion,
                    json={"motivo": "Orden duplicada de prueba"})
    assert r.status_code == 200, r.text
    d = client.get("/api/auditoria", params={"periodo": "dia", "q": o["folio"]},
                   headers=admin).json()
    filas = [f for g in d["grupos"] for f in (g["filas"] or [])]
    cancel = next(f for f in filas if f["accion"] == "Orden cancelada")
    assert "Orden duplicada de prueba" in cancel["detalle"]
    creada = next(f for f in filas if f["accion"] == "Orden creada")
    assert "Dra. López" in creada["detalle"]
    assert d["resumen"]["cancelaciones"] == 1 and d["resumen"]["creadas"] == 1
    # Filtro por acción y por usuario
    d = client.get("/api/auditoria", params={"periodo": "dia", "accion": "Orden cancelada",
                                             "usuario": "recepcion"}, headers=admin).json()
    filas = [f for g in d["grupos"] for f in (g["filas"] or [])]
    assert filas and all(f["accion"] == "Orden cancelada" and f["usuario"] == "recepcion"
                         for f in filas)
    assert any(a["accion"] == "Orden cancelada" for a in d["filtros"]["acciones"])


def test_bitacora_no_realizada_motivo_otro(client, admin, recepcion, quimico):
    o = _crear(client, recepcion, paciente="Paciente No Realizada")
    linea = o["lineas"][0]
    r = client.post(f"/api/ordenes/{o['id']}/lineas/{linea['id']}/no-realizada",
                    headers=quimico,
                    json={"motivo": "Otro", "motivo_texto": "Tubo roto en traslado"})
    assert r.status_code == 200, r.text
    d = client.get("/api/auditoria", params={"periodo": "dia", "q": "tubo roto"},
                   headers=admin).json()
    filas = [f for g in d["grupos"] for f in (g["filas"] or [])]
    assert any(f["accion"] == "Análisis no realizado" and "Tubo roto en traslado" in f["detalle"]
               for f in filas)
