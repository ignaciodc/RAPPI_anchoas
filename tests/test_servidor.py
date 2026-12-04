import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path

from delta_x import Config, DriverSimulado, RobotDeltaX
from delta_x.ajustes import AlmacenAjustes
from delta_x.servidor import crear_app, esperar_ciclo


def crear(token=None, driver=None):
    tmp = tempfile.TemporaryDirectory()
    cfg = replace(
        Config(archivo_pos_ini=Path(tmp.name) / "pos_ini.json", archivo_ajustes=Path(tmp.name) / "ajustes.json"),
        espera_tras_succionar_s=0.0,
        espera_soplo_s=0.0,
    )
    driver = driver or DriverSimulado(verboso=False)
    robot = RobotDeltaX(driver, cfg)
    app = crear_app(robot, token)
    return tmp, driver, robot, app


class TestServidor(unittest.TestCase):
    def setUp(self):
        self.tmp, self.sim, self.robot, self.app = crear()
        self.addCleanup(self.tmp.cleanup)
        self.c = self.app.test_client()

    # ----- información -----------------------------------------------------------------
    def test_salud_y_configuracion(self):
        self.assertTrue(self.c.get("/api/salud").get_json()["ok"])
        cfg = self.c.get("/api/configuracion").get_json()
        self.assertEqual(cfg["limites"]["z"], [-800, -728])
        self.assertIn("recoger", cfg["ciclo"])

    def test_estado_no_habla_con_el_robot(self):
        e = self.c.get("/api/estado").get_json()
        self.assertFalse(e["parado"])
        self.assertEqual(e["pos_ini"], {"x": 0.0, "y": 0.0, "z": -768.0})
        self.assertEqual(e["ciclo"]["estado"], "inactivo")
        self.assertEqual(self.sim.comandos, [])

    def test_posicion_g93(self):
        self.c.post("/api/mover", json={"x": 10, "y": 20, "z": -750})
        p = self.c.get("/api/posicion").get_json()["posicion"]
        self.assertEqual((p["x"], p["y"], p["z"]), (10.0, 20.0, -750.0))

    # ----- órdenes manuales ------------------------------------------------------------
    def test_mover(self):
        r = self.c.post("/api/mover", json={"x": 40, "y": -20})
        self.assertEqual(r.status_code, 200)
        self.assertIn("G1 X40.00 Y-20.00 Z-768.00 F50", self.sim.comandos)

    def test_mover_fuera_de_rango_no_envia_nada(self):
        r = self.c.post("/api/mover", json={"x": 500, "y": 0})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.get_json()["codigo"], "fuera_de_rango")
        self.assertEqual(self.sim.comandos, [])

    def test_datos_invalidos(self):
        for cuerpo in ({"x": "a", "y": 0}, {"y": 0}, {"x": 1, "y": True}, {"x": float("nan"), "y": 0}):
            r = self.c.post("/api/mover", json=cuerpo)
            self.assertEqual(r.status_code, 400, cuerpo)
        self.assertEqual(self.c.post("/api/mover", data="no es json").status_code, 400)
        self.assertEqual(self.sim.comandos, [])

    def test_succionar_y_soltar(self):
        self.assertTrue(self.c.post("/api/succionar").get_json()["succionando"])
        self.assertIn("M03 D7", self.sim.comandos)
        self.assertFalse(self.c.post("/api/soltar").get_json()["succionando"])
        self.assertIn("M05 D7", self.sim.comandos)

    def test_pos_ini_ver_fijar_ir(self):
        r = self.c.put("/api/pos_ini", json={"x": 5, "y": 6, "z": -760})
        self.assertEqual(r.get_json()["pos_ini"], {"x": 5.0, "y": 6.0, "z": -760.0})
        self.assertEqual(self.c.get("/api/pos_ini").get_json()["pos_ini"]["x"], 5.0)
        self.c.post("/api/pos_ini/ir")
        self.assertIn("G1 X5.00 Y6.00 Z-760.00 F50", self.sim.comandos)

    def test_pos_ini_fuera_de_rango(self):
        r = self.c.put("/api/pos_ini", json={"x": 0, "y": 0, "z": 0})
        self.assertEqual(r.status_code, 422)

    def test_homing(self):
        self.c.post("/api/homing")
        self.assertIn("G28", self.sim.comandos)

    # ----- parar y rearmar -------------------------------------------------------------
    def test_parar_bloquea_ordenes_y_rearmar_las_permite(self):
        self.assertTrue(self.c.post("/api/parar").get_json()["parado"])
        self.assertEqual(self.sim.urgentes[0], "Emergency:Stop")
        r = self.c.post("/api/mover", json={"x": 1, "y": 1})
        self.assertEqual((r.status_code, r.get_json()["codigo"]), (409, "parado"))
        self.c.post("/api/rearmar")
        self.assertEqual(self.sim.reconexiones, 1)
        self.assertEqual(self.c.post("/api/mover", json={"x": 1, "y": 1}).status_code, 200)

    def test_ruta_inexistente_y_metodo(self):
        self.assertEqual(self.c.get("/api/nada").get_json()["codigo"], "no_encontrada")
        self.assertEqual(self.c.get("/api/mover").status_code, 405)

    # ----- ciclo -----------------------------------------------------------------------
    CICLO = {
        "recoger": {"x": 40, "y": -20},
        "soltar": {"x": -60, "y": 30},
        "cantidad": 2,
        "paso_x": 10,
        "z_recoger": -780,
        "z_soltar": -775,
    }

    def test_ciclo_completo_con_progreso(self):
        r = self.c.post("/api/ciclo", json=self.CICLO)
        self.assertEqual(r.status_code, 202)
        esperar_ciclo(self.app)
        c = self.c.get("/api/ciclo").get_json()["ciclo"]
        self.assertEqual((c["estado"], c["hechas"], c["total"]), ("terminado", 2, 2))
        self.assertEqual(self.sim.comandos.count("M03 D7"), 2)
        self.assertIn("G1 X50.00 Y-20.00 Z-780.00 F50", self.sim.comandos)  # 2.ª anchoa: paso_x

    def test_ciclo_fuera_de_rango_no_empieza(self):
        r = self.c.post("/api/ciclo", json={**self.CICLO, "cantidad": 20, "paso_x": 30})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.sim.comandos, [])
        self.assertEqual(self.c.get("/api/ciclo").get_json()["ciclo"]["estado"], "inactivo")

    def test_ciclo_cantidad_invalida(self):
        for cantidad in (0, 2.5, 1000, "3"):
            r = self.c.post("/api/ciclo", json={**self.CICLO, "cantidad": cantidad})
            self.assertEqual(r.status_code, 400, cantidad)

    def test_ciclo_con_robot_parado(self):
        self.c.post("/api/parar")
        r = self.c.post("/api/ciclo", json=self.CICLO)
        self.assertEqual(r.status_code, 409)


