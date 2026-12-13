"""Órbita P1.3 — vigia leve do event loop (independente do loop).

Problema que resolve: quando o backend "trava" (loop ocupado por trabalho síncrono, subprocesso, disco), hoje nada registra
ONDE ficou preso, e a evidência some quando o app é reiniciado. Este vigia:

  * uma tarefa no loop só carimba o horário a cada `interval` s (custo desprezível) e mede o atraso real do loop;
  * uma THREAD separada (não depende do loop) confere o carimbo; se o loop passar de `stall_s` sem responder, grava a pilha de
    TODAS as threads em `<dados>/diag/loop-stall-*.txt` (só nomes de arquivo/função/linha — sem variáveis nem conteúdo);
  * guarda p50/p95/máx dos atrasos recentes para `/api/health/loop`.

NUNCA reinicia nada, nunca mata processo e não toca em sessões: só observa e preserva evidência. Evidências antigas são
apagadas (máx. `keep`), então não enche o disco.
"""
import asyncio
import collections
import os
import sys
import threading
import time
import traceback


class LoopMonitor:
    def __init__(self, diag_dir, interval=1.0, stall_s=5.0, keep=20, window=300, clock=time.monotonic):
        self.diag_dir, self.interval, self.stall_s, self.keep = diag_dir, interval, stall_s, keep
        self._clock = clock
        self._lags = collections.deque(maxlen=window)         # atraso (s) das últimas `window` amostras
        self._beat = clock()
        self._beat_wall = time.time()
        self._stop = threading.Event()
        self._thread = None
        self._task = None
        self._dumped_for = None                                # carimbo já registrado (um arquivo por travamento)
        self.stalls = 0
        self.max_lag = 0.0
        self.last_stall_file = ""

    # -- no loop -----------------------------------------------------------------
    async def _run(self):
        while True:
            t0 = self._clock()
            await asyncio.sleep(self.interval)
            lag = max(0.0, self._clock() - t0 - self.interval)
            self._lags.append(lag)
            self.max_lag = max(self.max_lag, lag)
            self._beat, self._beat_wall = self._clock(), time.time()

    def start(self, loop=None):
        loop = loop or asyncio.get_event_loop()
        self._beat = self._clock()
        self._task = loop.create_task(self._run())
        self._thread = threading.Thread(target=self._watch, name="loop-watchdog", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._task is not None:
            self._task.cancel()

    # -- fora do loop --------------------------------------------------------------
    def _watch(self):
        while not self._stop.wait(max(0.5, self.interval)):
            stuck = self._clock() - self._beat
            if stuck >= self.stall_s and self._dumped_for != self._beat:
                self._dumped_for = self._beat
                self.stalls += 1
                try:
                    self.last_stall_file = self._dump(stuck)
                except Exception:  # noqa: BLE001  o vigia nunca derruba nada
                    pass

    def _dump(self, stuck):
        os.makedirs(self.diag_dir, exist_ok=True)
        name = os.path.join(self.diag_dir, "loop-stall-%s.txt" % time.strftime("%Y%m%d-%H%M%S"))
        names = {t.ident: t.name for t in threading.enumerate()}
        lines = ["event loop sem responder há %.1f s (limite %.1f s) — pid %d" % (stuck, self.stall_s, os.getpid()),
                 "só funções/arquivos/linhas; sem conteúdo de conversas", ""]
        for ident, frame in sys._current_frames().items():
            lines.append("--- thread %s (%s)" % (names.get(ident, "?"), ident))
            for fs in traceback.extract_stack(frame)[-14:]:
                lines.append("  %s:%d in %s" % (os.path.basename(fs.filename), fs.lineno, fs.name))
        with open(name, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        self._prune()
        return name

    def _prune(self):
        try:
            files = sorted(f for f in os.listdir(self.diag_dir) if f.startswith("loop-stall-"))
            for f in files[:-self.keep]:
                os.remove(os.path.join(self.diag_dir, f))
        except OSError:
            pass

    # -- leitura -------------------------------------------------------------------
    def snapshot(self):
        lags = sorted(self._lags)

        def pct(q):
            return round(lags[min(len(lags) - 1, int(len(lags) * q))] * 1000, 1) if lags else 0.0
        return {"samples": len(lags), "p50_ms": pct(0.5), "p95_ms": pct(0.95),
                "max_recent_ms": round((lags[-1] if lags else 0.0) * 1000, 1),
                "max_since_start_ms": round(self.max_lag * 1000, 1),
                "stalls": self.stalls, "last_stall_file": os.path.basename(self.last_stall_file),
                "since_beat_s": round(self._clock() - self._beat, 2), "stall_limit_s": self.stall_s}
