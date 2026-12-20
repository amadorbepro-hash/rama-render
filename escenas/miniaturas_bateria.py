"""Fotos de las miniaturas del video 03 en Cycles, en la PC (CPU). 1 unidad = 1 cm.

    blender -b -P escenas/miniaturas_bateria.py -- SALIDA "A B C" PORCENTAJE MUESTRAS
A: teléfono en despiece (fondo transparente) · B: en la almohada, de mañana · C: en la bandeja del avión
D: en la almohada, de noche, junto a alguien dormido · E: la batería sola, reventando (reemplazan a B y C)
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

SAL, CUALES, PCT, MUE = sys.argv[sys.argv.index("--") + 1:][:4]
L, W = 15.4, 7.4


def limpia():
    bpy.ops.wm.read_homefile(use_empty=True)   # conserva la extensión MPFB (personaje)
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("w")
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(MUE)
    sc.cycles.use_denoising = True
    sc.cycles.volume_step_rate = 2
    sc.cycles.sample_clamp_indirect = 4
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.resolution_percentage = int(PCT)
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        pass
    return sc


def mundo(sc, color, fuerza):
    sc.world.use_nodes = True
    b = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    b.inputs[0].default_value, b.inputs[1].default_value = (*color, 1), fuerza


def mat(n, color, metal=0.0, rug=0.4, emi=None, fuerza=0.0, **extra):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rug
    if emi:
        b.inputs["Emission Color"].default_value = (*emi, 1)
        b.inputs["Emission Strength"].default_value = fuerza
    for k, v in extra.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m


def _nodo(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def brasa(n, fuerza=9.0, escala=0.5, base=(0.02, 0.015, 0.012)):
    """Material oscuro con zonas al rojo vivo."""
    m = mat(n, base, 0.2, 0.6)
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tc, no, cr = _nodo(nt, "ShaderNodeTexCoord"), _nodo(nt, "ShaderNodeTexNoise"), _nodo(nt, "ShaderNodeValToRGB")
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = escala, 6
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    nt.links.new(no.outputs["Fac"], cr.inputs[0])
    e = cr.color_ramp.elements
    e[0].position, e[0].color = 0.36, (0.25, 0.01, 0.0, 1)
    e[1].position, e[1].color = 0.66, (1.0, 0.62, 0.16, 1)
    x = e.new(0.5)
    x.color = (1.0, 0.16, 0.01, 1)
    nt.links.new(cr.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = fuerza
    return m


def contorno(w, l, r, seg=14):
    p = []
    for cx, cy, a0 in ((w / 2 - r, l / 2 - r, 0), (-w / 2 + r, l / 2 - r, 90), (-w / 2 + r, -l / 2 + r, 180),
                       (w / 2 - r, -l / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            p.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return p


def placa(n, w, l, h, r, m, pos=(0, 0, 0), bisel=0.0, cortes=0, forma=None, padre=None, uv=False):
    """Placa de esquinas redondas, con base en z=0; `forma(x, y, z)` la deforma."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0)) for x, y in contorno(w, l, r)]
    f = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in res["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bisel:
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6],
                        offset=bisel, segments=5, profile=0.5, affect="EDGES")
    for k in range(1, cortes):
        for eje, t in ((1, l), (0, w)):
            no = Vector((1, 0, 0)) if eje == 0 else Vector((0, 1, 0))
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                   plane_co=no * (-t / 2 + t * k / cortes), plane_no=no)
    if uv:
        u = bm.loops.layers.uv.new("UVMap")
        for fa in bm.faces:
            for lo in fa.loops:
                lo[u].uv = (lo.vert.co.x / w + 0.5, lo.vert.co.y / l + 0.5)
    if forma:
        for v in bm.verts:
            v.co = Vector(forma(*v.co))
    me = bpy.data.meshes.new(n)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(n, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    with bpy.context.temp_override(object=o, active_object=o, selected_editable_objects=[o], selected_objects=[o]):
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35)) if hasattr(bpy.ops.object, "shade_auto_smooth") else None
    o.location = pos
    o.parent = padre
    return o


def vacio(n, pos=(0, 0, 0), giro=(0, 0, 0)):
    o = bpy.data.objects.new(n, None)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = pos, [math.radians(a) for a in giro]
    return o


def tubo(n, puntos, r, m, padre=None):
    c = bpy.data.curves.new(n, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", r, 6, 24
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(puntos) - 1)
    for b, p in zip(s.bezier_points, puntos):
        b.co = p
        b.handle_left_type = b.handle_right_type = "AUTO"
    o = bpy.data.objects.new(n, c)
    bpy.context.scene.collection.objects.link(o)
    c.materials.append(m)
    o.parent = padre
    return o


