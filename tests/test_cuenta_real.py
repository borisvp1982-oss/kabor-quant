# SPDX-License-Identifier: Apache-2.0
"""Cuentas reales (9.5): cada clave a su host, el alta con confirmación y las barreras antes de cada orden.

La parte de extremo a extremo envía órdenes de verdad a un MyFundedPerps simulado en local que hace de host real
(ejecucion.LIVE_PRUEBAS): comprueba que la orden sale con el tamaño correcto cuando cumple las barreras y que no sale
cuando no las cumple. Esa parte necesita `websockets` (lo usa el simulador); sin él, se salta."""
import os
import shutil
import tempfile
import threading
import time
import types
import unittest

from comun import puerto_libre
import cuentas as C
import ejecucion as E
import planes as PL

try:
    import websockets  # noqa: F401
    import mfp_simulado as F
except ImportError:
    F = None

LIVE = "fp_live_" + "prueba0123456789"
TEST = "fp_test_" + "prueba0123456789"
ALIASES = {"NAS100": ["NAS100", "US100", "XYZ100"], "GOLD": ["GOLD", "XAU", "XAUUSD"]}


def hub():
    return types.SimpleNamespace(tz=None, bots={}, avisos=None, log=lambda *a, **k: None)


def cfg(host=E.SANDBOX_HOST):
    return types.SimpleNamespace(host=host, http_timeout=3, exec=False, key="", account="", account_poll=30)


def gestor(h=None):
    g = C.Gestor(h or hub(), cfg("http://127.0.0.1:9"), "pruebas")   # sandbox en local: sin conexiones de verdad
    g.leer = lambda c: None          # sin la lectura en segundo plano de guardar_cuenta (escribiría fuera de la prueba)
    return g


class EnDirectorio(unittest.TestCase):
    """Cada prueba en una carpeta temporal: el gestor guarda cuentas.json en la carpeta actual."""

    def setUp(self):
        self.antes_dir, self.dir = os.getcwd(), tempfile.mkdtemp()
        os.chdir(self.dir)
        self.antes_eq = PL.EQUIVALENTES
        PL.EQUIVALENTES = {n: set(g) for g in ALIASES.values() for n in g}
        self.antes_live = E.LIVE_PRUEBAS
        E.LIVE_PRUEBAS = "http://127.0.0.1:9"        # nadie escucha: el gestor no llega a leer nada

    def tearDown(self):
        E.streams_en_uso(set())
        os.chdir(self.antes_dir)
        shutil.rmtree(self.dir, ignore_errors=True)
        PL.EQUIVALENTES = self.antes_eq
        E.LIVE_PRUEBAS = self.antes_live


class Hosts(unittest.TestCase):
    def test_cada_clave_a_su_host(self):
        self.assertTrue(E.host_permitido(E.SANDBOX_HOST, TEST))
        self.assertTrue(E.host_permitido(E.LIVE_HOST, LIVE))
        self.assertFalse(E.host_permitido(E.LIVE_HOST, TEST))
        self.assertFalse(E.host_permitido(E.SANDBOX_HOST, LIVE))
        self.assertFalse(E.host_permitido("http://127.0.0.1:8000", LIVE))   # localhost solo con LIVE_PRUEBAS
        self.assertEqual(E.host_de(LIVE), E.LIVE_HOST)
        self.assertEqual(E.host_de(TEST), E.SANDBOX_HOST)

    def test_streams(self):
        self.assertEqual(E.url_stream(E.LIVE_HOST, LIVE), E.STREAM_LIVE)
        self.assertEqual(E.url_stream(E.SANDBOX_HOST, TEST), E.STREAM_SANDBOX)
        self.assertIsNone(E.url_stream(E.SANDBOX_HOST, LIVE))

    def test_cliente_rechaza_mezclas(self):
        with self.assertRaises(ValueError):
            E.MFPTrading(E.SANDBOX_HOST, LIVE)
        with self.assertRaises(ValueError):
            E.MFPTrading(E.LIVE_HOST, TEST)
        with self.assertRaises(ValueError):
            E.MFPTrading(E.LIVE_HOST, "otra_clave_cualquiera")
        self.assertTrue(E.MFPTrading(E.LIVE_HOST, LIVE).live)
        self.assertFalse(E.MFPTrading(E.SANDBOX_HOST, TEST).live)

    def test_limite_de_lecturas_por_tipo_de_clave(self):
        self.assertEqual(E.limitador(LIVE + "x").public()["limite_mfp"], 60)
        self.assertEqual(E.limitador(TEST + "x").public()["limite_mfp"], 30)
        self.assertEqual(C.mascara(LIVE), "fp_live_…6789")


