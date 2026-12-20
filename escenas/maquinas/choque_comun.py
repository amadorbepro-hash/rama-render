"""Piezas comunes de las máquinas del video 04 (choque_auto): materiales, mallas, lofts, claves y drivers.

Sin lógica del choque: eso vive en auto_moderno.py y choque_auto.py.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


# ---------------------------------------------------------------------------------------- materiales
def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _entrada(b, *nombres):
    for n in nombres:
        if n in b.inputs:
            return b.inputs[n]
    raise KeyError(nombres)


def mat(nombre, color, metal=0.0, rug=0.5, coat=0.0, coat_rug=0.05, emision=None, fuerza=0.0, alfa=None, ior=None,
        sheen=0.0):
    """Material Principled sencillo. `emision`: color; `alfa`: transparencia (mezclada, sin ruido)."""
    m = bpy.data.materials.new(nombre)
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*color[:3], 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
    if coat:
        _entrada(b, "Coat Weight").default_value = coat
        _entrada(b, "Coat Roughness").default_value = coat_rug
    if emision is not None:
        _entrada(b, "Emission Color").default_value = (*emision[:3], 1)
        _entrada(b, "Emission Strength").default_value = fuerza
    if alfa is not None:
        b.inputs["Alpha"].default_value = alfa
        for atributo, valor in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, atributo, valor)
            except (TypeError, AttributeError):
                pass
    if ior is not None:
        b.inputs["IOR"].default_value = ior
    if sheen:
        _entrada(b, "Sheen Weight").default_value = sheen
    return m


def ruido_bump(m, escala=300.0, fuerza=0.05, rug=None, coord="Object"):
    """Relieve fino con ruido (poros del plástico, grano del concreto, tela)."""
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    r = nt.nodes.new("ShaderNodeTexNoise")
    r.inputs["Scale"].default_value = escala
    r.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs[coord], r.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = fuerza
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(r.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return r


def emisivo(nombre, color, fuerza):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color[:3], 1)
    e.inputs["Strength"].default_value = fuerza
    nt.links.new(e.outputs[0], sal.inputs["Surface"])
    return m


def con_propiedad(m, prop, color, fuerza, nombre_emision="Emission"):
    """Suma al material una emisión que sube con la propiedad de objeto `prop` (0..1): destellos, chispas, brillo."""
    nt = m.node_tree
    sal = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    original = sal.inputs["Surface"].links[0].from_socket
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type, a.attribute_name = "OBJECT", prop
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color[:3], 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = fuerza
    nt.links.new(a.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs[0], e.inputs["Strength"])
    suma = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(original, suma.inputs[0])
    nt.links.new(e.outputs[0], suma.inputs[1])
    nt.links.new(suma.outputs[0], sal.inputs["Surface"])
    return m


# ---------------------------------------------------------------------------------------- mallas
def objeto(nombre, V, F, col, mats=(), idx=None, suave=True, padre=None, pos=(0, 0, 0), angulo_filo=40):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    me.update()
    for m in mats:
        me.materials.append(m)
    if idx is not None:
        me.polygons.foreach_set("material_index", list(idx))
    if suave:
        me.shade_smooth()
        try:
            me.set_sharp_from_angle(angle=math.radians(angulo_filo))
        except Exception:
            pass
    o = bpy.data.objects.new(nombre, me)
    col.objects.link(o)
    o.location = pos
    if padre is not None:
        o.parent = padre
    return o


def desde_bmesh(nombre, bm, col, mats=(), **kw):
    bm.verts.index_update()
    bm.faces.index_update()
    V = [v.co.copy() for v in bm.verts]
    F = [[v.index for v in f.verts] for f in bm.faces]
    idx = [f.material_index for f in bm.faces]
    return objeto(nombre, V, F, col, mats, idx=idx, **kw)


def bm_caja(centro, dim, bisel=0.0, seg=2, cortes=0, rot=None):
    """Caja (dim = ancho, largo, alto) con bordes biselados; `cortes` la subdivide para poder deformarla."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * dim[0], v.co.y * dim[1], v.co.z * dim[2]))
    if cortes:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cortes, use_grid_fill=True)
    if bisel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bisel, segments=seg, profile=0.6, affect="EDGES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if rot is not None:
        bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(rot[0], 3, rot[1]))
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=centro)
    return bm


