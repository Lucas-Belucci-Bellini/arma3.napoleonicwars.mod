# Austrian line infantry crossbelts and knapsack 1809 (Phase 3), from the French production meshes
# (build_equipamento_producao.py nacao=fr, file hcl_equipamento_fr_LOD0.blend), the decision AT9 / E1 of
# docs/specs/aus_1809.md, like the British K4 and the Russian RU10 (their scripts are left untouched).
# Dossier: docs/research/aus/HIST-AUS-INF-EQUIP-1809-001.md (E1-E5). Changes to the French set:
#   vest  : white crossbelts (E2, as French); black pouch WITHOUT the brass plate for fusiliers (E3: the 6 plate faces
#           are deleted); the grenadier vest keeps the plate faces as the place of the estimated brass grenade (E3, F1)
#   pack  : the greatcoat roll goes (E5, the 4 capote* parts, as in Russia); body AND flap become hair-on calfskin
#           (E4, "covered with hide", NAP; the French pack has calfskin only on the flap); white shoulder straps (E4);
#           the closing straps stay black leather until a source says otherwise (F2)
#   The material indices of the saved meshes follow the painter (generate_equipment_textures*.py): 0 white leather,
#   1 brass, 2 black leather, 3 calfskin, 4 greatcoat, 5 iron; so the pack body goes 2 -> 3.
# Fit: the French items are fitted on the French coat; the Austrian coats come from the Prussian mesh. The script
# measures, for every equipment vertex, how deep it sits inside each coat (nearest point + normal) and prints the
# counts for the French coat (reference) and both Austrian coats.
#   blender -b --factory-startup --python build_equipamento_aus.py -- <project root>
# Writes source/models/accessories/hcl_equipamento_aus/hcl_equipamento_aus_LOD0.blend and
# docs/renders/aus/blockout_equipamento_aus_*.png
import bpy, bmesh, sys, os, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(sys.argv[sys.argv.index("--") + 1:][0])
FR = os.path.join(ROOT, r"source\models\accessories\hcl_equipamento_fr\hcl_equipamento_fr_LOD0.blend")
COATS = {v: (os.path.join(ROOT, rf"source\models\coats\hcl_uniforme_aus\hcl_uniforme_aus_{v}_LOD0.blend"), n)
         for v, n in (("alema", "HCL_U_AUS1809_Alema_LOD0"), ("hungara", "HCL_U_AUS1809_Hungara_LOD0"))}
OUT = os.path.join(ROOT, r"source\models\accessories\hcl_equipamento_aus")
RENDER_DIR = os.path.join(ROOT, r"docs\renders\aus")
ROLL_PARTS = ("capote", "capote_correia", "capote_fivela", "capote_ponta")     # same list as the Russian scripts
CALF_PARTS = ("mochila_corpo", "mochila_tampa")
BRANCO, LATAO, PRETO, BEZERRO, CAPOTE, FERRO = range(6)
GROUND = -1.0069
Z = lambda h: GROUND + h
LOG = []


def log(s):
    print(s); LOG.append(s)


def load(path, names):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    out = {}
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        out[o.name] = o
    return out


def delete_parts(ob, names):
    parts = ob["hcl_partes"].split(",")
    kill = {i for i, n in enumerate(parts) if n in names}
    bm = bmesh.new(); bm.from_mesh(ob.data)
    lay = bm.faces.layers.int.get("hcl_part")
    faces = [f for f in bm.faces if f[lay] in kill]
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    bm.to_mesh(ob.data); bm.free()
    return len(faces)


def set_material(ob, names, index):
    parts = ob["hcl_partes"].split(",")
    ids = {i for i, n in enumerate(parts) if n in names}
    a_ = ob.data.attributes["hcl_part"].data
    n = 0
    for p in ob.data.polygons:
        if a_[p.index].value in ids:
            p.material_index = index; n += 1
    return n