def area(n, pos, mira, tam, fuerza, color=(1, 1, 1)):
    d = bpy.data.lights.new(n, "AREA")
    d.size, d.energy, d.color = tam, fuerza, color
    o = bpy.data.objects.new(n, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    return o


def punto(pos, fuerza, color, r=0.6):
    d = bpy.data.lights.new("p", "POINT")
    d.energy, d.color, d.shadow_soft_size = fuerza, color, r
    o = bpy.data.objects.new("p", d)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos


def camara(sc, pos, mira, lente, f=None, foco=None, dx=0.0, dy=0.0):
    d = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", d)
    sc.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    d.lens, d.clip_end, d.shift_x, d.shift_y = lente, 5000, dx, dy
    if f:
        d.dof.use_dof, d.dof.aperture_fstop = True, f
        d.dof.focus_distance = (Vector(foco or mira) - Vector(pos)).length
    sc.camera = o


def humo(pos, ancho, alto, densidad=0.35, color=(0.8, 0.8, 0.82), inclina=0.25, semilla=0.0):
    """Columna de humo volumétrica que se ensancha al subir."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.scale = (ancho * 2, ancho * 2, alto)
    o.location = (pos[0], pos[1], pos[2] + alto / 2)
    m = bpy.data.materials.new("humo")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    sal, vol = _nodo(nt, "ShaderNodeOutputMaterial"), _nodo(nt, "ShaderNodeVolumePrincipled")
    nt.links.new(vol.outputs[0], sal.inputs["Volume"])
    vol.inputs["Color"].default_value = (*color, 1)
    vol.inputs["Anisotropy"].default_value = 0.2
    tc, sp = _nodo(nt, "ShaderNodeTexCoord"), _nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])

    def ma(op, a, b=None):
        n = _nodo(nt, "ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    u = ma("ADD", sp.outputs["Z"], 0.5)                      # 0 abajo, 1 arriba
    mp = _nodo(nt, "ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (ancho * 2, ancho * 2, alto)
    mp.inputs["Location"].default_value = (semilla, 0, 0)
    n1, n2 = _nodo(nt, "ShaderNodeTexNoise"), _nodo(nt, "ShaderNodeTexNoise")
    for nn, es, de in ((n1, 1.1 / ancho * 1.6, 2), (n2, 5.5 / ancho, 7)):
        nn.inputs["Scale"].default_value, nn.inputs["Detail"].default_value = es, de
        nt.links.new(mp.outputs[0], nn.inputs["Vector"])
    s1 = _nodo(nt, "ShaderNodeSeparateColor")
    nt.links.new(n1.outputs["Color"], s1.inputs[0])
    vaiven = lambda c: ma("MULTIPLY", ma("SUBTRACT", c, 0.5), ma("MULTIPLY", u, 0.7))  # noqa: E731
    x = ma("SUBTRACT", ma("ADD", sp.outputs["X"], vaiven(s1.outputs[0])), ma("MULTIPLY", u, inclina * 0.5))
    y = ma("ADD", sp.outputs["Y"], vaiven(s1.outputs[1]))
    r = ma("SQRT", ma("ADD", ma("MULTIPLY", x, x), ma("MULTIPLY", y, y)))
    radio = ma("ADD", 0.05, ma("MULTIPLY", ma("POWER", u, 0.75), 0.27))
    perfil = ma("SUBTRACT", 1.0, ma("DIVIDE", r, radio))
    d = ma("ADD", perfil, ma("MULTIPLY", ma("SUBTRACT", n2.outputs["Fac"], 0.53), 2.6))
    d = ma("MINIMUM", ma("MAXIMUM", ma("MULTIPLY", d, 1.8), 0.0), 1.0)
    d = ma("MULTIPLY", d, ma("MINIMUM", ma("MULTIPLY", ma("SUBTRACT", 1.0, u), 3.0), 1.0))
    d = ma("MULTIPLY", d, ma("MAXIMUM", ma("LESS_THAN", r, radio), ma("GREATER_THAN", perfil, -0.8)))
    nt.links.new(ma("MULTIPLY", d, densidad), vol.inputs["Density"])
    o.data.materials.append(m)
    return o


def chispas(pos, n, rad, semilla=3, arriba=1.0, r0=0.03):
    rnd = random.Random(semilla)
    m = mat("chispa", (0, 0, 0), emi=(1.0, 0.42, 0.06), fuerza=45)
    for _ in range(n):
        a, e = rnd.uniform(0, 6.283), rnd.uniform(0.1, 1.35)
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e) * arriba))
        t = rad * rnd.random() ** 0.7
        p = Vector(pos) + d * t + Vector((0, 0, -0.018 * t * t))
        largo = rnd.uniform(0.15, 0.8) * (0.4 + t / rad)
        c = tubo("chispa", [p, p + d * largo], rnd.uniform(0.4, 1.0) * r0, m)
        c.visible_shadow = False


def pantalla_img(archivo="_pantalla.png"):
    ruta = os.path.join(SAL, archivo)
    i = bpy.data.images.load(ruta)
    m = bpy.data.materials.new("pantalla")
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    t = _nodo(nt, "ShaderNodeTexImage", image=i)
    nt.links.new(t.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.6
    b.inputs["Base Color"].default_value = (0.005, 0.005, 0.008, 1)
    b.inputs["Roughness"].default_value = 0.08
    b.inputs["Specular IOR Level"].default_value = 0.12
    return m


def materiales():
    return dict(
        titanio=mat("titanio", (0.50, 0.52, 0.56), 1.0, 0.28), negro=mat("negro", (0.008, 0.008, 0.01), 0.0, 0.08),
        chasis=mat("chasis", (0.10, 0.11, 0.13), 0.9, 0.42), placa=mat("pcb", (0.012, 0.075, 0.055), 0.1, 0.35),
        chip=mat("chip", (0.02, 0.02, 0.024), 0.2, 0.3), oro=mat("oro", (0.95, 0.60, 0.22), 1.0, 0.25),
        bolsa=mat("bolsa", (0.62, 0.64, 0.68), 1.0, 0.30), cobre=mat("cobre", (0.90, 0.38, 0.17), 1.0, 0.27),
        grafito=mat("grafito", (0.025, 0.026, 0.03), 0.4, 0.5), alu=mat("alu", (0.78, 0.80, 0.84), 1.0, 0.24),
        blanco=mat("blanco", (0.85, 0.86, 0.88), 0.0, 0.4), cable=mat("cable", (0.88, 0.89, 0.91), 0.0, 0.42))


def telefono(M, R, levanta=2.2, dorso=False):
    """Teléfono enchufado con la pantalla empujada hacia arriba por la batería hinchada (extremo +Y abierto)."""
    placa("base", W, L, 0.62, 1.15, M["titanio"], bisel=0.16, padre=R)
    placa("hueco", W - 0.45, L - 0.45, 0.04, 0.95, M["chasis"], (0, 0, 0.61), padre=R)
    rnd = random.Random(5)
    placa("pcb", W - 0.9, 3.4, 0.12, 0.4, M["placa"], (0, 5.2, 0.64), padre=R)
    for _ in range(11):
        placa("chip", rnd.uniform(0.5, 1.3), rnd.uniform(0.4, 1.0), 0.12, 0.05, rnd.choice([M["chip"], M["chip"], M["bolsa"], M["oro"]]),
              (rnd.uniform(-2.5, 2.5), rnd.uniform(4.0, 6.3), 0.76), bisel=0.02, padre=R)

    # bolsa hinchada: abombada, arrugada, con una rajadura al rojo
    def infla(x, y, z):
        u = max(0, 1 - (abs(x) / 2.95) ** 2.6) * max(0, 1 - (abs(y) / 4.4) ** 3)
        arr = 0.07 * math.sin(3.1 * x + 1.7 * math.sin(1.3 * y)) * math.sin(1.9 * y + x) * (1 - u * 0.5)
        t = max(0.0, (y - 1.0 + L / 2) / L)   # el techo de la bolsa queda justo debajo de la pantalla
        return x, y, (z / 0.42 * (0.06 + 0.80 * levanta * t ** 1.5) * u ** 0.45 + arr * 0.5 * (z > 0.2) * t)
    placa("bolsa", 5.9, 8.8, 0.42, 0.35, M["bolsa"], (0, -1.0, 0.66), cortes=34, forma=infla, padre=R)
    placa("brasa", 6.3, 8.6, 0.10, 0.4, brasa("brasa_l", 2.6, 0.6), (0, -0.6, 0.67), padre=R)
    placa("brasa", 6.0, 2.6, 0.5, 0.3, brasa("brasa_b", 2.8, 0.9), (0, 3.6, 0.75), cortes=10, padre=R,
          forma=lambda x, y, z: (x, y + 0.25 * math.sin(2.3 * x), z * (1.5 + 0.6 * math.sin(4 * x))))
    # capas que asoman por la rotura
    for k in range(7):
        placa("capa", 5.0, 2.4, 0.035, 0.1, [M["cobre"], M["grafito"], M["alu"]][k % 3], (0, 3.5, 0.8 + 0.13 * k), cortes=12, padre=R,
              forma=lambda x, y, z, k=k: (x, y, z + 0.10 * k * max(0, y + 1.2) ** 1.5 * 0.5 + 0.10 * math.sin(2.2 * x + k)))

    def sube(x, y, z):
        t = (y + L / 2) / L
        return x, y - 0.9 * t ** 2 * levanta / 5, z + levanta * t ** 1.5 + 0.10 * math.sin(math.pi * (x / W + 0.5)) * t
    placa("cristal", W - 0.06, L - 0.06, 0.16, 1.12, M["negro"], (0, 0, 0.68), bisel=0.05, cortes=30, forma=sube, padre=R)
    placa("imagen", W - 0.42, L - 0.42, 0.006, 0.95, pantalla_img(), (0, 0, 0.846), cortes=30, forma=sube, padre=R, uv=True)
    # conector y cable
    placa("usb", 1.05, 1.0, 0.42, 0.2, M["alu"], (0, -L / 2 - 0.3, 0.10), bisel=0.08, padre=R)
    placa("usb2", 1.25, 2.3, 0.62, 0.3, M["cable"], (0, -L / 2 - 1.8, 0.0), bisel=0.14, padre=R)


def escena_a(sc):
    sc.render.film_transparent = True
    mundo(sc, (0.10, 0.13, 0.22), 0.35)
    M = materiales()
    R = vacio("R", giro=(0, 0, 0))
    z = 0.0
    placa("dorso", W, L, 0.62, 1.15, M["titanio"], (0, 0, z), bisel=0.18, padre=R)
    placa("hueco", W - 0.5, L - 0.5, 0.04, 0.95, M["chasis"], (0, 0, z + 0.60), padre=R)
    placa("pcb", W - 1.0, 3.8, 0.12, 0.4, M["placa"], (0, 5.1, z + 0.64), padre=R)
    rnd = random.Random(5)
    for _ in range(16):
        placa("chip", rnd.uniform(0.4, 1.4), rnd.uniform(0.4, 1.1), 0.14, 0.05,
              rnd.choice([M["chip"], M["chip"], M["bolsa"], M["oro"]]), (rnd.uniform(-2.5, 2.5), rnd.uniform(3.8, 6.4), z + 0.76),
              bisel=0.02, padre=R)
    placa("bolsa", 5.9, 9.0, 0.30, 0.3, M["bolsa"], (0, -1.6, z + 0.64), bisel=0.1, padre=R)
    calor = brasa("sep", 1.9, 0.42, (0.25, 0.04, 0.01))
    z = 2.5
    for k, (m, h) in enumerate(((M["cobre"], 0.10), (M["grafito"], 0.16), (calor, 0.07), (M["grafito"], 0.16), (M["alu"], 0.10))):
        onda = lambda x, y, zz, k=k: (x, y, zz + 0.06 * math.sin(0.7 * y + k) * math.sin(0.5 * x))  # noqa: E731
        placa(f"capa{k}", 6.0, 10.0, h, 0.25, m, (0, -1.2, z), cortes=14, forma=onda, padre=R)
        z += 1.15
    z += 1.0
    placa("cristal", W, L, 0.16, 1.15, M["negro"], (0, 0, z), bisel=0.05, padre=R)
    placa("imagen", W - 0.4, L - 0.4, 0.006, 0.98, pantalla_img(), (0, 0, z + 0.165), padre=R, uv=True)
    punto((0, -1.2, 4.75), 260, (1, 0.35, 0.06), 1.2)
    punto((3.4, -7.4, 4.8), 160, (1, 0.35, 0.06), 0.8)
    area("cla", (26, -8, 22), (0, 0, 4), 12, 14000, (1, 0.97, 0.93))
    area("rim", (-22, 16, 14), (0, 0, 4), 12, 16000, (0.45, 0.65, 1))
    area("bajo", (20, 8, -4), (0, 0, 4), 12, 5000, (0.5, 0.65, 1))
    chispas((0, -1.5, 4.9), 34, 11, r0=0.035, arriba=0.5)
    camara(sc, (25, -30, 22), (0, 0, 4.6), 54, dx=-0.20, dy=-0.02)


def suelo_tela(lx, ly, alto, m, nombre="tela", res=220, semilla=1.0):
    from mathutils import noise
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=0.5)
    for v in bm.verts:
        x, y = v.co.x * lx, v.co.y * ly
        u = max(0.0, 1 - abs(2 * x / lx) ** 4) * max(0.0, 1 - abs(2 * y / ly) ** 4)
        z = alto * u ** 0.42
        lej = min(1.0, max(0.0, (math.hypot(x / 7.5, y / 11) - 0.75) / 0.8))
        p = Vector((x * 0.055 + semilla, y * 0.055, 0))
        plie = abs(noise.noise(p * 1.4 + Vector((noise.noise(p * 2) * 1.5, 0, 0))))
        z += lej * ((0.5 - plie) ** 3 * 4.0 + 0.35 * noise.noise(p * 1.6)) - 1.2 * (1 - lej)
        v.co = (x, y, z)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def escena_b(sc):
    mundo(sc, (0.70, 0.84, 1.0), 0.95)
    M = materiales()
    tela = mat("tela", (0.93, 0.93, 0.94), 0.0, 0.9, Sheen_Weight=0.3)
    suelo_tela(66, 40, 9.0, tela)
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -1))
    bpy.context.object.data.materials.append(mat("sabana", (0.25, 0.50, 0.80), 0, 0.9))
    bpy.ops.mesh.primitive_plane_add(size=800, location=(0, 190, 0), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(mat("pared", (0.50, 0.72, 0.95), 0, 0.9))
    R = vacio("R", (6.0, -1.0, 8.75), (2, 0, 58))
    telefono(M, R, levanta=3.6)
    tubo("cable", [(0, -L / 2 - 2.9, 0.31), (0.4, -L / 2 - 6, 0.5), (3, -L / 2 - 11, 0.2), (9, -L / 2 - 16, -1.5), (14, -60, -7)],
         0.20, M["cable"], R)
    d = bpy.data.lights.new("sol", "SUN")
    d.energy, d.angle, d.color = 5.0, math.radians(4), (1, 0.93, 0.82)
    s = bpy.data.objects.new("sol", d)
    sc.collection.objects.link(s)
    s.rotation_euler = (math.radians(48), math.radians(18), math.radians(35))
    R2 = R.matrix_world
    bpy.context.view_layer.update()
    boca = R.matrix_world @ Vector((0, 4.4, 2.2))
    punto(R.matrix_world @ Vector((0, 6.8, 1.9)), 900, (1, 0.32, 0.05), 0.8)
    punto(R.matrix_world @ Vector((3.0, 3.5, 1.9)), 350, (1, 0.32, 0.05), 0.6)
    chispas(boca, 46, 12, r0=0.05)
    humo(boca + Vector((-0.5, 1.0, -0.4)), 8, 24, 0.75, (0.62, 0.62, 0.66), inclina=0.5)
    camara(sc, (10, -35, 25), (0.2, -0.5, 11.2), 42, f=5.6, foco=tuple(R.location), dx=-0.05)
    del R2


def escena_c(sc):
    mundo(sc, (0.75, 0.85, 1.0), 0.8)
    M = materiales()
    plast = mat("plastico", (0.80, 0.81, 0.83), 0, 0.45)
    pared = mat("pared", (0.78, 0.80, 0.83), 0, 0.6)
    asiento = mat("asiento", (0.02, 0.09, 0.30), 0, 0.65)
    # bandeja
    placa("bandeja", 42, 27, 1.4, 2.5, plast, (0, 0, -1.4), bisel=0.4)
    placa("rebaje", 39.4, 24.4, 0.05, 2.0, mat("rebaje", (0.70, 0.72, 0.75), 0, 0.5), (0, 0, 0.0))
    # respaldo de adelante, de tela, con bolsillo
    r = placa("respaldo", 46, 64, 9, 7, asiento, bisel=2.8)
    r.rotation_euler, r.location = (math.radians(84), 0, 0), (0, 24, 12)
    b = placa("bolsillo", 40, 20, 1.2, 2, mat("bolsillo", (0.012, 0.05, 0.18), 0, 0.7), bisel=0.4)
    b.rotation_euler, b.location = (math.radians(84), 0, 0), (0, 15.2, 4)
    # pared con ventanas ovaladas a la derecha
    cielo = mat("cielo", (0, 0, 0), emi=(0.42, 0.70, 1.0), fuerza=2.6)
    P = vacio("P", (27, 0, 0), (0, -90, 0))
    placa("muro", 160, 260, 1, 2, pared, (30, 20, -1), padre=P)
    for y in (6, 52, -40):
        placa("marco", 33, 24, 0.9, 8.5, plast, (20, y, 0), bisel=0.4, padre=P)
        placa("vidrio", 26, 17.5, 0.2, 6.8, cielo, (20, y, 0.85), padre=P)
        placa("borde", 27.4, 18.9, 0.5, 7.5, mat("borde", (0.35, 0.37, 0.40), 0, 0.5), (20, y, 0.45), bisel=0.1, padre=P)
    R = vacio("R", (1.5, -1.0, 0.05), (0, 0, 52))
    telefono(M, R, levanta=3.4)
    d = bpy.data.objects.get("usb"), bpy.data.objects.get("usb2")
    for o in d:
        o.hide_render = True
    area("luz", (-30, -40, 60), (0, 0, 0), 40, 60000, (1, 0.97, 0.92))
    area("vent", (30, 4, 27), (0, 0, 0), 16, 16000, (0.75, 0.88, 1))
    bpy.context.view_layer.update()
    boca = R.matrix_world @ Vector((0, 4.4, 2.2))
    punto(R.matrix_world @ Vector((0, 6.8, 1.9)), 900, (1, 0.32, 0.05), 0.8)
    punto(R.matrix_world @ Vector((3.0, 3.5, 1.9)), 350, (1, 0.32, 0.05), 0.6)
    chispas(boca, 30, 9, r0=0.05)
    humo(boca + Vector((-0.3, 0.8, -0.4)), 8, 36, 0.36, (0.75, 0.75, 0.78), inclina=0.5, semilla=4)
    camara(sc, (-8, -29, 21), (2.2, 1, 6.6), 34, f=8, foco=tuple(R.location), dx=-0.09)


def fuego(pos, ancho, alto, fuerza=0.9, inclina=0.0, semilla=0.0, densidad=0.06):
    """Llama volumétrica: ancha abajo, lenguas arriba; tapa un poco lo de atrás para leerse sobre fondo claro."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.scale, o.location = (ancho, ancho, alto), (pos[0], pos[1], pos[2] + alto / 2)
    m = bpy.data.materials.new("fuego")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    sal, vol = _nodo(nt, "ShaderNodeOutputMaterial"), _nodo(nt, "ShaderNodeVolumePrincipled")
    nt.links.new(vol.outputs[0], sal.inputs["Volume"])
    vol.inputs["Color"].default_value = (0.05, 0.03, 0.02, 1)
    tc, sp = _nodo(nt, "ShaderNodeTexCoord"), _nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])

    def ma(op, a, b=None):
        n = _nodo(nt, "ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif v is not None:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    u = ma("ADD", sp.outputs["Z"], 0.5)
    mp = _nodo(nt, "ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (1, 1, 0.42 * alto / ancho)   # lenguas estiradas hacia arriba
    mp.inputs["Location"].default_value = (semilla, semilla * 0.7, -semilla)
    n1, n2 = _nodo(nt, "ShaderNodeTexNoise"), _nodo(nt, "ShaderNodeTexNoise")
    for nn, es, de in ((n1, 2.6, 2), (n2, 6.5, 5)):
        nn.inputs["Scale"].default_value, nn.inputs["Detail"].default_value = es, de
        nt.links.new(mp.outputs[0], nn.inputs["Vector"])
    s1 = _nodo(nt, "ShaderNodeSeparateColor")
    nt.links.new(n1.outputs["Color"], s1.inputs[0])
    onda = lambda c: ma("MULTIPLY", ma("SUBTRACT", c, 0.5), ma("MULTIPLY", u, 1.1))  # noqa: E731
    x = ma("SUBTRACT", ma("ADD", sp.outputs["X"], onda(s1.outputs[0])), ma("MULTIPLY", u, inclina))
    y = ma("ADD", sp.outputs["Y"], onda(s1.outputs[1]))
    r = ma("SQRT", ma("ADD", ma("MULTIPLY", x, x), ma("MULTIPLY", y, y)))
    radio = ma("ADD", 0.01, ma("MULTIPLY", ma("POWER", ma("ADD", u, 0.12), 0.35), ma("MULTIPLY", ma("POWER", ma("SUBTRACT", 1.0, u), 0.8), 0.33)))
    f = ma("ADD", ma("SUBTRACT", 1.0, ma("DIVIDE", r, radio)), ma("MULTIPLY", ma("SUBTRACT", n2.outputs["Fac"], 0.5), ma("ADD", 1.2, ma("MULTIPLY", u, 2.6))))
    f = ma("MINIMUM", ma("MAXIMUM", f, 0.0), 1.0)
    f = ma("MULTIPLY", f, ma("LESS_THAN", r, 0.47))
    cr = _nodo(nt, "ShaderNodeValToRGB")
    nt.links.new(f, cr.inputs[0])
    e = cr.color_ramp.elements
    e[0].position, e[0].color = 0.0, (1.0, 0.035, 0.0, 1)
    e[1].position, e[1].color = 0.95, (1.0, 0.66, 0.16, 1)
    k = e.new(0.4)
    k.color = (1.0, 0.16, 0.01, 1)
    nt.links.new(cr.outputs[0], vol.inputs["Emission Color"])
    nt.links.new(ma("MULTIPLY", ma("POWER", f, 1.6), fuerza), vol.inputs["Emission Strength"])
    nt.links.new(ma("MULTIPLY", f, densidad), vol.inputs["Density"])
    o.data.materials.append(m)
    return o


def rejilla(n, f, nx, ny, m, saca=None):
    """Malla z/x/y = f(u, v), u y v de -1 a 1; `saca(u, v)` deja huecos."""
    me = bpy.data.meshes.new(n)
    g = [(2 * i / nx - 1, 2 * j / ny - 1) for j in range(ny + 1) for i in range(nx + 1)]
    c = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    if saca:
        c = [q for q in c if not any(saca(*g[k]) for k in q)]
    me.from_pydata([f(u, v) for u, v in g], [], c)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m)
    o = bpy.data.objects.new(n, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def funda():
    """Tela blanca con rayas celestes: que se lea 'almohada' de un vistazo."""
    m = mat("funda", (0.9, 0.9, 0.92), 0, 0.9, Sheen_Weight=0.3)
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tc, sp, cr = _nodo(nt, "ShaderNodeTexCoord"), _nodo(nt, "ShaderNodeSeparateXYZ"), _nodo(nt, "ShaderNodeValToRGB")
    s = _nodo(nt, "ShaderNodeMath", operation="PINGPONG")
    s.inputs[1].default_value = 2.0
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    nt.links.new(sp.outputs["X"], s.inputs[0])
    d = _nodo(nt, "ShaderNodeMath", operation="DIVIDE")
    d.inputs[1].default_value = 2.0
    nt.links.new(s.outputs[0], d.inputs[0])
    nt.links.new(d.outputs[0], cr.inputs[0])
    cr.color_ramp.interpolation = "CONSTANT"
    e = cr.color_ramp.elements
    e[0].color, e[1].position, e[1].color = (0.86, 0.88, 0.92, 1), 0.72, (0.30, 0.46, 0.75, 1)
    nt.links.new(cr.outputs[0], b.inputs["Base Color"])
    return m


CAB = Vector((18.0, 8.0, 18.5))      # centro de la cabeza en la almohada
TELF = Vector((-5.0, -15.5, 13.6))   # teléfono


def escena_d(sc):
    from mathutils import noise
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    import personaje
    mundo(sc, (0.05, 0.10, 0.26), 0.55)
    # --- dormido de lado, mirando a la cámara, la coronilla hacia la izquierda
    rig = personaje.construir("Tipo")
    personaje.cara(rig, "dormido", 1.0)
    M = materiales()      # después del personaje: MPFB limpia los materiales sin uso
    P = vacio("P", giro=(0, -90, 0))
    P.scale = (100,) * 3
    rig.parent = P
    bpy.context.view_layer.update()
    h = rig.pose.bones["head"]
    c = rig.matrix_world @ ((h.head + h.tail) / 2)
    P.location = CAB - c
    bpy.context.view_layer.update()
    print("cabeza", c, [round(x, 1) for x in rig.matrix_world @ h.tail])

    # --- almohada con costura
    ax, ay, az = 37, 27, 7.5
    ce = Vector((4, -1, 5.5))

    def alm(u, v, s):
        x, y = ax * u * (1 - 0.07 * v * v), ay * v * (1 - 0.07 * u * u)
        b = max(0.0, (1 - abs(u) ** 4) * (1 - abs(v) ** 4)) ** 0.5
        z = s * az * b
        if s > 0:
            q = Vector((x, y, 0)) + ce
            dc, dt = math.hypot((q.x - CAB.x - 1) / 17, (q.y - CAB.y) / 12), math.hypot((q.x - TELF.x) / 14, (q.y - TELF.y) / 12)
            z -= 5.0 * math.exp(-dc * dc * 1.6) * b
            p = Vector((x * 0.075, y * 0.06, 2.0))
            ar = (0.5 - abs(noise.noise(p * 1.5 + Vector((noise.noise(p * 2) * 1.4, 0, 0))))) ** 2 * 5.5 + noise.noise(p * 3.2) * 0.5
            k = min(1.0, max(0.0, dt - 0.55) * 2)
            z = (z + ar * b) * k + (TELF.z - ce.z - 0.1 + ((q.x - TELF.x) * 0.88 + (q.y - TELF.y) * 0.47) * 0.212) * (1 - k) if b > 0.4 else z + ar * b
        return ce + Vector((x, y, z))
    T = funda()
    rejilla("alm1", lambda u, v: alm(u, v, 1), 260, 200, T)
    rejilla("alm0", lambda u, v: alm(u, v, -1), 120, 90, T)
    borde = [alm(u, v, 1) for u, v in [(-1 + 2 * i / 30, -1) for i in range(30)] + [(1, -1 + 2 * i / 20) for i in range(20)]
             + [(1 - 2 * i / 30, 1) for i in range(30)] + [(-1, 1 - 2 * i / 20) for i in range(21)]]
    tubo("vivo", borde, 0.45, mat("vivo", (0.20, 0.36, 0.68), 0, 0.8))

    # --- colchón y cobija
    rejilla("sabana", lambda u, v: (130 * u, 70 * v + 25, -1.5 + 0.8 * noise.noise(Vector((u * 12, v * 6, 0)))), 200, 120, mat("sab", (0.45, 0.58, 0.82), 0, 0.9))

    def cobija(u, v):
        x, y = 118 + 66 * u, 10 + 60 * v
        lomo = 45 * math.exp(-((y - 12) / 25) ** 4) * min(1.0, 0.72 + 0.3 * (x - 52) / 30)
        p = Vector((x * 0.05, y * 0.05, 7))
        return (x + 3 * noise.noise(Vector((y * 0.08, 0, 3))), y, lomo + (0.5 - abs(noise.noise(p * 1.3))) ** 2 * 12 - 1)
    cb = rejilla("cobija", cobija, 200, 180, mat("cobija", (0.035, 0.09, 0.30), 0, 0.95, Sheen_Weight=0.4))
    sm = cb.modifiers.new("g", "SOLIDIFY")
    sm.thickness = 2.5
    bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 130, 0), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(mat("pared", (0.03, 0.07, 0.22), 0, 0.9))

    # --- teléfono abierto, con la boca hacia la cara
    R = vacio("R", TELF, (12, 0, -62))
    R.scale = (1.22,) * 3
    telefono(M, R, levanta=4.2)
    tubo("cable", [(0, -L / 2 - 2.9, 0.31), (0.4, -L / 2 - 6, 0.1), (1, -L / 2 - 11, -1.5), (2, -L / 2 - 22, -9)], 0.20, M["cable"], R)
    bpy.context.view_layer.update()
    boca = R.matrix_world @ Vector((0, 6.2, 1.6))
    fuego(boca + Vector((-0.6, 0.5, -2.0)), 20, 25, 2.1, -0.05, 2.0, densidad=0.8)
    fuego(boca + Vector((-2.2, -0.5, -2.0)), 12, 13, 1.7, -0.1, 6.0, densidad=0.8)
    punto(CAB + Vector((-9, -20, 7)), 9500, (1, 0.45, 0.15), 3)      # el fuego alumbra la cara
    for d, f in (((0, -1, 3.5), 2600), ((2, 1, 10), 3800)):
        punto(boca + Vector(d), f, (1, 0.36, 0.07), 1.6)
    chispas(boca, 46, 17, r0=0.055)
    area("luna", (-60, 60, 80), (5, 0, 10), 40, 60000, (0.35, 0.55, 1))
    area("rell", (-30, -90, 60), (5, 0, 10), 60, 26000, (0.45, 0.60, 1))
    camara(sc, (-2, -66, 33), (1, -2, 19), 36, f=11, foco=tuple(TELF + Vector((4, 8, 2))), dx=0.0)


def escena_e(sc):
    from mathutils import noise
    mundo(sc, (0.35, 0.65, 1.0), 0.6)
    M = materiales()
    bolsa = mat("plata", (0.74, 0.76, 0.80), 1.0, 0.24)
    bw, bl, bh = 6.0, 8.4, 4.6       # medios lados y panza
    R0 = vacio("R0", (0, 0, 0), (60, 0, -14))
    R = vacio("R", (0, 0, 0), (0, 0, 33))
    R.parent = R0

    def grieta(u, v):
        """distancia con signo al borde de la rotura (<0 = adentro), en fracción de ancho"""
        c = 0.33 + 0.10 * math.sin(3.2 * v + 0.6) + 0.10 * (abs(((v * 4.3) % 2) - 1) - 0.5) + 0.05 * noise.noise(Vector((v * 14, 0, 1)))
        a = 0.29 * max(0.0, 1 - (abs(v - 0.12) / 0.74) ** 1.7) + 0.035 * noise.noise(Vector((v * 22, u * 3, 5)))
        return abs(u - c) - a

    def cara(u, v, s):
        b = max(0.0, (1 - abs(u) ** 3) * (1 - abs(v) ** 3.5)) ** 0.62
        arr = (0.5 - abs(noise.noise(Vector((u * 3.5, v * 4.5, 9 * s))))) ** 2 * 2.6 * b ** 0.5 * (1.12 - b) * (1 - 0.85 * (s > 0) * math.exp(-((u + 0.52) / 0.46) ** 6 - ((v + 0.22) / 0.52) ** 6))
        z = s * (bh * b + arr + 0.06)
        x = bw * u
        if s > 0:
            g = grieta(u, v)
            z += 1.7 * math.exp(-max(0.0, g) * 24) * (b ** 0.5)      # labios levantados
        return x, bl * v, z
    ob = [rejilla("arriba", lambda u, v: cara(u, v, 1), 300, 340, bolsa, saca=lambda u, v: grieta(u, v) < 0),
          rejilla("abajo", lambda u, v: cara(u, v, -1), 160, 200, bolsa),
          placa("sello", bw * 2 + 1.3, bl * 2 + 0.9, 0.10, 0.5, bolsa, (0, 0, -0.05), bisel=0.02),
          placa("sello2", bw * 2 - 0.6, 2.0, 0.12, 0.2, bolsa, (0, bl + 1.0, -0.06)),
          placa("tabA", 1.9, 4.2, 0.09, 0.1, M["alu"], (-2.9, bl + 3.2, -0.04)),
          placa("tabB", 1.9, 4.2, 0.09, 0.1, M["cobre"], (2.9, bl + 3.2, -0.04)),
          placa("cintaA", 2.9, 0.9, 0.2, 0.1, mat("cinta", (0.95, 0.55, 0.03), 0, 0.4), (-2.9, bl + 1.75, -0.1)),
          placa("cintaB", 2.9, 0.9, 0.2, 0.1, mat("cinta2", (0.95, 0.55, 0.03), 0, 0.4), (2.9, bl + 1.75, -0.1)),
          rejilla("lava", lambda u, v: (bw * 0.93 * u, bl * 0.93 * v, bh * 0.62 * max(0.0, (1 - abs(u) ** 3) * (1 - abs(v) ** 3)) ** 0.5), 80, 80,
                  brasa("lava", 5.0, 0.55, (0.02, 0.01, 0.01)))]
    def etq(u, v):
        x, y, z = cara(-0.52 + 0.34 * u, -0.22 + 0.40 * v, 1)
        return x, y, z + 0.05
    et = rejilla("etiqueta", etq, 90, 90, pantalla_img("_etiqueta.png"))
    uvl = et.data.uv_layers.new(name="UVMap")
    for lo in et.data.loops:
        i = lo.vertex_index
        uvl.data[lo.index].uv = ((i % 91) / 90, (i // 91) / 90)
    et.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.55
    ob.append(et)
    for k in range(6):     # capas rotas dentro de la rajadura
        ob.append(rejilla("hoja", lambda u, v, k=k: (1.9 + (2.2 - 0.2 * k) * u + 0.25 * math.sin(5 * v + k), 0.9 + (5.4 - 0.45 * k) * v + 0.2 * math.sin(7 * u + k),
                          1.7 + 0.27 * k + 0.5 * abs(u) ** 3 + 0.12 * math.sin(6 * v + 2 * k)), 30, 50, [M["cobre"], M["grafito"], M["alu"]][k % 3],
                          saca=lambda u, v, k=k: abs(u - 0.15 * math.sin(4 * v + k)) < 0.50 - 0.04 * k))
    for o in ob:
        s = o.modifiers.new("g", "SOLIDIFY") if o.name.startswith(("arriba", "hoja")) else None
        if s:
            s.thickness, s.offset = 0.07, -1
        o.parent = R
    bpy.context.view_layer.update()
    W2 = R.matrix_world
    boca = W2 @ Vector((2.8, 1.2, 3.0))
    for (qx, qy), an, al, se in (((2.9, 4.4), 15, 17, 5.0), ((2.9, 1.2), 19, 24, 2.0), ((2.3, -2.4), 14, 16, 9.0)):
        fuego(W2 @ Vector((qx, qy, bh * 0.8)) + Vector((0, 0, -1.5)), an, al, 2.6, 0.05, se, densidad=0.9)
    for q, f in (((0.8, 1, 5), 1400), ((0.6, -3, 4.5), 700), ((0.9, 2, 2.4), 500)):
        punto(W2 @ Vector(q), f, (1, 0.34, 0.05), 0.8)
    chispas(boca, 70, 17, semilla=8, r0=0.06)
    humo(boca + Vector((0, 6, 2)), 13, 30, 0.45, (0.16, 0.15, 0.16), inclina=0.4, semilla=2)
    bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 120, 0), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(mat("fondo", (0.02, 0.22, 0.55), 0, 0.9))
    area("cla", (-40, -50, 45), (0, 0, 0), 22, 60000, (1, 0.98, 0.95))
    area("rim", (45, 30, 30), (0, 0, 0), 22, 60000, (0.7, 0.88, 1))
    area("fon", (0, 30, 60), (0, 120, 0), 60, 500000, (1, 1, 1))
    camara(sc, (0, -60, 10), (0, 0, 2.2), 47, dx=-0.205, dy=-0.035)


for q in CUALES.split():
    sc = limpia()
    try:
        {"A": escena_a, "B": escena_b, "C": escena_c, "D": escena_d, "E": escena_e}[q](sc)
    except Exception:
        import traceback
        open(os.path.join(SAL, "FIN"), "w").write(traceback.format_exc())
        raise
    sc.render.filepath = os.path.join(SAL, q + ".png")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
open(os.path.join(SAL, "FIN"), "w").write("ok")
