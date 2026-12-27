"""Blender scene -> GLB (then post.mjs sets materials and quantises)."""
import bpy, json, os, subprocess
import blender_io as bio
EMPT = ('cam_cockpit', 'cam_hood', 'light_head_L', 'light_head_R', 'light_tail_L', 'light_tail_R', 'exhaust_L', 'exhaust_R')


def run(P, out, work):
    for e in EMPT:
        o = bpy.data.objects.new(e, None); o.location = P.origin.get(e, {'cam_cockpit': (.355, -.175, 1.085), 'cam_hood': (0, 1.10, 1.02)}.get(e)); o.empty_display_size = .05
        bpy.context.scene.collection.objects.link(o)
    raw = os.path.join(work, 'raw.glb')
    bpy.ops.export_scene.gltf(filepath=raw, export_format='GLB', export_yup=True, export_apply=False, export_animations=False, export_vertex_color='ACTIVE',
                              export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True, export_normals=True, export_texcoords=True, export_cameras=False, export_lights=False)
    js = os.path.join(work, 'mats.json'); json.dump({k: dict(c=v[0], m=v[1], r=v[2], **{a: b for a, b in v[3].items()}) for k, v in bio.MATS.items()}, open(js, 'w'))
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.run(['node', os.path.join(here, 'post.mjs'), raw, out, js, os.path.join(here, 'carbon.png'), os.path.join(here, 'grain.png')], check=True, env=dict(os.environ, GLTF_MODULES=work))
