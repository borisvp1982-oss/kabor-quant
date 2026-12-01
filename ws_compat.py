# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Borislav Vladimirov Petrakiev
"""KaBor Quant 9.7.4 — WebSocket con compresión (permessage-deflate).

Desde el 1/12/2026 el stream de mercado de MyFundedPerps rechaza las conexiones sin compresión
(HTTP 400 «compression_required»). El paquete websocket-client no la soporta, así que este módulo ofrece
la misma interfaz que usaba KaBor (create_connection, send, recv, settimeout, close y sus excepciones)
sobre el paquete «websockets», que negocia la compresión por defecto.

Si «websockets» no está instalado se usa websocket-client como antes (y se avisa en el registro).
"""
import sys

try:
    from websockets.sync.client import connect as _connect
    from websockets.exceptions import ConnectionClosed as _Closed, InvalidStatus as _InvalidStatus
    CON_COMPRESION = True
except ImportError:  # pragma: no cover - solo sin el paquete
    CON_COMPRESION = False

if not CON_COMPRESION:  # pragma: no cover
    print("[!!] Falta el paquete «websockets»: sin compresión, MyFundedPerps rechaza el stream de mercado. "
          "Instálalo con: ~/kcbot2/venv/bin/pip install websockets", file=sys.stderr, flush=True)
    from websocket import *  # noqa: F401,F403  (websocket-client, comportamiento anterior)
    from websocket import (create_connection, WebSocketTimeoutException, WebSocketBadStatusException,  # noqa: F401
                           WebSocketConnectionClosedException, WebSocketException)
else:
    class WebSocketException(Exception):
        pass

    class WebSocketTimeoutException(WebSocketException):
        pass

    class WebSocketConnectionClosedException(WebSocketException):
        pass

    class WebSocketBadStatusException(WebSocketException):
        def __init__(self, message, status_code=None, status_message=None, resp_headers=None, resp_body=None):
            super().__init__(message)
            self.status_code = status_code
            self.status_message = status_message
            self.resp_headers = resp_headers or {}
            self.resp_body = resp_body

    def _cabeceras(header):
        if not header:
            return None
        if isinstance(header, dict):
            return dict(header)
        out = {}
        for h in header:
            k, _, v = str(h).partition(":")
            out[k.strip()] = v.strip()
        return out

    class _Conexion:
        """Lo que KaBor usaba de websocket-client: send, recv (con timeout), settimeout y close."""

        def __init__(self, conn, timeout):
            self._c, self._t = conn, timeout

        def settimeout(self, t):
            self._t = t

        def gettimeout(self):
            return self._t

        def send(self, data):
            try:
                self._c.send(data)
            except _Closed as e:
                raise WebSocketConnectionClosedException(str(e)) from None

        def recv(self):
            try:
                return self._c.recv(timeout=self._t)
            except TimeoutError:
                raise WebSocketTimeoutException("sin datos en {} s".format(self._t)) from None
            except _Closed as e:
                raise WebSocketConnectionClosedException(str(e)) from None

        def close(self, *a, **k):
            try:
                self._c.close()
            except Exception:
                pass

        @property
        def connected(self):
            try:
                from websockets.protocol import State
                return self._c.state is State.OPEN
            except Exception:
                return True

    try:
        import inspect as _inspect
        _PAR = _inspect.signature(_connect).parameters
    except Exception:
        _PAR = None

    def create_connection(url, timeout=None, header=None, enable_multithread=True, **kw):
        cab = _cabeceras(header) or {}
        ua = cab.pop("User-Agent", None) or "KaBorQuant"
        op = {"compression": "deflate", "additional_headers": cab or None, "user_agent_header": ua,
              "open_timeout": timeout or 20, "ping_interval": 20, "ping_timeout": 40, "close_timeout": 5,
              "max_size": None, "legacy": True, "proxy": None}
        # cada versión de «websockets» acepta unas opciones: se pasan solo las que conoce
        op = {k: v for k, v in op.items() if _PAR is None or k in _PAR} if _PAR is not None else \
            {k: op[k] for k in ("compression", "additional_headers", "open_timeout", "close_timeout", "max_size")}
        try:
            conn = _connect(url, **op)
        except _InvalidStatus as e:
            r = e.response
            body = (r.body or b"").decode("utf-8", "replace")[:300]
            hdrs = {k.lower(): v for k, v in r.headers.raw_items()}
            raise WebSocketBadStatusException("Handshake status {} {} -+-+- {}".format(
                r.status_code, r.reason_phrase, body), r.status_code, r.reason_phrase, hdrs, body) from None
        except TimeoutError:
            raise WebSocketTimeoutException("no se pudo conectar en {} s".format(timeout)) from None
        return _Conexion(conn, timeout)
