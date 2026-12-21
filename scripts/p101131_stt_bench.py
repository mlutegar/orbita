"""P10.1.13.1 - benchmark do Whisper LOCAL real com fala sintética (SAPI pt-BR). Sem rede (modelo já em disco).
Uso: python scripts/p101131_stt_bench.py <pasta com .wav> [modelo ...]"""
import glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cw.obrain import voice as V
folder = sys.argv[1]
models = sys.argv[2:] or ["base"]
for m in models:
    V.LocalWhisperEngine.MODEL = m
    e = V.LocalWhisperEngine()
    ok, why = e.available()
    print(f"== modelo {m}: disponível={ok} {why}")
    if not ok:
        continue
    for i, f in enumerate(sorted(glob.glob(os.path.join(folder, "*.wav")))):
        a, dur = V.read_wav_pcm(f)
        t = time.time(); txt = e.run(a, f, "pt"); el = time.time() - t
        print(f"  {os.path.basename(f)} {dur:.1f}s áudio -> {el:.1f}s ({el/dur:.2f}x){' [carga do modelo incluída]' if i == 0 else ''}\n    ORIGINAL: {txt}\n    AJUSTADO: {V.adjust(txt)}")
