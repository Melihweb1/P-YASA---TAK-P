# -*- coding: utf-8 -*-
"""
Turso (libSQL) HTTP Pipeline v2 adaptörü — %100 Python standart kütüphanesi.
Mevcut sqlite3 kodunun (execute, executemany, executescript, fetchone, fetchall,
with conn:, row['col'], row[0], lastrowid) neredeyse hiçbir değişiklik olmadan
ortak bir bulut veritabanı (Turso) üzerinde çalışmasını sağlar.
"""
import json
import re
import urllib.error
import urllib.request


class TursoRow:
    """Hem row[0] indeks hem row['kolon'] isim erişimini destekler (sqlite3.Row benzeri)."""
    __slots__ = ("_cols", "_vals", "_map")

    def __init__(self, cols: list[str], vals: list):
        self._cols = cols
        self._vals = vals
        self._map = {c: v for c, v in zip(cols, vals)}

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._vals[key]
        return self._map[key]

    def get(self, key, default=None):
        return self._map.get(key, default)

    def keys(self):
        return self._cols

    def __iter__(self):
        return iter(self._vals)

    def __len__(self):
        return len(self._vals)

    def __repr__(self) -> str:
        return f"TursoRow({self._map!r})"


class TursoCursor:
    def __init__(self, cols: list[str], rows: list[list], lastrowid: int | None = None, rowcount: int = -1):
        self._cols = cols
        self._rows = [TursoRow(cols, r) for r in rows]
        self._idx = 0
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def fetchone(self):
        if self._idx >= len(self._rows):
            return None
        r = self._rows[self._idx]
        self._idx += 1
        return r

    def fetchall(self):
        if self._idx == 0:
            self._idx = len(self._rows)
            return self._rows
        rem = self._rows[self._idx :]
        self._idx = len(self._rows)
        return rem

    def __iter__(self):
        return iter(self._rows[self._idx :])


def _encode_arg(val) -> dict:
    if val is None:
        return {"type": "null"}
    if isinstance(val, bool):
        return {"type": "integer", "value": "1" if val else "0"}
    if isinstance(val, int):
        return {"type": "integer", "value": str(val)}
    if isinstance(val, float):
        return {"type": "float", "value": val}
    if isinstance(val, (bytes, bytearray)):
        import base64
        return {"type": "blob", "base64": base64.b64encode(bytes(val)).decode("ascii")}
    return {"type": "text", "value": str(val)}


def _decode_val(cell: dict):
    t = cell.get("type")
    if t == "null":
        return None
    if t == "integer":
        return int(cell["value"])
    if t == "float":
        return float(cell["value"])
    if t == "blob":
        import base64
        return base64.b64decode(cell["base64"])
    return cell.get("value")


_NAMED_PARAM_RE = re.compile(r":([A-Za-z_][A-Za-z0-9_]*)")


def _convert_params(sql: str, params) -> tuple[str, list[dict]]:
    """Hem ? (positional) hem :name (named dict) parametrelerini Turso formatına çevirir."""
    if not params:
        return sql, []
    if isinstance(params, dict):
        args = []
        # String literallerin içindeki :xxx ifadelerini bozmamak için basit parçalayıcı
        parts = re.split(r"('(?:''|[^'])*')", sql)
        out = []
        for i, part in enumerate(parts):
            if i % 2 == 1:
                out.append(part)
            else:
                def _repl(m):
                    k = m.group(1)
                    if k in params:
                        args.append(_encode_arg(params[k]))
                        return "?"
                    return m.group(0)
                out.append(_NAMED_PARAM_RE.sub(_repl, part))
        return "".join(out), args
    return sql, [_encode_arg(v) for v in params]


def _split_sql_statements(script: str) -> list[str]:
    stmts = []
    buf = []
    in_str = False
    i = 0
    n = len(script)
    while i < n:
        ch = script[i]
        if in_str:
            buf.append(ch)
            if ch == "'":
                if i + 1 < n and script[i + 1] == "'":
                    buf.append("'")
                    i += 1
                else:
                    in_str = False
        else:
            if ch == "-" and i + 1 < n and script[i + 1] == "-":
                while i < n and script[i] != "\n":
                    i += 1
                continue
            if ch == "'":
                in_str = True
                buf.append(ch)
            elif ch == ";":
                s = "".join(buf).strip()
                if s:
                    stmts.append(s)
                buf = []
            else:
                buf.append(ch)
        i += 1
    s = "".join(buf).strip()
    if s:
        stmts.append(s)
    return stmts


import http.client
import threading
import time
import urllib.parse

_TURSO_TLS_LOCAL = threading.local()


def _get_pooled_conn(scheme: str, host: str, port: int | None, timeout: int):
    pool = getattr(_TURSO_TLS_LOCAL, "conns", None)
    if pool is None:
        pool = {}
        _TURSO_TLS_LOCAL.conns = pool
    key = (scheme, host, port)
    conn = pool.get(key)
    if conn is None:
        if scheme == "https":
            conn = http.client.HTTPSConnection(host, port=port or 443, timeout=timeout)
        else:
            conn = http.client.HTTPConnection(host, port=port or 80, timeout=timeout)
        pool[key] = conn
    return conn