class Alta(EnDirectorio):
    def gestor(self):
        return gestor()

    def test_pide_id_confirmacion_y_bloqueo(self):
        g = self.gestor()
        c, errs = g.guardar_cuenta({"nombre": "Real", "clave": LIVE})
        self.assertIsNone(c)
        self.assertTrue(any("elige su cuenta" in e for e in errs), errs)
        self.assertTrue(any("OPERAR EN REAL" in e for e in errs), errs)
        c, errs = g.guardar_cuenta({"nombre": "Real", "clave": LIVE, "cuenta_mfp": "acc1", "confirmacion": "operar en real",
                                    "bloqueo": {"auto": False}})
        self.assertIsNone(c)
        self.assertTrue(any("obligatorio" in e for e in errs), errs)

    def test_alta_con_valores_de_partida(self):
        g = self.gestor()
        c, errs = g.guardar_cuenta({"nombre": "Real", "clave": LIVE, "cuenta_mfp": "acc1",
                                    "confirmacion": "OPERAR EN REAL", "live": {"riesgo_max_usd": 10}})
        self.assertEqual(errs, [])
        self.assertTrue(c.live)
        self.assertEqual(c.live_cfg["simbolos"], ["XAU"])
        self.assertTrue(c.bloqueo_cfg["auto"])
        self.assertEqual(c.bloqueo_cfg["perdida_usd"], 150)
        self.assertEqual(c.bloqueo_cfg["cerrar"], "bots")
        self.assertEqual(c.trader.host, E.LIVE_PRUEBAS)
        # editar sin cambiar la clave ni el ID no pide otra vez la confirmación
        c2, errs = g.guardar_cuenta({"id": c.id, "live": {"riesgo_max_usd": 30, "simbolos": "xau, nas100"}})
        self.assertEqual(errs, [])
        self.assertEqual((c2.live_cfg["riesgo_max_usd"], c2.live_cfg["simbolos"]), (30, ["XAU", "NAS100"]))
        # se guarda y se vuelve a cargar igual
        g2 = self.gestor()
        self.assertEqual(g2.get(c.id).live_cfg["riesgo_max_usd"], 30)
        self.assertTrue(g2.get(c.id).live)

    def test_modo_sandbox_nunca_usa_la_cuenta_real(self):
        g = self.gestor()
        c, _ = g.guardar_cuenta({"nombre": "Real", "clave": LIVE, "cuenta_mfp": "acc1", "confirmacion": "OPERAR EN REAL"})
        s, _ = g.guardar_cuenta({"nombre": "Sandbox", "clave": TEST, "cuenta_mfp": "s1"})
        self.assertEqual(g.para_bot({"ex_modo": "sandbox", "ex_cuentas": [c.id]}), [])
        self.assertEqual(g.para_bot({"ex_modo": "sandbox", "ex_cuentas": [c.id, s.id]}), [s.id])
        self.assertEqual(g.para_bot({"ex_modo": "real", "ex_cuentas": [c.id, s.id]}), [c.id, s.id])
        self.assertEqual(g.para_bot({"ex_modo": "real", "ex_cuentas": []}), [])      # en real, sin cuenta por defecto
        self.assertEqual(g.para_bot({"ex_modo": "papel", "ex_cuentas": [c.id]}), [])

    def test_una_cuenta_real_nunca_es_la_de_por_defecto(self):
        g = self.gestor()
        c, _ = g.guardar_cuenta({"nombre": "Real", "clave": LIVE, "cuenta_mfp": "acc1", "confirmacion": "OPERAR EN REAL"})
        self.assertIsNone(g.por_defecto())
        self.assertEqual(g.para_bot({"ex_modo": "sandbox", "ex_cuentas": []}), [])
        s, _ = g.guardar_cuenta({"nombre": "Sandbox", "clave": TEST, "cuenta_mfp": "s1"})
        self.assertEqual(g.por_defecto(), s.id)


