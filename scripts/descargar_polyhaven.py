"""Descarga recursos de Poly Haven (CC0) a una carpeta local durante el render.

Nunca se guardan en el repositorio: la carpeta de destino esta en .gitignore.

Uso:
    python3 scripts/descargar_polyhaven.py DESTINO hdri:studio_small_09:1k model:barrel_03:1k ...

Cada recurso queda en DESTINO/<id>/. Para un HDRI, el archivo es <id>.hdr;
para un modelo, <id>.gltf con su .bin y texturas al lado;
para una textura (tex:<id>:2k), color/normal/rugosidad/ao/altura.jpg.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request

API = "https://api.polyhaven.com/files/"
AGENTE = "rama-render-test/1.0"


def bajar(url, destino, md5=None):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    for intento in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=120) as r:
                datos = r.read()
            if md5 and hashlib.md5(datos).hexdigest() != md5:
                raise IOError("md5 no coincide para " + url)
            with open(destino, "wb") as f:
                f.write(datos)
            return
        except Exception as e:  # red inestable en el runner: reintentar
            print(f"  reintento {intento + 1} de {url}: {e}", flush=True)
            time.sleep(3 * (intento + 1))
    raise SystemExit("No se pudo bajar " + url)


def info(asset_id):
    req = urllib.request.Request(API + asset_id, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    destino = sys.argv[1]
    for pedido in sys.argv[2:]:
        tipo, asset_id, res = pedido.split(":")
        carpeta = os.path.join(destino, asset_id)
        d = info(asset_id)
        if tipo == "hdri":
            f = d["hdri"][res]["hdr"]
            bajar(f["url"], os.path.join(carpeta, asset_id + ".hdr"), f.get("md5"))
        elif tipo == "model":
            g = d["gltf"][res]["gltf"]
            bajar(g["url"], os.path.join(carpeta, asset_id + ".gltf"), g.get("md5"))
            for rel, f in g.get("include", {}).items():
                bajar(f["url"], os.path.join(carpeta, rel), f.get("md5"))
        elif tipo == "tex":  # textura PBR: <id>/<mapa>.jpg (color, normal GL, rugosidad, AO, altura)
            for mapa, nombre in (("Diffuse", "color"), ("nor_gl", "normal"), ("Rough", "rugosidad"),
                                 ("AO", "ao"), ("Displacement", "altura")):
                if mapa in d and res in d[mapa]:
                    f = d[mapa][res].get("jpg") or d[mapa][res].get("png")
                    ext = os.path.splitext(f["url"])[1]
                    bajar(f["url"], os.path.join(carpeta, nombre + ext), f.get("md5"))
        else:
            raise SystemExit("tipo desconocido: " + tipo)
        print(f"ok {tipo} {asset_id} ({res})", flush=True)


if __name__ == "__main__":
    main()
