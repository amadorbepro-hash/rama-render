"""Descarga modelos de Sketchfab durante el render. Nunca se guardan en el repositorio.

Regla del canal: solo licencias CC0, CC-BY o CC-BY-SA. El script revisa la
licencia de cada modelo antes de bajarlo y se detiene si no es una de esas.

El token se lee de la variable de entorno SKETCHFAB_API_TOKEN (secreto de
GitHub). El script nunca lo imprime.

Uso:
    python3 scripts/descargar_sketchfab.py DESTINO UID1 UID2 ...

Cada modelo queda en DESTINO/<uid>/ (gltf + texturas) junto con creditos.txt.
"""
import io
import json
import os
import sys
import time
import urllib.request
import zipfile

API = "https://api.sketchfab.com/v3/models/"
LICENCIAS_OK = {"cc0", "by", "by-sa"}
AGENTE = "rama-render/1.0"


def pedir(url, token=None, timeout=120):
    headers = {"User-Agent": AGENTE}
    if token:
        headers["Authorization"] = "Token " + token
    for intento in range(4):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # red inestable en el runner: reintentar
            # Nunca imprimir headers: llevan el token.
            print(f"  reintento {intento + 1}: {type(e).__name__}", flush=True)
            time.sleep(3 * (intento + 1))
    raise SystemExit("No se pudo bajar " + url.split("?")[0])


def main():
    token = os.environ.get("SKETCHFAB_API_TOKEN")
    if not token:
        raise SystemExit("Falta el secreto SKETCHFAB_API_TOKEN")
    destino = sys.argv[1]
    for uid in sys.argv[2:]:
        uid = uid.strip()
        if not uid:
            continue
        m = json.loads(pedir(API + uid))
        lic = (m.get("license") or {}).get("slug")
        if lic not in LICENCIAS_OK:
            raise SystemExit(f"{uid}: licencia '{lic}' no permitida por la regla del canal")
        print(f"{uid}: {m['name']} | {m['user']['displayName']} | {lic}", flush=True)

        enlaces = json.loads(pedir(API + uid + "/download", token))
        url = (enlaces.get("gltf") or {}).get("url")
        if not url:
            raise SystemExit(f"{uid}: no hay descarga gltf")
        datos = pedir(url, timeout=600)  # URL firmada temporal, sin token
        carpeta = os.path.join(destino, uid)
        os.makedirs(carpeta, exist_ok=True)
        zipfile.ZipFile(io.BytesIO(datos)).extractall(carpeta)

        with open(os.path.join(carpeta, "creditos.txt"), "w", encoding="utf-8") as f:
            f.write(
                f"\"{m['name']}\" by {m['user']['displayName']} "
                f"(https://sketchfab.com/{m['user']['username']}), "
                f"licensed under {m['license']['fullName']} "
                f"({m['license']['url']}). Source: https://sketchfab.com/3d-models/{uid}\n"
            )
        print(f"  listo: {len(datos) / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