class Barreras(EnDirectorio):
    def setUp(self):
        super().setUp()
        self.g = gestor()
        self.c, errs = self.g.guardar_cuenta({"nombre": "Real", "clave": LIVE, "cuenta_mfp": "acc1",
                                              "confirmacion": "OPERAR EN REAL"})
        self.assertEqual(errs, [])

    @staticmethod
    def cuenta(eq, ini=10000.0):
        return {"balance": eq, "starting_balance": ini, "risk": {"equity": eq}}

    def test_bots_permitidos(self):
        c = self.c
        self.assertTrue(c.permite_bot({"estrategia": "keltner_ruptura", "combinar": ["ifvg_nas"], "symbol": "XAU"})[0])
        self.assertTrue(c.permite_bot({"estrategia": "keltner_ruptura", "symbol": "GOLD"})[0])   # mismo instrumento
        ok, why = c.permite_bot({"estrategia": "keltner_ruptura", "symbol": "BTC"})
        self.assertFalse(ok)
        self.assertIn("activos permitidos", why)
        ok, why = c.permite_bot({"estrategia": "plan_manual", "symbol": "XAU"})
        self.assertFalse(ok)
        self.assertIn("Plan manual", why)
        self.assertFalse(c.permite_bot({"estrategia": "keltner_ruptura", "combinar": ["plan_manual"], "symbol": "XAU"})[0])

    def test_tope_de_riesgo_y_nominal(self):
        c, a = self.c, self.cuenta(10000.0)
        self.assertTrue(c.revisar_orden(5, 4.9, 1800, a)[0])
        ok, why = c.revisar_orden(25, 9.9, 1800, a)            # el bot pide 25 $ (p. ej. 0,25 % del saldo)
        self.assertFalse(ok)
        self.assertIn("máximo por operación es 10", why)
        self.assertFalse(c.revisar_orden(5, 4.9, 6000, a)[0])  # nominal por encima de 5000 $

    def test_perdida_total(self):
        c = self.c
        self.assertTrue(c.revisar_orden(10, 10, 1000, self.cuenta(9810.0))[0])   # 9810 − 10 = 9800: justo en el límite
        ok, why = c.revisar_orden(10, 10, 1000, self.cuenta(9805.0))
        self.assertFalse(ok)
        self.assertIn("pérdida total", why)
        self.assertFalse(c.revisar_orden(5, 5, 1000, {"balance": None})[0])         # sin saldo leído, no hay orden

    def test_perdida_del_dia(self):
        c = self.c
        c.dia = {"key": C.dia_ny(), "base": 10000.0, "ops": 0}
        self.assertTrue(c.revisar_orden(10, 10, 1000, self.cuenta(9860.0))[0])   # −140 − 10 = −150
        ok, why = c.revisar_orden(10, 10, 1000, self.cuenta(9855.0))
        self.assertFalse(ok)
        self.assertIn("pérdida de hoy", why)

    def test_bloqueo_por_perdida_total(self):
        c = self.c
        c.snap = self.cuenta(9790.0)
        self.g._revisar(c)
        b, motivo = c.bloqueada()
        self.assertTrue(b)
        self.assertIn("pérdida total", motivo)
        self.assertIsNone(c.bloqueo["hasta"])
        self.assertFalse(c.bloqueo["estricto"])
        # desbloquear sin subir el límite: vuelve a bloquearse en la siguiente lectura
        self.g.desbloquear(c.id)
        self.g._revisar(c)
        self.assertTrue(c.bloqueada()[0])
        self.g.desbloquear(c.id)
        c.live_cfg["perdida_total_usd"] = 400
        self.g._revisar(c)
        self.assertFalse(c.bloqueada()[0])

    def test_la_sandbox_no_cambia(self):
        s, errs = self.g.guardar_cuenta({"nombre": "Sandbox", "clave": TEST, "cuenta_mfp": "s1"})
        self.assertEqual(errs, [])
        self.assertFalse(s.live)
        self.assertTrue(s.permite_bot({"estrategia": "plan_manual", "symbol": "BTC"})[0])
        self.assertNotIn("live", s.dump())