def _drop_pooled_conn(scheme: str, host: str, port: int | None) -> None:
    pool = getattr(_TURSO_TLS_LOCAL, "conns", None)
    if not pool:
        return
    conn = pool.pop((scheme, host, port), None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def normalize_turso_url(raw_url: str) -> str:
    u = (raw_url or "").strip().rstrip("/")
    if u.startswith("libsql://"):
        u = "https://" + u[len("libsql://") :]
    elif u.startswith("wss://"):
        u = "https://" + u[len("wss://") :]
    elif u.startswith("ws://"):
        u = "http://" + u[len("ws://") :]
    if not u.endswith("/v2/pipeline"):
        u = u + "/v2/pipeline"
    return u


class TursoConnection:
    def __init__(self, url: str, token: str, timeout: int = 20):
        self.pipeline_url = normalize_turso_url(url)
        parsed = urllib.parse.urlparse(self.pipeline_url)
        self._scheme = parsed.scheme or "https"
        self._host = parsed.hostname or ""
        self._port = parsed.port
        self._path = parsed.path or "/v2/pipeline"
        self.token = token.strip()
        self.timeout = timeout
        self.row_factory = None  # sqlite3 uyumluluk alanı

    def _send_batch(self, stmts: list[tuple[str, list[dict]]]) -> list[TursoCursor]:
        if not stmts:
            return []
        requests = []
        for sql, args in stmts:
            stmt_obj = {"sql": sql}
            if args:
                stmt_obj["args"] = args
            requests.append({"type": "execute", "stmt": stmt_obj})
        requests.append({"type": "close"})

        payload = json.dumps({"requests": requests}).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Connection": "keep-alive",
        }

        last_exc = None
        data = None
        for attempt in range(2):
            try:
                hconn = _get_pooled_conn(self._scheme, self._host, self._port, self.timeout)
                hconn.request("POST", self._path, body=payload, headers=headers)
                resp = hconn.getresponse()
                raw_bytes = resp.read()
                status = resp.status
                if status >= 400:
                    err_body = raw_bytes.decode("utf-8", errors="replace")[:300]
                    if status in (502, 503, 504) and attempt == 0:
                        _drop_pooled_conn(self._scheme, self._host, self._port)
                        last_exc = RuntimeError(f"Turso HTTP {status}: {err_body}")
                        time.sleep(0.25)
                        continue
                    raise RuntimeError(f"Turso HTTP {status}: {err_body}")
                data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
                last_exc = None
                break
            except (http.client.HTTPException, TimeoutError, OSError, urllib.error.URLError) as exc:
                _drop_pooled_conn(self._scheme, self._host, self._port)
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.2)
                    continue
                raise
        if last_exc is not None:
            raise last_exc

        results = (data or {}).get("results") or []
        cursors = []
        for item in results:
            if item.get("type") == "error":
                msg = (item.get("error") or {}).get("message", "Unknown Turso error")
                raise RuntimeError(f"Turso SQL hatası: {msg}")
            resp_obj = item.get("response") or {}
            if resp_obj.get("type") != "execute":
                continue
            res = resp_obj.get("result") or {}
            cols = [c.get("name", "") for c in (res.get("cols") or [])]
            raw_rows = res.get("rows") or []
            rows = [[_decode_val(cell) for cell in r] for r in raw_rows]
            lrid = res.get("last_insert_rowid")
            lastrowid = int(lrid) if lrid is not None else None
            rc = int(res.get("affected_row_count") or 0)
            cursors.append(TursoCursor(cols, rows, lastrowid=lastrowid, rowcount=rc))
        return cursors

    def execute_batch(self, queries: list[tuple[str, object]]) -> list[TursoCursor]:
        """Birden fazla farklı SQL sorgusunu tek HTTP Keep-Alive isteğinde çalıştırır."""
        batch = []
        for sql, params in queries:
            clean_sql, args = _convert_params(sql, params)
            batch.append((clean_sql, args))
        return self._send_batch(batch)

    def execute(self, sql: str, params=()) -> TursoCursor:
        # Turso bulut sunucusunda WAL pragma gerekmez / desteklenmeyebilir
        if re.match(r"^\s*PRAGMA\s+journal_mode\b", sql, re.I):
            return TursoCursor([], [])
        clean_sql, args = _convert_params(sql, params)
        cursors = self._send_batch([(clean_sql, args)])
        return cursors[0] if cursors else TursoCursor([], [])

    def executemany(self, sql: str, seq_of_params) -> TursoCursor:
        batch = []
        for params in seq_of_params:
            clean_sql, args = _convert_params(sql, params)
            batch.append((clean_sql, args))
        # Büyük listeleri 100'lük parçalar halinde gönder
        last = TursoCursor([], [])
        for i in range(0, len(batch), 100):
            cursors = self._send_batch(batch[i : i + 100])
            if cursors:
                last = cursors[-1]
        return last

    def executescript(self, script: str) -> None:
        stmts = []
        for s in _split_sql_statements(script):
            if re.match(r"^\s*PRAGMA\s+journal_mode\b", s, re.I):
                continue
            stmts.append((s, []))
        for i in range(0, len(stmts), 50):
            self._send_batch(stmts[i : i + 50])

    def commit(self) -> None:
        return

    def rollback(self) -> None:
        return

    def close(self) -> None:
        return

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False