class SimuladoUsb(DriverSimulado):
    """Como el USB: no tiene IP que cambiar."""

    def destino(self):
        return {"tipo": "usb", "puerto": "COM4"}

    def cambiar_destino(self, host, puerto):
        raise NotImplementedError


class TestAjustesDesdeLaApp(unittest.TestCase):
    def setUp(self):
        self.tmp, self.sim, self.robot, self.app = crear()
        self.addCleanup(self.tmp.cleanup)
        self.c = self.app.test_client()
        self.guardado = AlmacenAjustes(self.robot.cfg.archivo_ajustes)

    def test_la_configuracion_incluye_la_conexion_con_el_robot(self):
        r = self.c.get("/api/configuracion").get_json()["robot"]
        self.assertEqual((r["tipo"], r["editable"]), ("simulado", True))

    # ----- alturas Z ------------------------------------------------------------------------
    def test_cambiar_alturas_las_aplica_y_las_guarda(self):
        r = self.c.put("/api/configuracion", json={"z_recoger": -780, "z_soltar": -775})
        self.assertEqual(r.status_code, 200)
        ciclo = r.get_json()["ciclo"]
        self.assertEqual((ciclo["z_recoger"], ciclo["z_soltar"]), (-780.0, -775.0))
        self.assertEqual(self.c.get("/api/configuracion").get_json()["ciclo"]["z_recoger"], -780.0)
        self.assertEqual(self.guardado.cargar(), {"z_recoger": -780.0, "z_soltar": -775.0})
        self.assertEqual(self.robot.cfg.z_recoger, -780.0)
        self.assertEqual(self.sim.comandos, [])  # cambiar una altura no mueve el robot

    def test_z_seguro_y_trabajo(self):
        self.c.put("/api/configuracion", json={"z_seguro": -750, "z_trabajo": -760})
        self.c.post("/api/mover", json={"x": 1, "y": 2})  # sin z: usa la de trabajo nueva
        self.assertIn("G1 X1.00 Y2.00 Z-760.00 F50", self.sim.comandos)

    def test_altura_fuera_de_rango_no_cambia_nada(self):
        r = self.c.put("/api/configuracion", json={"z_recoger": -780, "z_soltar": -900})
        self.assertEqual((r.status_code, r.get_json()["codigo"]), (422, "fuera_de_rango"))
        self.assertEqual(self.robot.cfg.z_recoger, -768.0)  # ni siquiera la válida
        self.assertEqual(self.guardado.cargar(), {})

    def test_recoger_por_encima_de_la_z_segura_se_rechaza(self):
        r = self.c.put("/api/configuracion", json={"z_recoger": -740})
        self.assertEqual(r.status_code, 422)
        self.assertIn("por encima de la Z segura", r.get_json()["error"])

    def test_alturas_datos_invalidos(self):
        for cuerpo in ({}, {"z_recoger": "abajo"}, {"z_recoger": None}, {"z_recoger": float("nan")}, {"otra": 1}):
            self.assertEqual(self.c.put("/api/configuracion", json=cuerpo).status_code, 400, cuerpo)
        self.assertEqual(self.guardado.cargar(), {})

    # ----- IP del robot ------------------------------------------------------------------------
    def test_cambiar_la_ip_del_robot(self):
        r = self.c.put("/api/robot/conexion", json={"ip": "192.168.101.50", "puerto": 12346})
        self.assertEqual(r.status_code, 200)
        robot = r.get_json()["robot"]
        self.assertEqual((robot["ip"], robot["puerto"]), ("192.168.101.50", 12346))
        self.assertEqual((self.sim.host, self.sim.puerto), ("192.168.101.50", 12346))
        self.assertEqual(self.guardado.cargar(), {"ip_robot": "192.168.101.50", "puerto_tcp": 12346})
        self.assertEqual(self.robot.cfg.ip_robot, "192.168.101.50")

    def test_sin_puerto_se_mantiene_el_actual(self):
        self.c.put("/api/robot/conexion", json={"ip": "robot.local"})
        self.assertEqual(self.sim.puerto, 12345)

    def test_ip_o_puerto_invalidos(self):
        malos = [
            {}, {"ip": ""}, {"ip": 5}, {"ip": "http://1.2.3.4"}, {"ip": "1.2.3.4:80"}, {"ip": "999.1.1.1"},
            {"ip": "a b"}, {"ip": "1.2.3.4", "puerto": 0}, {"ip": "1.2.3.4", "puerto": 70000},
            {"ip": "1.2.3.4", "puerto": 1.5}, {"ip": "1.2.3.4", "puerto": "80"},
        ]
        for cuerpo in malos:
            self.assertEqual(self.c.put("/api/robot/conexion", json=cuerpo).status_code, 400, cuerpo)
        self.assertEqual(self.guardado.cargar(), {})

    def test_por_usb_no_hay_ip_que_cambiar(self):
        tmp, _, _, app = crear(driver=SimuladoUsb(verboso=False))
        self.addCleanup(tmp.cleanup)
        c = app.test_client()
        self.assertFalse(c.get("/api/configuracion").get_json()["robot"]["editable"])
        r = c.put("/api/robot/conexion", json={"ip": "1.2.3.4"})
        self.assertEqual((r.status_code, r.get_json()["codigo"]), (409, "ocupado"))
        self.assertIn("USB", r.get_json()["error"])

    def test_ajustes_requieren_token(self):
        tmp, _, _, app = crear(token="secreto")
        self.addCleanup(tmp.cleanup)
        c = app.test_client()
        self.assertEqual(c.put("/api/configuracion", json={"z_recoger": -780}).status_code, 401)
        self.assertEqual(c.put("/api/robot/conexion", json={"ip": "1.2.3.4"}).status_code, 401)