class Migracion(EnDirectorio):
    def test_bot_sandbox_con_cuenta_real_pasa_a_modo_real(self):
        import kcbot
        g = gestor()
        c, _ = g.guardar_cuenta({"nombre": "Real", "clave": LIVE, "cuenta_mfp": "acc1", "confirmacion": "OPERAR EN REAL"})
        s, _ = g.guardar_cuenta({"nombre": "Sandbox", "clave": TEST, "cuenta_mfp": "s1"})
        aplicadas = []

        def bot(P):
            b = types.SimpleNamespace(P=P, meta={}, name="bot")
            b.apply_config = lambda P2, nota: aplicadas.append((P2["ex_modo"], P2["ex_cuentas"], nota))
            return b
        hub_ = types.SimpleNamespace(cuentas=g, log=lambda *a: None, bots={
            "1": bot({"ex_modo": "sandbox", "ex_cuentas": [c.id]}),
            "2": bot({"ex_modo": "sandbox", "ex_cuentas": [s.id]}),
            "3": bot({"ex_modo": "papel", "ex_cuentas": [c.id]})})
        kcbot.Hub._modo_real(hub_)
        self.assertEqual(len(aplicadas), 1)
        self.assertEqual(aplicadas[0][:2], ("real", [c.id]))


# ---------------------------------------------------------------- de extremo a extremo
class Motor:
    """Lo mínimo de un bot (kcbot.Bot) que usa el Ejecutor para abrir una operación."""

    def __init__(self, hub_, P):
        self.hub, self.P, self.id, self.name = hub_, P, "7", "XAU Ruptura K 30m"
        self.market = {"market_id": "binance|XAUUSDT", "category": "commodities", "coin": "XAUUSDT", "symbol": "XAU"}
        self.st = types.SimpleNamespace(cost=0.0, pending=None, S=types.SimpleNamespace(rr=lambda: 2.0))
        self.cnt = {"errors": 0}
        self.last_t = None
        self.avisos, self.registro = [], []

    def _late(self, t):
        return False

    def live_price(self):
        return None, None, None

    def log(self, msg, level="info"):
        self.registro.append((level, msg))

    def _event(self, *a, **k):
        pass

    def notify(self, kind, text, chart=None):
        self.avisos.append(text)


def ajustes(**k):
    P = {"ex_modo": "real", "ex_cuentas": [], "symbol": "XAU", "estrategia": "keltner_ruptura", "combinar": [],
         "max_cost": 0.2, "ex_riesgo_modo": "importe fijo ($)", "ex_riesgo_usd": 5, "ex_riesgo_pct": 0.25,
         "ex_tamano": 1, "ex_nocional_max": 0, "ex_apalancamiento": 10, "ex_margen": "isolated", "ex_slippage_bps": 0,
         "ex_dll_min_pct": 0}
    P.update(k)
    return P


