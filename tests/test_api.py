"""Pruebas de la API: autenticación, roles, flujo por líneas, acuse y
exportaciones. Corren contra la semilla demo en una base temporal."""
import re

from conftest import orden_demo, orden_por_folio

NUEVA = {"expediente": "EXP-PRUEBA-1", "nombre": "Paciente De Prueba", "sexo": "M",
         "fecha_nac": "1990-05-01", "solicitante": "Dr. Prueba",
         "diagnostico": "Chequeo general", "prioridad": "Rutina", "analisis": ["qs3"]}


def linea(o, clave):
    return next(l for l in o["lineas"] if l["clave"] == clave)


def test_login_clave_incorrecta(client):
    r = client.post("/api/auth/login", data={"username": "admin", "password": "no-es-esta"})
    assert r.status_code == 401


def test_sin_token_no_hay_acceso(client):
    assert client.get("/api/ordenes").status_code == 401
    assert client.get("/api/stats").status_code == 401


def test_lista_de_ordenes(client, admin):
    r = client.get("/api/ordenes", headers=admin)
    assert r.status_code == 200
    d = r.json()
    assert d["total"] >= 8 and "pendientes_anteriores" in d
    o = orden_demo(client, admin, "Carlos Hernández", "Troponina I seriada (0/3/6 h)")
    assert linea(o, "troponina_i")["flag"] == "crítico"
    assert o["estado"] == "En proceso" and o["prioridad"] == "Urgente"
    assert "acuses" in o
    assert re.fullmatch(r"\d{8}-\d{5}", o["folio"])  # DDMMAAAA-NNNNN


def test_stats(client, admin):
    r = client.get("/api/stats", headers=admin)
    assert r.status_code == 200 and r.json()["total"] >= 16
    assert r.json()["criticas"] >= 2
    # Tarjeta «Hoy»: órdenes con folio de hoy (la semilla crea varias hoy)
    assert r.json()["hoy"] >= 1


def test_crear_orden_segun_rol(client, recepcion, quimico):
    r = client.post("/api/ordenes", json=NUEVA, headers=recepcion)
    assert r.status_code == 201 and re.fullmatch(r"\d{8}-\d{5}", r.json()["folio"])
    assert r.json()["estado"] == "Pendiente" and r.json()["progreso"] == [0, 3]
    r = client.post("/api/ordenes", json=NUEVA, headers=quimico)
    assert r.status_code == 403  # el químico no crea órdenes


def test_flujo_por_lineas_y_entrega(client, recepcion, quimico):
    o = client.post("/api/ordenes", json=NUEVA, headers=recepcion).json()
    oid = o["id"]
    # Entregar antes de resolver todo: 422
    assert client.post(f"/api/ordenes/{oid}/entregar", headers=quimico).status_code == 422
    # Recepción no entrega
    assert client.post(f"/api/ordenes/{oid}/entregar", headers=recepcion).status_code == 403
    items = [{"id": l["id"], "valor": v} for l, v in
             zip(o["lineas"], [95, 30, 1.0])]
    r = client.put(f"/api/ordenes/{oid}/resultados", json={"lineas": items[:1]}, headers=quimico)
    assert r.json()["estado"] == "En proceso" and r.json()["progreso"] == [1, 3]
    r = client.put(f"/api/ordenes/{oid}/resultados", json={"lineas": items[1:]}, headers=quimico)
    assert r.json()["estado"] == "Hecha"
    r = client.post(f"/api/ordenes/{oid}/entregar", headers=quimico)
    assert r.status_code == 200 and r.json()["estado"] == "Entregada"
    # Entregada queda bloqueada
    assert client.put(f"/api/ordenes/{oid}/resultados",
                      json={"lineas": items[:1]}, headers=quimico).status_code == 409
    assert client.put(f"/api/ordenes/{oid}", json=NUEVA, headers=recepcion).status_code == 409


