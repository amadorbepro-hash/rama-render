"""Prueba local: arma camion_v2 con perfil estudio y saca cuadros sueltos a baja resolución."""
import sys, os, time, traceback
import bpy
ESC = r"C:\Users\USER\Desktop\Proyecto Rama\render\escenas"
sys.path.append(ESC)
args = sys.argv[sys.argv.index("--") + 1:]
salida, segundos = args[0], [float(x) for x in args[1].split(",")]
pct = int(args[2]) if len(args) > 2 else 25
log = open(os.path.join(salida, "log.txt"), "w", encoding="utf-8")
sys.stdout = sys.stderr = log
try:
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    import camion_v2, render_camion_30s as R
    t0 = time.time()
    sc = camion_v2.armar(r"C:\Users\USER\Desktop\Proyecto Rama\videos\01_camion_basura\assets")
    camion_v2.anclas(os.path.join(salida, "anclas.json"))
    print("anclas listas", flush=True)
    R.aplicar_perfil(sc, "estudio")
    print("armado", round(time.time() - t0), "s", flush=True)
    sc.eevee.taa_render_samples = 8
    sc.render.resolution_percentage = pct
    sc.render.image_settings.file_format = "JPEG"
    marcas = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    for t in segundos:
        f = camion_v2.s(t)
        sc.frame_set(f)
        sc.camera = [m for m in marcas if m.frame <= f][-1].camera
        sc.render.filepath = os.path.join(salida, f"t{t:06.2f}.jpg")
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print("cuadro", t, sc.camera.name, round(time.time() - t1, 1), "s", flush=True)
except Exception:
    traceback.print_exc()
log.close()
