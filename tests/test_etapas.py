# SPDX-License-Identifier: Apache-2.0
"""Etapas de un bot (9.5.2): al pasar a cuenta real (o a mano) las operaciones anteriores se guardan aparte, con su
resumen y su CSV, y las estadísticas del bot vuelven a empezar."""
import csv
import os
import shutil
import tempfile
import threading
import types
import unittest

import comun  # noqa: F401  (rutas)
import kcbot

H = 3_600_000
T0 = 1_795_000_000_000


def fila(n, t_open, r):
    d = {c: "" for c in kcbot.TRADE_COLS}
    d.update({"n": n, "config": 1, "simbolo": "XAU", "tf": "30m", "lado": "LONG", "apertura_ms": t_open,
              "cierre_ms": t_open + H, "entrada": 3600, "salida": 3610, "sl": 3590, "sl_final": 3590, "tp": "",
              "R": r, "resultado": "TP", "stop_pct": 0.3, "duracion_min": 60, "velas": 2, "parcial_pct": 0,
              "ampliaciones": 0, "trailing": 0, "usd": r * 5, "estrategia": "keltner_ruptura"})
    return d


class Etapas(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        with open(os.path.join(self.dir, "operaciones.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=kcbot.TRADE_COLS)
            w.writeheader()
            for i, (t, r) in enumerate(((T0, 1.5), (T0 + 10 * H, -1.0), (T0 + 30 * H, 2.0)), 1):
                w.writerow(fila(i, t, r))
        self.guardadas = []
        b = types.SimpleNamespace(meta={}, P={"utc_off": 0, "ex_modo": "real"}, lock=threading.RLock(), last_t=None,
                                  registro=[])
        b.p = lambda n: os.path.join(self.dir, n)
        b.hub = types.SimpleNamespace(_save_meta=lambda: self.guardadas.append(dict(b.meta)))
        b.log = lambda msg, level="info": b.registro.append(msg)
        b._event = lambda *a, **k: None
        b._save_state = lambda: None
        b.hub.cuentas = types.SimpleNamespace(get=lambda c: None)
        b.tf_ms = H // 2
        for m in ("_load_trades", "etapas", "nueva_etapa", "_desde_real", "etapa_inicial_real", "riesgo_usd",
                  "_aplicar_reales", "_cierres_reales"):
            setattr(b, m, getattr(kcbot.Engine, m).__get__(b))
        b.trades = b._load_trades()
        self.b = b

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_guarda_lo_anterior_y_empieza_de_cero(self):
        b = self.b
        arch = b.nueva_etapa("pasa a cuenta real", T0 + 20 * H)
        self.assertEqual((arch["n"], arch["ops"], arch["total_r"]), (1, 2, 0.5))
        self.assertEqual(arch["usd"], 2.5)                          # los $ de papel se guardan como estaban
        self.assertEqual([x["n"] for x in b.trades], [3])             # solo lo de la etapa nueva
        with open(os.path.join(self.dir, "etapas", arch["archivo"]), encoding="utf-8") as f:
            self.assertEqual([r["n"] for r in csv.DictReader(f)], ["1", "2"])
        self.assertEqual(b.meta["etapa"]["n"], 2)
        self.assertEqual(b.meta["etapa"]["desde"], T0 + 20 * H)
        self.assertTrue(self.guardadas)
        # una segunda etapa archiva lo que quedaba
        arch2 = b.nueva_etapa("a mano", T0 + 40 * H)
        self.assertEqual((arch2["n"], arch2["ops"], arch2["desde"]), (2, 1, T0 + 20 * H))
        self.assertEqual(b.trades, [])
        self.assertEqual(len(b.etapas()), 2)

    def test_sin_operaciones_anteriores_no_archiva(self):
        self.assertIsNone(self.b.nueva_etapa("a mano", T0 - H))
        self.assertEqual(len(self.b.trades), 3)
        self.assertEqual(self.b.etapas(), [])
        self.assertEqual(self.b.meta["etapa"]["n"], 1)

    def test_empieza_cuando_se_eligio_la_cuenta_real(self):
        b = self.b
        cuentas = {"c1": types.SimpleNamespace(live=False), "c2": types.SimpleNamespace(live=True)}
        b.hub.cuentas = types.SimpleNamespace(get=cuentas.get)
        hist = [{"saved_at": T0 - H, "params": {"ex_modo": "sandbox", "ex_cuentas": ["c1"]}},
                {"saved_at": T0 + 5 * H, "params": {"ex_modo": "sandbox", "ex_cuentas": ["c2"]}},   # 9.5: real en sandbox
                {"saved_at": T0 + 25 * H, "params": {"ex_modo": "real", "ex_cuentas": ["c2"]}}]
        b.store = types.SimpleNamespace(history=lambda: hist)
        arch = b.etapa_inicial_real()
        self.assertEqual(arch["ops"], 1)                       # solo la de antes de elegir la cuenta real
        self.assertEqual([x["n"] for x in b.trades], [2, 3])
        self.assertIsNone(b.etapa_inicial_real())              # ya tiene etapa: no se repite


class ImporteReal(Etapas):
    """9.5.4: la operación de la etapa real lleva el importe exacto que dio la cuenta, no R × riesgo."""

    def test_importe_exacto(self):
        import ejecucion as E
        import time as _t
        b = self.b
        cuentas = {"real": types.SimpleNamespace(live=True, mult=1.0), "sbx": types.SimpleNamespace(live=False)}
        b.hub.cuentas = types.SimpleNamespace(get=cuentas.get)
        b.P.update(ex_riesgo_modo="importe fijo ($)", ex_riesgo_usd=5, ex_cuentas=["real"], risk_usd=100)
        f = lambda ms: _t.strftime("%Y-%m-%d %H:%M", _t.gmtime(ms / 1000))
        with open(os.path.join(self.dir, "ejecuciones.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(E.EXEC_COLS)
            fila_ex = dict.fromkeys(E.EXEC_COLS, "")
            for cid, pnl in (("sbx", -200.0), ("real", 9.87)):     # la señal fue media hora antes de la entrada
                fila_ex.update(lado="LONG", senal_utc=f(T0 + 30 * H - H // 2), pnl_usd=pnl, R_real=1.97, cuenta_id=cid)
                w.writerow([fila_ex[c] for c in E.EXEC_COLS])
        b.nueva_etapa("pasa a cuenta real", T0 + 20 * H)
        x = b.trades[0]
        self.assertEqual((x["usd"], x["r_real"], x.get("usd_real")), (9.87, 1.97, True))   # solo la cuenta real
        self.assertEqual(x["r"], 2.0)                                        # la R del modelo no cambia


class RiesgoReal(unittest.TestCase):
    """9.5.3: en modo real con importe fijo, los $ del bot salen del riesgo de la cuenta real, no del de papel."""

    def bot(self, **P):
        cuentas = {"c1": types.SimpleNamespace(live=False, mult=1.0), "c2": types.SimpleNamespace(live=True, mult=1.0)}
        b = types.SimpleNamespace(P=dict({"risk_usd": 100, "ex_modo": "real", "ex_riesgo_modo": "importe fijo ($)",
                                          "ex_riesgo_usd": 5, "ex_cuentas": ["c2"]}, **P),
                                  hub=types.SimpleNamespace(cuentas=types.SimpleNamespace(get=cuentas.get)))
        return kcbot.Engine.riesgo_usd.__get__(b)

    def test_riesgo(self):
        self.assertEqual(self.bot()(), 5)                                   # −1,03 R → −5,15 $, no −103 $
        self.assertEqual(self.bot(ex_modo="sandbox")(), 100)
        self.assertEqual(self.bot(ex_cuentas=["c1"])(), 100)              # sin cuenta real: el de papel
        self.assertEqual(self.bot(ex_riesgo_modo="% del balance")(), 100)


if __name__ == "__main__":
    unittest.main()