class SimuladoBloqueable(DriverSimulado):
    """Se queda esperando en el primer G1 hasta que se libere (para probar parar en pleno ciclo)."""

    def __init__(self):
        super().__init__(verboso=False)
        self.llegado = threading.Event()
        self.liberar = threading.Event()
        self._bloqueado = False

    def enviar(self, comando):
        if comando.startswith("G1") and not self._bloqueado:
            self._bloqueado = True
            self.llegado.set()
            self.liberar.wait(5)
        return super().enviar(comando)


class TestServidorConcurrencia(unittest.TestCase):
    def test_parar_responde_con_un_ciclo_en_curso_y_lo_cancela(self):
        sim = SimuladoBloqueable()
        tmp, _, robot, app = crear(driver=sim)
        self.addCleanup(tmp.cleanup)
        c = app.test_client()
        c.post("/api/ciclo", json=TestServidor.CICLO)
        self.assertTrue(sim.llegado.wait(3))

        # Con el ciclo en curso: las órdenes manuales se rechazan, el estado y parar responden
        self.assertEqual(c.post("/api/mover", json={"x": 1, "y": 1}).status_code, 409)
        self.assertEqual(c.post("/api/ciclo", json=TestServidor.CICLO).status_code, 409)
        self.assertEqual(c.get("/api/posicion").status_code, 409)  # robot ocupado: no se cuelga
        # Con un ciclo en curso no se cambian las alturas ni la IP
        self.assertEqual(c.put("/api/configuracion", json={"z_recoger": -780}).status_code, 409)
        self.assertEqual(c.put("/api/robot/conexion", json={"ip": "1.2.3.4"}).status_code, 409)
        t = time.monotonic()
        self.assertTrue(c.get("/api/estado").get_json()["ciclo"]["estado"] == "en_curso")
        self.assertEqual(c.post("/api/parar").status_code, 200)
        self.assertLess(time.monotonic() - t, 1.0)
        self.assertEqual(sim.urgentes[0], "Emergency:Stop")

        sim.liberar.set()
        esperar_ciclo(app)
        self.assertEqual(c.get("/api/ciclo").get_json()["ciclo"]["estado"], "cancelado")
        self.assertNotIn("M03 D7", sim.comandos)  # no llegó a succionar


class TestToken(unittest.TestCase):
    def setUp(self):
        self.tmp, self.sim, _, app = crear(token="secreto")
        self.addCleanup(self.tmp.cleanup)
        self.c = app.test_client()

    def test_sin_token_o_incorrecto(self):
        self.assertEqual(self.c.get("/api/estado").status_code, 401)
        self.assertEqual(self.c.get("/api/estado", headers={"X-Token": "otro"}).status_code, 401)
        self.assertEqual(self.c.post("/api/mover", json={"x": 1, "y": 1}).status_code, 401)
        self.assertEqual(self.sim.comandos, [])

    def test_con_token(self):
        self.assertEqual(self.c.get("/api/estado", headers={"X-Token": "secreto"}).status_code, 200)

    def test_salud_y_parar_no_piden_token(self):
        self.assertEqual(self.c.get("/api/salud").status_code, 200)
        self.assertEqual(self.c.post("/api/parar").status_code, 200)


if __name__ == "__main__":
    unittest.main()