@unittest.skipIf(F is None, "falta el paquete websockets (pip install websockets) para el MyFundedPerps simulado")
class DeExtremoAExtremo(EnDirectorio):
    @classmethod
    def setUpClass(cls):
        cls.rest = puerto_libre()
        F.arrancar(cls.rest, puerto_libre())

    def setUp(self):
        super().setUp()
        E.LIVE_PRUEBAS = "http://127.0.0.1:%d" % self.rest
        with F.LOCK:
            self.acc0 = (dict(F.ACC, risk=dict(F.ACC["risk"])), dict(F.MKT))
            F.ACC.update(balance=10000.0, starting_balance=10000.0,
                         risk=dict(F.ACC["risk"], equity=10000.0, available_balance=10000.0, daily_loss_room=300.0))
            F.MKT.update(size_step="0.0001", size_decimals=4, min_size="0.0001")
        self.h = hub()
        self.h.cuentas = self.g = gestor(self.h)
        self.g.ordenes = True
        self.c, errs = self.g.guardar_cuenta({"nombre": "Real 10k", "clave": LIVE + str(time.time_ns()),
                                              "cuenta_mfp": "acc1", "confirmacion": "OPERAR EN REAL"})
        self.assertEqual(errs, [])
        self.assertEqual(self.c.resolver(force=True), "acc1")
        self.antes = set(F.POS)

    def tearDown(self):
        with F.LOCK:
            for k in set(F.POS) - self.antes:
                F.POS.pop(k, None)
            for k, o in list(F.ORDERS.items()):
                if o.get("market_id") == "binance|XAUUSDT":
                    F.ORDERS.pop(k)
            F.ACC.clear()
            F.ACC.update(self.acc0[0])
            F.MKT.clear()
            F.MKT.update(self.acc0[1])
        super().tearDown()

    def abrir(self, P, sl):
        m = Motor(self.h, dict(P, ex_cuentas=[self.c.id]))
        x = E.Ejecutor(m, self.c.id)
        x.on_signal(int(time.time() * 1000), 1, F.PRICE["mid"], sl, None)
        return m, x

    def ordenes_xau(self):
        with F.LOCK:
            return [o for o in F.ORDERS.values() if o.get("market_id") == "binance|XAUUSDT" and not o.get("reduce_only")
                    and not o.get("bracket_role")]

    def test_orden_dentro_de_las_barreras(self):
        m, x = self.abrir(ajustes(), F.PRICE["mid"] - 1000)       # stop a 1000: 5 $ → 0,005 contratos, 300 $
        self.assertIsNotNone(x.pos, m.registro)
        o = self.ordenes_xau()[-1]
        self.assertAlmostEqual(o["size"], 0.005)
        self.assertLessEqual(o["size"] * 1000, 5.0001)
        self.assertTrue(any("REAL" in a and "Deslizamiento" in a for a in m.avisos), m.avisos)

    def test_riesgo_por_encima_del_tope_no_sale(self):
        self.c.live_cfg["nocional_max_usd"] = 1e6
        n0 = len(self.ordenes_xau())
        m, x = self.abrir(ajustes(ex_riesgo_usd=25), F.PRICE["mid"] - 1000)
        self.assertIsNone(x.pos)
        self.assertEqual(len(self.ordenes_xau()), n0)
        self.assertTrue(any("máximo por operación" in a for a in m.avisos), m.avisos)

    def test_plan_manual_y_otro_activo_no_salen(self):
        self.c.live_cfg["nocional_max_usd"] = 1e6
        n0 = len(self.ordenes_xau())
        m, x = self.abrir(ajustes(estrategia="plan_manual"), F.PRICE["mid"] - 1000)
        self.assertIsNone(x.pos)
        m2, x2 = self.abrir(ajustes(symbol="BTC"), F.PRICE["mid"] - 1000)
        self.assertIsNone(x2.pos)
        self.assertEqual(len(self.ordenes_xau()), n0)

    def test_perdida_total_no_sale(self):
        self.c.live_cfg["nocional_max_usd"] = 1e6
        with F.LOCK:
            F.ACC["risk"]["equity"] = 9803.0                          # −197 $: un stop de 5 $ pasaría de −200 $
        n0 = len(self.ordenes_xau())
        m, x = self.abrir(ajustes(), F.PRICE["mid"] - 1000)
        self.assertIsNone(x.pos)
        self.assertEqual(len(self.ordenes_xau()), n0)
        self.assertTrue(any("pérdida total" in a for a in m.avisos), m.avisos)