# ---------------------------------------------------------------- build the three meshes
def build():
    fr = load(FR, ("HCL_V_Fr1812_Correame_LOD0", "HCL_B_Fr1812_Havresac_LOD0", "HCL_U_Fr1812_01_LOD0"))
    vest_fr, pack_fr = fr["HCL_V_Fr1812_Correame_LOD0"], fr["HCL_B_Fr1812_Havresac_LOD0"]
    out = {}
    for name, plate in (("HCL_V_AUS1809_Correame_LOD0", False), ("HCL_V_AUS1809_Correame_Granadeiro_LOD0", True)):
        o = vest_fr.copy(); o.data = vest_fr.data.copy(); o.name = o.data.name = name
        bpy.context.scene.collection.objects.link(o)
        if not plate:
            log(f"{name}: placa da cartucheira removida ({delete_parts(o, ('cartucheira_placa',))} faces)")
        else:
            log(f"{name}: placa mantida como lugar da granada estimada (F1)")
        out[name] = o
    o = pack_fr.copy(); o.data = pack_fr.data.copy(); o.name = o.data.name = "HCL_B_AUS1809_Tornister_LOD0"
    bpy.context.scene.collection.objects.link(o)
    log(f"{o.name}: rolo do capote removido ({delete_parts(o, ROLL_PARTS)} faces)")
    log(f"{o.name}: corpo e tampa em pele de bezerro com pelo ({set_material(o, CALF_PARTS, BEZERRO)} faces)")
    out[o.name] = o
    for ob in out.values():
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        log(f"{ob.name}: {len(ob.data.vertices)} vertices, {tris} triangulos")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "hcl_equipamento_aus_LOD0.blend")
    bpy.data.libraries.write(path, set(out.values()), fake_user=True)
    log(f"SALVO {path}")
    vest_fr.hide_render = pack_fr.hide_render = fr["HCL_U_Fr1812_01_LOD0"].hide_render = True
    return out, fr


# ---------------------------------------------------------------- fit check against the coats
def coat_bvh(ob):
    parts = ob["hcl_partes"].split(",")
    skip = {i for i, n in enumerate(parts) if n == "maos_template"}
    a_ = ob.data.attributes["hcl_part"].data
    mw = ob.matrix_world
    verts = [mw @ v.co for v in ob.data.vertices]
    polys = [tuple(p.vertices) for p in ob.data.polygons if a_[p.index].value not in skip]
    return BVHTree.FromPolygons(verts, polys)


def fit(items, coat, label):
    bvh = coat_bvh(coat)
    for ob in items:
        mw = ob.matrix_world
        depth = []
        for v in ob.data.vertices:
            co = mw @ v.co
            loc, nrm, _, d = bvh.find_nearest(co, 0.05)
            if loc is not None and (co - loc).dot(nrm) < 0:
                depth.append(d)
        n2 = sum(1 for d in depth if d > 0.002)
        n5 = sum(1 for d in depth if d > 0.005)
        mx = max(depth) * 1000 if depth else 0.0
        log(f"FOLGA {label:8s} {ob.name}: {n2} vertices >2 mm dentro da casaca, {n5} >5 mm, max {mx:.1f} mm")


# ---------------------------------------------------------------- materials (identification colours)
COL = dict(branco=(0.86, 0.85, 0.80), branco_calca=(0.88, 0.87, 0.82), azul_claro=(0.42, 0.58, 0.82),
           preto=(0.03, 0.03, 0.03), couro=(0.05, 0.04, 0.03), latao=(0.85, 0.66, 0.25), estanho=(0.78, 0.79, 0.80),
           pele=(0.66, 0.55, 0.47), pompadour=(0.33, 0.04, 0.13), himmelblau=(0.40, 0.62, 0.86),
           kaisergelb=(0.90, 0.72, 0.10), ponceau=(0.80, 0.06, 0.04),
           correia=(0.96, 0.96, 0.93), couro_preto=(0.015, 0.015, 0.015), bezerro=(0.42, 0.26, 0.14),
           ferro=(0.45, 0.46, 0.48))
REGIMENTS = [("IR1_Kaiser", "alema", "pompadour", "latao", True), ("IR3_ErzhKarl", "alema", "himmelblau", "estanho", False),
             ("IR2_Hiller", "hungara", "kaisergelb", "latao", False), ("IR39_Duka", "hungara", "ponceau", "estanho", False)]
EQUIP_ROLE = {BRANCO: "correia", LATAO: "latao", PRETO: "couro_preto", BEZERRO: "bezerro", CAPOTE: "branco",
              FERRO: "ferro"}


def mat(name):
    m = bpy.data.materials.get("ID_" + name)
    if m:
        return m
    m = bpy.data.materials.new("ID_" + name); m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*COL[name], 1)
    metal = name in ("latao", "estanho", "ferro")
    bs.inputs["Metallic"].default_value = 1.0 if metal else 0.0
    bs.inputs["Roughness"].default_value = 0.35 if metal else (0.45 if name == "couro_preto" else 0.85)
    if name == "bezerro":
        bs.inputs["Roughness"].default_value = 1.0
    return m


