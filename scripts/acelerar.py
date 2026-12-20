"""Versión más rápida de un video ya montado: python acelerar.py CARPETA_PRODUCCION 1.25

La imagen no se recalcula (24 cuadros/s por 1.25 = 30 exactos, se conservan todos los cuadros). La voz se
acelera sin cambiar el tono y la música se vuelve a mezclar a su ritmo natural.
Lee final_1x.mp4 (si no existe, guarda ahí el final.mp4 actual) y deja final.mp4 y tiempos_rapido.json, en.srt.
"""
import json
import subprocess
import sys
from pathlib import Path

out, v = Path(sys.argv[1]), float(sys.argv[2])
base, final, audio = out / "final_1x.mp4", out / "final.mp4", out / "audio"
if not base.exists():
    final.rename(base)


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


# se cambian los tiempos sin recomprimir; h264_metadata corrige el ritmo anotado dentro del video
ff("-itsscale", 1 / v, "-i", base, "-map", "0:v", "-c", "copy", "-bsf:v", f"h264_metadata=tick_rate={48 * v:g}",
   "-video_track_timescale", 24 * v * 512, out / "_v.mp4")
n = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries",
                                 "stream=nb_read_packets", "-of", "csv=p=0", str(base)], text=True).strip().strip(","))
dur = n / (24 * v)
ent = ["-i", out / "_v.mp4", "-stream_loop", "-1", "-i", audio / "musica.wav"]
voces = [(i, w) for i, w in (("eng", "narracion.wav"), ("spa", "narracion_es.wav")) if (audio / w).exists()]
f = [f"[1:a]aresample=48000,volume=0.45,asplit={len(voces)}" + "".join(f"[m{i}]" for i in range(len(voces)))]
pistas = []
for i, (idioma, w) in enumerate(voces):
    ent += ["-i", audio / w]
    f += [f"[{i + 2}:a]aresample=48000,rubberband=tempo={v}:pitchq=quality,aformat=channel_layouts=stereo,"
          f"volume=1.5,apad,asplit[v{i}][k{i}]",
          f"[m{i}][k{i}]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[d{i}]",
          f"[v{i}][d{i}]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,"
          f"aresample=48000,afade=t=out:st={dur - 0.35:.3f}:d=0.35[a{i}]"]
    pistas += ["-map", f"[a{i}]", f"-metadata:s:a:{i}", f"language={idioma}"]
ff(*ent, "-filter_complex", ";".join(f), "-map", "0:v", *pistas, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
   "-t", f"{dur:.3f}", "-movflags", "+faststart", final)
(out / "_v.mp4").unlink()
for s, srt in (("", "en.srt"), ("_es", "es.srt")):
    p = audio / f"tiempos{s}.json"
    if p.exists():
        t = json.loads(p.read_text(encoding="utf-8"))
        t["total"] = dur
        for ln in t["lineas"]:
            ln["t"], ln["fin"] = round(ln["t"] / v, 3), round(ln["fin"] / v, 3)
        q = out / f"tiempos{s}_rapido.json"
        q.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
        subprocess.run([sys.executable, Path(__file__).with_name("subtitulos.py"), q, out / srt], check=True)
m = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries",
                                 "stream=nb_read_packets", "-of", "csv=p=0", str(final)], text=True).strip().strip(","))
assert m == n, f"se perdieron cuadros: {m} de {n}"
print(f"{n} cuadros, {dur:.1f} s")