def test_captura_solo_quimico_o_admin(client, recepcion, admin):
    o = orden_demo(client, admin, "José Luis Morales", "Química sanguínea de 3 (QS-3)", "Hecha")
    r = client.put(f"/api/ordenes/{o['id']}/resultados", headers=recepcion,
                   json={"lineas": [{"id": o["lineas"][0]["id"], "valor": 100}]})
    assert r.status_code == 403


def test_acuse_de_alerta_critica(client, admin, medico, recepcion):
    o = orden_demo(client, admin, "Carlos Hernández", "Troponina I seriada (0/3/6 h)")
    url = f"/api/ordenes/{o['id']}/acuse"
    r = client.post(url, json={"parametro": "Troponina I"}, headers=recepcion)
    assert r.status_code == 403                     # recepción no acusa
    r = client.post(url, json={"parametro": "Troponina I"}, headers=medico)
    assert r.status_code == 200 and r.json()["ok"] is True
    r = client.post(url, json={"parametro": "Troponina I"}, headers=admin)
    assert r.status_code == 200 and r.json().get("repetido") is True   # idempotente
    o = orden_por_folio(client, admin, o["folio"])
    assert "Troponina I" in o["acuses"] and o["acuses"]["Troponina I"]["por"]


def test_acuse_rechazos(client, admin):
    o = orden_demo(client, admin, "José Luis Morales", "Biometría hemática", "Hecha")
    r = client.post(f"/api/ordenes/{o['id']}/acuse", json={"parametro": "Plaquetas"}, headers=admin)
    assert r.status_code == 422                     # Plaquetas no está en crítico
    o = orden_demo(client, admin, "Guadalupe Ortega", "Perfil de lípidos", "Entregada")
    r = client.post(f"/api/ordenes/{o['id']}/acuse", json={"parametro": "Colesterol total"}, headers=admin)
    assert r.status_code == 422                     # la orden ya fue entregada


def test_pdf_y_fhir(client, admin):
    o = orden_demo(client, admin, "Carlos Hernández", "Troponina I seriada (0/3/6 h)")
    r = client.get(f"/api/ordenes/{o['id']}/pdf", headers=admin)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content[:4] == b"%PDF"
    r = client.get(f"/api/ordenes/{o['id']}/fhir", headers=admin)
    assert r.status_code == 200 and "resourceType" in r.json()


def test_historial(client, admin):
    o = orden_demo(client, admin, "José Luis Morales", "Biometría hemática", "Hecha")
    r = client.get(f"/api/ordenes/{o['id']}/historial", headers=admin)
    assert r.status_code == 200
    assert "Hemoglobina" in r.json()["series"]
    assert len(r.json()["series"]["Hemoglobina"]) >= 4  # 3 históricas + actual


def test_eliminar_solo_admin(client, recepcion, medico, admin):
    oid = client.post("/api/ordenes", json=NUEVA, headers=recepcion).json()["id"]
    assert client.delete(f"/api/ordenes/{oid}", headers=medico).status_code == 403
    assert client.delete(f"/api/ordenes/{oid}", headers=admin).status_code == 200


def test_usuarios_solo_admin(client, medico, admin):
    assert client.get("/api/usuarios", headers=medico).status_code == 403
    assert client.get("/api/usuarios", headers=admin).status_code == 200


def test_bloqueo_tras_cinco_intentos(client, admin):
    r = client.post("/api/usuarios", headers=admin, json={
        "username": "prueba.bloqueo", "nombre": "Usuario Para Bloqueo",
        "rol": "recepcion", "password": "ClaveSegura1"})
    assert r.status_code == 201
    for _ in range(5):
        r = client.post("/api/auth/login", data={"username": "prueba.bloqueo", "password": "incorrecta"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", data={"username": "prueba.bloqueo", "password": "ClaveSegura1"})
    assert r.status_code == 429                     # bloqueada aunque la clave sea correcta