def bm_cilindro(centro, radio, largo, eje="Z", lados=24, radio2=None, tapas=True, cortes=0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=tapas, segments=lados, radius1=radio, radius2=radio if radio2 is None else radio2,
                          depth=largo, calc_uvs=False)
    if cortes:
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-6],
                                  cuts=cortes)
    if eje == "X":
        bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
    elif eje == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=centro)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_esfera(centro, radio, esc=(1, 1, 1), seg=16, anillos=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=anillos, radius=radio)
    for v in bm.verts:
        v.co = Vector((v.co.x * esc[0], v.co.y * esc[1], v.co.z * esc[2])) + Vector(centro)
    return bm


def unir(*bms):
    """Junta varios bmesh en uno (conserva el material de cada cara)."""
    out = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new("_t")
        b.to_mesh(me)
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
        b.free()
    return out


def poner_material(bm, indice):
    for f in bm.faces:
        f.material_index = indice


def loft(anillos, tapa_ini=False, tapa_fin=False, cerrado=True):
    """Superficie por anillos con el mismo número de puntos. Devuelve (vértices, caras)."""
    n = len(anillos[0])
    V = [tuple(p) for a in anillos for p in a]
    F = []
    for i in range(len(anillos) - 1):
        for j in range(n if cerrado else n - 1):
            j2 = (j + 1) % n
            F.append((i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j))
    if tapa_ini:
        F.append(tuple(reversed(range(n))))
    if tapa_fin:
        F.append(tuple(range((len(anillos) - 1) * n, len(anillos) * n)))
    return V, F


def chaikin(pts, vueltas=2, cerrado=True):
    for _ in range(vueltas):
        nuevo = []
        n = len(pts)
        for i in range(n if cerrado else n - 1):
            a, b = pts[i], pts[(i + 1) % n]
            nuevo.append(tuple(0.75 * a[k] + 0.25 * b[k] for k in range(len(a))))
            nuevo.append(tuple(0.25 * a[k] + 0.75 * b[k] for k in range(len(a))))
        pts = nuevo
    return pts


def tubo(puntos, radio, lados=8, tapas=True, radio_fin=None, atributo_t=None):
    """Tubo sobre una polilínea 3D (cable, cinta, tubería). Devuelve (V, F, t por vértice)."""
    P = [Vector(p) for p in puntos]
    V, F, T = [], [], []
    n = len(P)
    arriba = Vector((0, 0, 1))
    for i, p in enumerate(P):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        u = d.cross(arriba)
        if u.length < 1e-4:
            u = d.cross(Vector((1, 0, 0)))
        u.normalize()
        w = d.cross(u)
        r = radio + (((radio_fin if radio_fin is not None else radio) - radio) * i / max(n - 1, 1))
        for k in range(lados):
            a = math.tau * k / lados
            V.append(tuple(p + (u * math.cos(a) + w * math.sin(a)) * r))
            T.append(i / max(n - 1, 1))
    for i in range(n - 1):
        for k in range(lados):
            k2 = (k + 1) % lados
            F.append((i * lados + k, i * lados + k2, (i + 1) * lados + k2, (i + 1) * lados + k))
    if tapas:
        F.append(tuple(reversed(range(lados))))
        F.append(tuple(range((n - 1) * lados, n * lados)))
    return V, F, T


def cinta_plana(puntos, ancho, grosor=0.002, normal_ref=(1, 0, 0)):
    """Cinta (correa) sobre una polilínea: cuatro vértices por punto. Devuelve (V, F)."""
    P = [Vector(p) for p in puntos]
    ref = Vector(normal_ref)
    V, F = [], []
    n = len(P)
    for i, p in enumerate(P):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        u = d.cross(ref)
        if u.length < 1e-4:
            u = d.cross(Vector((0, 0, 1)))
        u.normalize()
        w = u.cross(d).normalized()  # normal de la cinta
        for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            V.append(tuple(p + u * (sx * ancho / 2) + w * (sz * grosor / 2)))
    for i in range(n - 1):
        for k in range(4):
            k2 = (k + 1) % 4
            F.append((i * 4 + k, i * 4 + k2, (i + 1) * 4 + k2, (i + 1) * 4 + k))
    F.append((3, 2, 1, 0))
    F.append(tuple(range((n - 1) * 4, n * 4)))
    return V, F


