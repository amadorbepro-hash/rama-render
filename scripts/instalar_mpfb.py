"""Carga los paquetes CC0 de MakeHuman en MPFB (correr dentro de Blender, en segundo plano).

    blender -b -P scripts/instalar_mpfb.py -- paquete1.zip paquete2.zip
"""
import sys

import addon_utils
import bpy

addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
for z in sys.argv[sys.argv.index("--") + 1:]:
    print(z, bpy.ops.mpfb.load_pack(filepath=z), flush=True)
bpy.ops.wm.save_userpref()
