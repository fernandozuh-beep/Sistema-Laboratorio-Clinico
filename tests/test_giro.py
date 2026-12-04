"""Pruebas del giro a hospital (Fase 1): folio diario, cascada No calculada,
entrega, correcciones, cancelación, filtros y migración de prioridades."""
import re

from conftest import buscar, orden_demo

BASE = {"expediente": "EXP-GIRO-1", "nombre": "Paciente Giro", "sexo": "F",
        "fecha_nac": "1995-06-01", "solicitante": "Dra. López",
        "diagnostico": "Chequeo general", "prioridad": "Rutina"}


def crear(client, headers, **kw):
    r = client.post("/api/ordenes", json={**BASE, **kw}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def linea(o, clave):
    return next(l for l in o["lineas"] if l["clave"] == clave)


def num_folio(o):
    return int(o["folio"].split("-")[1])


def test_folio_formato_y_monotonia(client, recepcion):
    a = crear(client, recepcion, analisis=["hba1c"])
    b = crear(client, recepcion, analisis=["hba1c"])
    assert re.fullmatch(r"\d{8}-\d{5}", a["folio"])
    assert num_folio(b) == num_folio(a) + 1  # mismo paciente, mismo día: folio nuevo


def test_folio_quemado_al_cancelar(client, recepcion, admin):
    a = crear(client, recepcion, analisis=["hba1c"])
    r = client.post(f"/api/ordenes/{a['id']}/cancelar",
                    json={"motivo": "Orden duplicada"}, headers=recepcion)
    assert r.status_code == 200 and r.json()["estado"] == "Cancelada"
    b = crear(client, recepcion, analisis=["hba1c"])
    assert num_folio(b) == num_folio(a) + 1  # el folio cancelado no se reutiliza
    # La cancelada no aparece en la vista principal pero sí en búsqueda
    principal = client.get("/api/ordenes", headers=admin).json()["ordenes"]
    assert a["folio"] not in [o["folio"] for o in principal]
    assert a["folio"] in [o["folio"] for o in buscar(client, admin, a["folio"])]


def test_cancelacion_matriz_de_permisos(client, recepcion, quimico, medico):
    o = crear(client, recepcion, analisis=["qs3"])
    items = [{"id": o["lineas"][0]["id"], "valor": 95}]
    client.put(f"/api/ordenes/{o['id']}/resultados", json={"lineas": items}, headers=quimico)
    # En proceso: recepción y médico no cancelan; el químico sí
    assert client.post(f"/api/ordenes/{o['id']}/cancelar",
                       json={"motivo": "Error de captura"}, headers=recepcion).status_code == 403
    assert client.post(f"/api/ordenes/{o['id']}/cancelar",
                       json={"motivo": "Error de captura"}, headers=medico).status_code == 403
    assert client.post(f"/api/ordenes/{o['id']}/cancelar",
                       json={"motivo": "Muestra rechazada"}, headers=quimico).status_code == 200
    # Cancelada ya no se modifica
    assert client.put(f"/api/ordenes/{o['id']}/resultados",
                      json={"lineas": items}, headers=quimico).status_code == 409


def test_no_calculada_por_tg_alto_y_por_no_realizada(client, recepcion, quimico):
    o = crear(client, recepcion, analisis=["perfil_lipidos"])
    vals = {"colesterol_total": 210, "trigliceridos": 450, "hdl": 50}
    items = [{"id": linea(o, c)["id"], "valor": v} for c, v in vals.items()]
    r = client.put(f"/api/ordenes/{o['id']}/resultados", json={"lineas": items}, headers=quimico)
    o = r.json()
    assert linea(o, "ldl")["estado"] == "No calculada"      # TG > 400
    assert linea(o, "vldl")["estado"] == "No calculada"
    assert linea(o, "no_hdl")["valor"] == 160               # 210 − 50
    assert o["estado"] == "Hecha"
    # LDL directo capturable cuando TG > 400
    r = client.put(f"/api/ordenes/{o['id']}/resultados", headers=quimico,
                   json={"lineas": [{"id": linea(o, "ldl")["id"], "valor": 130}]})
    assert linea(r.json(), "ldl")["valor"] == 130

    o2 = crear(client, recepcion, analisis=["perfil_hepatico"])
    r = client.post(f"/api/ordenes/{o2['id']}/lineas/{linea(o2, 'bilirrubina_total')['id']}/no-realizada",
                    json={"motivo": "Hemolizada"}, headers=quimico)
    assert linea(r.json(), "bilirrubina_indirecta")["estado"] == "No calculada"
    # «Otro» sin texto se rechaza
    r = client.post(f"/api/ordenes/{o2['id']}/lineas/{linea(o2, 'ast')['id']}/no-realizada",
                    json={"motivo": "Otro"}, headers=quimico)
    assert r.status_code == 422


def test_entrega_con_todo_no_realizado(client, recepcion, quimico):
    o = crear(client, recepcion, analisis=["hba1c"])
    lid = o["lineas"][0]["id"]
    client.post(f"/api/ordenes/{o['id']}/lineas/{lid}/no-realizada",
                json={"motivo": "Muestra insuficiente"}, headers=quimico)
    r = client.post(f"/api/ordenes/{o['id']}/entregar", headers=quimico)
    assert r.status_code == 200 and r.json()["estado"] == "Entregada"
    r = client.get(f"/api/ordenes/{o['id']}/pdf", headers=quimico)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"


def test_correccion_referencia_y_solicitante_fijo(client, recepcion, quimico, medico, admin):
    o = crear(client, recepcion, analisis=["qs3"])
    items = [{"id": l["id"], "valor": v} for l, v in zip(o["lineas"], [95, 30, 1.0])]
    client.put(f"/api/ordenes/{o['id']}/resultados", json={"lineas": items}, headers=quimico)
    client.post(f"/api/ordenes/{o['id']}/entregar", headers=quimico)
    # Recepción y químico no crean correcciones
    cuerpo = {"motivo": "Glucosa transcrita mal", "analisis": ["glucosa"]}
    assert client.post(f"/api/ordenes/{o['id']}/correccion", json=cuerpo,
                       headers=recepcion).status_code == 403
    assert client.post(f"/api/ordenes/{o['id']}/correccion", json=cuerpo,
                       headers=quimico).status_code == 403
    r = client.post(f"/api/ordenes/{o['id']}/correccion", json=cuerpo, headers=medico)
    assert r.status_code == 201
    c = r.json()
    assert c["orden_original"] == o["folio"] and c["folio"] != o["folio"]
    assert c["solicitante"] == o["solicitante"] and c["prioridad"] == "Urgente"
    assert len(c["lineas"]) == 1
    # Buscable por el folio original
    folios = [x["folio"] for x in buscar(client, admin, o["folio"])]
    assert o["folio"] in folios and c["folio"] in folios
    # Solo el administrador reasigna el solicitante de la corrección
    assert client.put(f"/api/ordenes/{c['id']}/solicitante", headers=medico,
                      json={"solicitante": "Dr. Otro", "motivo": "No disponible"}).status_code == 403
    r = client.put(f"/api/ordenes/{c['id']}/solicitante", headers=admin,
                   json={"solicitante": "Dr. Otro", "motivo": "Médico original no disponible"})
    assert r.status_code == 200 and r.json()["solicitante"] == "Dr. Otro"


def test_vista_principal_oculta_entregadas_busqueda_las_encuentra(client, admin):
    principal = client.get("/api/ordenes", headers=admin).json()["ordenes"]
    assert all(o["estado"] not in ("Entregada", "Cancelada") for o in principal)
    entregada = orden_demo(client, admin, "Guadalupe Ortega", "Perfil de lípidos", "Entregada")
    assert entregada["folio"] not in [o["folio"] for o in principal]
    assert entregada["folio"] in [o["folio"] for o in buscar(client, admin, "Guadalupe")]
    # Filtro hechas incluye entregadas
    hechas = client.get("/api/ordenes", params={"hechas": "hechas"}, headers=admin).json()["ordenes"]
    assert entregada["folio"] in [o["folio"] for o in hechas]


def test_sugerencias_endpoint(client, medico):
    r = client.post("/api/sugerencias", headers=medico, json={
        "diagnostico": "Dolor torácico, sospecha de infarto", "sintomas": [],
        "sexo": "M", "fecha_nac": "1960-01-01"})
    assert "dolor_toracico" in r.json()["nucleo"]
    r = client.post("/api/sugerencias", headers=medico, json={
        "diagnostico": "infección urinaria, disuria", "sintomas": [], "sexo": "F", "fecha_nac": "1995-01-01"})
    assert "beta_hcg" in r.json()["nucleo"] + r.json()["adicionales"]


def test_migracion_critica_a_urgente_y_folio_retroactivo(client, admin):
    """Una orden del modelo anterior (prioridad 1 Crítica, folio OC-) se migra."""
    import main
    import models as m
    db = m.SessionLocal()
    p = db.query(m.Paciente).filter_by(expediente="EXP-0001").first()
    vieja = m.Orden(paciente_id=p.id, folio="OC-VIEJA-00001", tipo_analisis="Troponina I",
                    estado="Procesando", prioridad=1, solicitante="Dra. López",
                    resultados={"Troponina I": 0.9})
    db.add(vieja)
    db.commit()
    oid = vieja.id
    db.close()
    main.migrar()
    o = next(x for x in buscar(client, admin, "OC-VIEJA-00001") if x["id"] == oid)
    assert o["prioridad"] == "Urgente"                 # Crítica → Urgente
    assert re.fullmatch(r"\d{8}-\d{5}", o["folio"])    # folio retroactivo
    assert o["folio_anterior"] == "OC-VIEJA-00001"
    assert linea(o, "troponina_i")["flag"] == "crítico"
    assert o["estado"] == "Hecha"