# ---------------------------------------------------------------------------------------- claves de forma
def claves_encadenadas(obj, fn, pasos, prefijo="def"):
    """Shape keys en cadena: Basis, k1 = fn(p, pasos[0]), k2 = fn(p, pasos[1])... Cada una parte de la anterior
    (relative_key), así sus valores 0..1 se suman por tramos. Devuelve los key blocks de las claves."""
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    base = obj.data.shape_keys.key_blocks["Basis"]
    base_co = [v.co.copy() for v in obj.data.vertices]
    previa, claves = base, []
    for i, c in enumerate(pasos):
        k = obj.shape_key_add(name=f"{prefijo}_{i + 1}", from_mix=False)
        k.relative_key = previa
        for j, p in enumerate(base_co):
            k.data[j].co = fn(p, c)
        k.slider_min, k.slider_max = 0.0, 1.0
        claves.append(k)
        previa = k
    return claves


def driver_valor(idb, ruta, ctrl, prop, expresion, var="c"):
    """Driver de una propiedad: `expresion` usa la propiedad de ctrl `prop` como variable `var`."""
    fc = idb.driver_add(ruta)
    d = fc.driver
    d.type = "SCRIPTED"
    d.expression = expresion
    v = d.variables.new()
    v.name = var
    v.type = "SINGLE_PROP"
    v.targets[0].id = ctrl
    v.targets[0].data_path = f'["{prop}"]'
    return fc


def driver_multi(idb, ruta, ctrl, props, expresion, indice=-1):
    """Driver con varias propiedades de ctrl como variables (nombre = nombre de la propiedad)."""
    fc = idb.driver_add(ruta, indice) if indice >= 0 else idb.driver_add(ruta)
    d = fc.driver
    d.type = "SCRIPTED"
    d.expression = expresion
    for p in props:
        v = d.variables.new()
        v.name = p
        v.type = "SINGLE_PROP"
        v.targets[0].id = ctrl
        v.targets[0].data_path = f'["{p}"]'
    return fc


# ---------------------------------------------------------------------------------------- claves de animación
_CURVAS = {}


def _curva(idb, ruta, indice):
    from planos import _curvas

    clave = (idb.as_pointer(), ruta, indice)
    fc = _CURVAS.get(clave)
    if fc is not None:
        try:
            fc.data_path
            return fc
        except ReferenceError:
            pass
    ad = idb.animation_data
    if ad is None or ad.action is None:
        return None
    for c in _curvas(ad.action):
        if c.data_path == ruta and (indice < 0 or c.array_index == indice):
            _CURVAS[clave] = c
            return c
    return None


def clave(dueno, prop, indice, cuadro, interp="LINEAR"):
    """Inserta una clave en `dueno.prop[indice]` (objeto, hueso, shape key...) y fija su interpolación."""
    dueno.keyframe_insert(prop, index=indice, frame=cuadro)
    idb = dueno.id_data
    ruta = prop if dueno == idb else dueno.path_from_id(prop)
    for i in ((0, 1, 2, 3) if indice < 0 else (indice,)):   # indice -1: todos los componentes (antes solo el X)
        fc = _curva(idb, ruta, i)
        if fc is None:
            continue
        for k in reversed(fc.keyframe_points):
            if abs(k.co[0] - cuadro) < 1e-3:
                k.interpolation = interp
                break


def ocultar(objs, cuadro, oculto):
    for o in objs:
        o.hide_render = o.hide_viewport = oculto
        o.keyframe_insert("hide_render", frame=cuadro)
        o.keyframe_insert("hide_viewport", frame=cuadro)
        fixar_constante(o, ("hide_render", "hide_viewport"), cuadro)


def fixar_constante(idb, rutas, cuadro):
    for r in rutas:
        for i in (0, 1, 2, 3):
            fc = _curva(idb, r, i)
            if fc is None:
                continue
            for k in reversed(fc.keyframe_points):
                if abs(k.co[0] - cuadro) < 1e-3:
                    k.interpolation = "CONSTANT"
                    break


def mundo_a_local(o, v):
    return o.matrix_world.inverted() @ Vector(v)


def vinculo(o, padre):
    """Hace hijo a `o` sin mover su posición en el mundo (el padre está en su pose de reposo)."""
    o.parent = padre
    o.matrix_parent_inverse = padre.matrix_world.inverted()


def suavizar(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def rampa(x, a, b):
    """0 antes de a, 1 después de b, lineal en medio."""
    if b == a:
        return 1.0 if x >= b else 0.0
    return max(0.0, min(1.0, (x - a) / (b - a)))