def paint_coat(ob, variant, facing, metal):                  # same roles as build_uniforme_aus.py
    parts = ob["hcl_partes"].split(",")
    role = {}
    for n in parts:
        if n.startswith(("casaco", "manga", "aba")):
            role[n] = "branco"
        elif n.startswith(("gola", "punho", "platina", "pala")):
            role[n] = facing
        elif n.startswith("calca"):
            role[n] = "branco_calca" if variant == "alema" else "azul_claro"
        elif n.startswith("polaina"):
            role[n] = "preto"
        elif n.startswith("sapato"):
            role[n] = "couro"
        elif n == "botoes":
            role[n] = metal
        else:
            role[n] = "pele"
    names = sorted(set(role.values()))
    me = ob.data
    me.materials.clear()
    for n in names:
        me.materials.append(mat(n))
    a_ = me.attributes["hcl_part"].data
    for p in me.polygons:
        p.material_index = names.index(role[parts[a_[p.index].value]])


def paint_equip(ob):
    me = ob.data
    old = [p.material_index for p in me.polygons]
    me.materials.clear()
    for i in range(6):
        me.materials.append(mat(EQUIP_ROLE[i]))
    for p, i in zip(me.polygons, old):
        p.material_index = i


# ---------------------------------------------------------------- main
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    items, fr = build()
    vest, vest_g, pack = (items[n] for n in ("HCL_V_AUS1809_Correame_LOD0", "HCL_V_AUS1809_Correame_Granadeiro_LOD0",
                                             "HCL_B_AUS1809_Tornister_LOD0"))
    coats = {}
    for v, (path, name) in COATS.items():
        coats[v] = load(path, (name,))[name]
    fit((vest_g, pack), fr["HCL_U_Fr1812_01_LOD0"], "francesa")
    for v, c in coats.items():
        fit((vest_g, pack), c, v)

    figs = []
    for i, (tag, v, facing, metal, gren) in enumerate(REGIMENTS):
        x = (i - 1.5) * 1.0
        group = []
        for src in (coats[v], vest_g if gren else vest, pack):
            o = src.copy(); o.data = src.data.copy(); o.name = f"{tag}_{src.name}"
            sc.collection.objects.link(o); o.location.x = x
            group.append(o)
        paint_coat(group[0], v, facing, metal)
        paint_equip(group[1]); paint_equip(group[2])
        figs.append(group)
    for o in (vest, vest_g, pack, *coats.values()):
        o.hide_render = True

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    for nm, en, rot in (("sol", 3.0, (50, 0, 25)), ("preench", 1.2, (65, 0, 200)), ("contra", 1.0, (60, 0, 120))):
        lo = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); lo.data.energy = en
        lo.rotation_euler = tuple(math.radians(x) for x in rot); sc.collection.objects.link(lo)
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.80, 0.80, 0.80, 1); sc.world = w
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 48
    sc.view_settings.view_transform = "Standard"
    os.makedirs(RENDER_DIR, exist_ok=True)

    def shot(name, loc, target, ortho, res, only=None):
        for i, g in enumerate(figs):
            for o in g:
                o.hide_render = only is not None and i != only
        cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = os.path.join(RENDER_DIR, f"blockout_equipamento_aus_{name}.png")
        bpy.ops.render.render(write_still=True)
        log(f"render {sc.render.filepath}")

    zm = Z(0.85)
    shot("fila_frente", (0, -6, zm), (0, 0, zm), 4.2, (2000, 1000))
    shot("fila_costas", (0, 6, zm), (0, 0, zm), 4.2, (2000, 1000))
    for i, nm in ((0, "IR1_granadeiro"), (2, "IR2")):
        x0 = figs[i][0].location.x
        shot(f"{nm}_tres_quartos_costas", (x0 + 3.0, 4.0, Z(1.25)), (x0, 0.05, Z(1.05)), 1.25, (900, 1100), only=i)
        shot(f"{nm}_lado", (x0 + 5.0, 0.0, Z(1.05)), (x0, 0.0, Z(1.05)), 1.25, (900, 1100), only=i)
    x0 = figs[0][0].location.x
    shot("IR1_cartucheira", (x0 + 0.9, 1.6, Z(0.95)), (x0 + 0.12, 0.12, Z(0.95)), 0.45, (900, 900), only=0)
    with open(os.path.join(OUT, "build_equipamento_aus_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
