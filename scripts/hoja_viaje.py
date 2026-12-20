"""Hoja de contacto de la ficha video03_bateria_viaje: una imagen por toma (vista_viaje/toma_tNN.png; las 2D, un cuadro
del mp4), 4 columnas, con id, segundos y tipo/lugar bajo cada cuadro.
Uso: python render/scripts/hoja_viaje.py"""
import json, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
R = Path(__file__).resolve().parents[2]
V = R / "videos" / "03_bateria_telefono"
FICHA = R / "render" / "escenas" / "fichas" / "video03_bateria_viaje.json"
SAL = V / "produccion" / "vista_viaje"
d = json.loads(FICHA.read_text(encoding="utf-8"))
SAL.mkdir(parents=True, exist_ok=True)
W, H, C = 480, 270, 24
fn = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
celdas, t = [], 0.0
for x in d["tomas"]:
    png = SAL / f"toma_{x['id']}.png"
    if "video" in x:
        mp4 = V / x["video"]
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{x['dur']/2:.2f}", "-i", str(mp4),
                        "-frames:v", "1", "-vf", "scale=640:360", str(png)], check=False)
        lbl = "2D " + Path(x["video"]).stem.split("_")[0]
    else:
        lbl = f"{x.get('tipo','')} {x.get('objetivo','')}"
    celdas.append((x["id"], t, t + x["dur"], lbl, png))
    t += x["dur"]
filas = (len(celdas) + 3) // 4
hoja = Image.new("RGB", (W * 4, (H + C) * filas), (0, 0, 0))
dd = ImageDraw.Draw(hoja)
for i, (id_, a, b, lbl, png) in enumerate(celdas):
    x0, y0 = (i % 4) * W, (i // 4) * (H + C)
    if png.exists():
        hoja.paste(Image.open(png).convert("RGB").resize((W, H), Image.LANCZOS), (x0, y0))
    else:
        dd.rectangle((x0, y0, x0 + W - 1, y0 + H - 1), outline=(120, 40, 40))
        dd.text((x0 + 10, y0 + 10), "SIN IMAGEN", font=fn, fill=(200, 80, 80))
    dd.text((x0 + 4, y0 + H + 3), f"{id_} {a:.1f}-{b:.1f} s {lbl}", font=fn, fill=(230, 230, 230))
hoja.save(V / "produccion" / "hoja_viaje.jpg", quality=88)
print(len(celdas), "tomas;", round(t, 1), "s")