if __name__ == "__main__":
    unittest.main()


class ResultadoReal(EnDirectorio):
    """9.5.5: el resultado de una posición cerrada sale de la posición por REST (el stream no lo trae) y se concilia
    lo que se anotó sin él."""

    def test_neto(self):
        self.assertIsNone(E.resultado_neto({"id": "p1", "status": "closed"}))       # el stream: sin realized_pnl
        self.assertAlmostEqual(E.resultado_neto({"realized_pnl": -5.0, "fees": 0.34}), -5.34)
        self.assertAlmostEqual(E.resultado_neto({"realized_pnl": -5.0, "fees": 0.34, "funding": -0.1}), -5.44)

    def test_cerrada_por_hora_de_apertura(self):
        import calendar
        ms = lambda txt: calendar.timegm(time.strptime(txt, "%Y-%m-%d %H:%M")) * 1000
        cerradas = [{"id": "a", "market_id": "binance|XAUUSDT", "side": "long", "opened_at": ms("2026-11-28 03:00"),
                     "closed_at": ms("2026-11-28 03:28")},
                    {"id": "b", "market_id": "binance|XAUUSDT", "side": "short", "opened_at": ms("2026-11-28 03:00")}]
        # KaBor anotó el cierre a las 04:00 (cuando lo notó); la apertura, 03:00, es la que sirve
        fila = {"mercado": "binance|XAUUSDT", "lado": "LONG", "apertura_utc": "2026-11-28 03:00",
                "cierre_utc": "2026-11-28 04:00"}
        self.assertEqual(E._cerrada_parecida(cerradas, fila)["id"], "a")
        self.assertIsNone(E._cerrada_parecida(cerradas, dict(fila, apertura_utc="2026-11-28 05:00")))

    def test_conciliar(self):
        import csv as _csv
        d = tempfile.mkdtemp()
        path = os.path.join(d, "ejecuciones.csv")
        ahora = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
        fila = dict.fromkeys(E.EXEC_COLS, "")
        fila.update(lado="LONG", cierre_utc=ahora, posicion="pos-1", riesgo_usd=5, pnl_usd=0, R_real=0,
                    cuenta_id="c9", notas="")
        otra = dict(fila, posicion="pos-2", cuenta_id="otra")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = _csv.DictWriter(f, fieldnames=E.EXEC_COLS)
            w.writeheader()
            w.writerows([fila, otra])
        pedidas = []
        tr = types.SimpleNamespace(posicion=lambda pid: pedidas.append(pid) or {
            "status": "closed", "realized_pnl": -5.0, "fees": 0.34, "exit_price": 3665.4})
        avisado = []
        e = types.SimpleNamespace(p=lambda n: os.path.join(d, n), log=lambda *a, **k: None,
                                  al_cerrar_real=lambda: avisado.append(1))
        x = types.SimpleNamespace(cid="c9", e=e, tr=tr, listo=lambda: True, cname="Real", _log=lambda *a, **k: None)
        self.assertEqual(E.Ejecutor.conciliar(x), 1)
        self.assertEqual(pedidas, ["pos-1"])                       # solo los cierres de esta cuenta
        with open(path, encoding="utf-8") as f:
            r = list(_csv.DictReader(f))
        self.assertEqual((r[0]["pnl_usd"], r[0]["R_real"], r[0]["comisiones"]), ("-5.34", "-1.068", "0.34"))
        self.assertIn("conciliado", r[0]["notas"])
        self.assertEqual(r[1]["pnl_usd"], "0")
        self.assertEqual(avisado, [1])
        self.assertEqual(E.Ejecutor.conciliar(x), 0)               # ya conciliado: no se vuelve a pedir
        shutil.rmtree(d, ignore_errors=True)
