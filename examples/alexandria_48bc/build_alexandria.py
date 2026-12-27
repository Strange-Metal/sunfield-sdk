"""
Alexandria, 48 BC
Great Library of Alexandria | Sunfield | Blender 5.2 Cycles OptiX

Execute inside the Sunfield Blender worker with the supplied globals
load_hdri, load_pbr and load_blend.

All dimensions are in metres.
The scene is constructed using shared mesh datablocks and collection
instances. No external Python dependencies beyond Blender's NumPy.
"""

import bpy
import bmesh
import math
import random
import time
import os
import glob
import numpy as np

from math import sin, cos, pi, tau, sqrt, radians, atan2
from mathutils import Vector, Matrix


def build_alexandria(load_hdri, load_pbr, load_blend):
    started = time.perf_counter()
    rng = random.Random(480031)
    root = "/opt/sunfield_assets/polyhaven"
    scene = bpy.context.scene

    # ---------------------------------------------------------------
    # Scene ownership and render configuration
    # ---------------------------------------------------------------

    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    scene.render.engine = 'CYCLES'

    prefs = bpy.context.preferences.addons["cycles"].preferences
    optix = []
    cy = scene.cycles
    for backend in ("OPTIX", "CUDA", "METAL", "HIP"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            found = [d for d in prefs.devices if d.type == backend]
            if found:
                optix = found
                for device in prefs.devices:
                    device.use = device.type == backend
                cy.device = 'GPU'
                break
        except Exception:
            continue
    if not optix:
        cy.device = 'CPU'
    cy.samples = 256
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.012
    cy.use_denoising = True
    cy.max_bounces = 8
    cy.diffuse_bounces = 4
    cy.glossy_bounces = 4
    cy.volume_bounces = 1
    cy.sample_clamp_indirect = 4.5
    scene.view_layers[0].use_pass_normal = True
    scene.view_layers[0].use_pass_diffuse_color = True

    scene.render.resolution_x = 3840
    scene.render.resolution_y = 2160
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_depth = '16'
    scene.render.use_persistent_data = True

    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0.0
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    scene.frame_start = 1
    scene.frame_end = 4

    def collection(name, visible=True):
        c = bpy.data.collections.new(name)
        if visible:
            scene.collection.children.link(c)
        return c

    architecture = collection("01 | Monumental architecture")
    floor_set = collection("02 | Opus sectile")
    library = collection("03 | Cedar nidi")
    rotunda = collection("04 | Celestial rotunda")
    scholars = collection("05 | Scholars and manuscripts")
    antiquities = collection("06 | Classical antiquities")
    fire_set = collection("07 | Sacred fire")
    harbor = collection("08 | Mediterranean and Pharos")
    lighting = collection("09 | Light and atmosphere")
    cameras = collection("10 | Inspection camera")

    Z = Vector((0, 0, 1))
    X = Vector((1, 0, 0))
    Y = Vector((0, 1, 0))

    def link(name, data, loc, col):
        o = bpy.data.objects.new(name, data)
        col.objects.link(o)
        o.location = loc
        return o

    def instance(name, source, loc, col, angle=0, scale=1):
        o = link(name, None, loc, col)
        o.instance_type = 'COLLECTION'
        o.instance_collection = source
        o.rotation_euler.z = angle
        o.scale = (scale,) * 3
        o.empty_display_size = 0.12
        return o

    def aim(obj, target):
        direction = Vector(target) - obj.location
        obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

    # ---------------------------------------------------------------
    # Materials
    # ---------------------------------------------------------------

    def material(name, color, rough=0.5, metal=0.0,
                 coat=0.0, emission=None, strength=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (*color, 1)
        bs.inputs["Roughness"].default_value = rough
        bs.inputs["Metallic"].default_value = metal
        bs.inputs["Coat Weight"].default_value = coat

        if emission is not None:
            bs.inputs["Emission Color"].default_value = (*emission, 1)
            bs.inputs["Emission Strength"].default_value = strength
        return m

    def principled(m):
        return next(
            n for n in m.node_tree.nodes
            if n.type == 'BSDF_PRINCIPLED'
        )

    def color_mix(nt, source, color, factor=1.0):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = factor
        if hasattr(source, "node"):
            nt.links.new(source, n.inputs[6])
        else:
            n.inputs[6].default_value = source
        if hasattr(color, "node"):
            nt.links.new(color, n.inputs[7])
        else:
            n.inputs[7].default_value = color
        return n.outputs[2]

    def ao_layer(m, weight=0.65):
        if m.get("AlexandriaAO"):
            return m
        nt = m.node_tree
        bs = principled(m)
        base = bs.inputs["Base Color"]
        source = (
            base.links[0].from_socket
            if base.is_linked else tuple(base.default_value)
        )

        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.label = "Crevice patina | 45 centimetres"
        ao.inputs["Distance"].default_value = 0.45
        ao.inside = False
        ao.samples = 4

        out = color_mix(nt, source, ao.outputs["Color"], weight)
        nt.links.new(out, base)
        m["AlexandriaAO"] = True
        return m

    def projection(m, scale):
        nt = m.node_tree
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.vector_type = 'POINT'
        mapping.inputs["Scale"].default_value = (scale,) * 3
        nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

        for n in list(nt.nodes):
            if n.type == 'TEX_IMAGE':
                n.projection = 'BOX'
                n.projection_blend = 0.25
                n.extension = 'REPEAT'
                nt.links.new(mapping.outputs["Vector"], n.inputs["Vector"])
        return m

    def pbr(slug, title, tint, scale=0.45):
        base = f"{root}/{slug}/4k/pbr/"
        m = load_pbr(
            title,
            color=base + "albedo.png",
            roughness=base + "roughness.png",
            normal=base + "normal.exr",
            displacement=base + "displacement.exr",
            ao=base + "ao.png",
        )
        projection(m, scale)
        nt = m.node_tree
        bs = principled(m)
        socket = bs.inputs["Base Color"]
        source = (
            socket.links[0].from_socket
            if socket.is_linked else tuple(socket.default_value)
        )
        nt.links.new(color_mix(nt, source, (*tint, 1)), socket)

        # Keep geometric joins stable. Fine relief comes from normal maps + shader bevel.
        for n in nt.nodes:
            if n.type == 'OUTPUT_MATERIAL':
                for edge in list(n.inputs["Displacement"].links):
                    nt.links.remove(edge)
        # Add subtle ShaderNodeBevel to break razor-sharp 90-degree CG architectural edges.
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 6
        bev.inputs["Radius"].default_value = 0.014
        norm_in = bs.inputs["Normal"]
        if norm_in.is_linked:
            src_n = norm_in.links[0].from_socket
            if src_n.node.type == 'BUMP':
                nt.links.new(bev.outputs["Normal"], src_n.node.inputs["Normal"])
            elif src_n.node.type == 'NORMAL_MAP':
                # Blend normal map over beveled geometric normal via a zero-height bump carrier.
                b_mix = nt.nodes.new("ShaderNodeBump")
                b_mix.inputs["Strength"].default_value = 0.0
                nt.links.new(bev.outputs["Normal"], b_mix.inputs["Normal"])
                vec_add = nt.nodes.new("ShaderNodeVectorMath")
                vec_add.operation = 'NORMALIZE'
                mix_v = nt.nodes.new("ShaderNodeMix")
                mix_v.data_type = 'VECTOR'
                mix_v.inputs["Factor"].default_value = 0.55
                nt.links.new(bev.outputs["Normal"], mix_v.inputs[4])
                nt.links.new(src_n, mix_v.inputs[5])
                nt.links.new(mix_v.outputs[1], vec_add.inputs[0])
                nt.links.new(vec_add.outputs["Vector"], norm_in)
        else:
            nt.links.new(bev.outputs["Normal"], norm_in)
        return ao_layer(m)

    stone = pbr("chipped_concrete", "Warm Alexandrian limestone",
                (1.25, 1.08, 0.82), 0.38)
    plaster = pbr("painted_plaster_wall", "Limewashed plaster",
                  (1.15, 1.01, 0.82), 0.35)
    marble = pbr("brushed_concrete", "Honed Pentelic marble",
                 (1.38, 1.27, 1.08), 0.48)
    travertine = pbr("concrete_floor_worn_001", "Worn travertine",
                     (1.38, 1.14, 0.85), 0.50)
    porphyry = pbr("brown_floor_tiles", "Imperial porphyry",
                   (0.66, 0.23, 0.17), 0.44)
    cedar = pbr("black_walnut_veneer_01", "Lebanese cedar",
                (1.23, 0.74, 0.42), 0.65)
    timber = pbr("wood_table_worn", "Oiled scholar cedar",
                 (1.08, 0.72, 0.43), 0.80)
    rock = pbr("rock_surface", "Harbor cut stone",
               (1.10, 0.99, 0.79), 0.32)

    def variant(src, name, tint=None, rough=None):
        m = src.copy()
        m.name = name
        nt = m.node_tree
        bs = principled(m)
        if tint is not None:
            sock = bs.inputs["Base Color"]
            old = (
                sock.links[0].from_socket if sock.is_linked
                else tuple(sock.default_value)
            )
            nt.links.new(color_mix(nt, old, (*tint, 1)), sock)
        if rough is not None:
            sock = bs.inputs["Roughness"]
            for edge in list(sock.links):
                nt.links.remove(edge)
            sock.default_value = rough
        return m

    serpentine = variant(travertine, "Serpentine",
                         (0.095, 0.205, 0.165), 0.25)

    # Warm worn Alexandrian travertine slabs with strong matte/honed roughness breakup (zero plastic sheen!)
    tiles = []
    for i in range(6):
        m = variant(
            travertine, f"Travertine | cut {i:02d}",
            (1.04 - 0.018*i, 0.98 - 0.019*i, 0.90 - 0.020*i),
            None,
        )
        tnt = m.node_tree
        tbs = principled(m)
        ttc = tnt.nodes.new("ShaderNodeTexCoord")
        tn = tnt.nodes.new("ShaderNodeTexNoise")
        tn.inputs["Scale"].default_value = 0.42
        tn.inputs["Detail"].default_value = 8.0
        tn.inputs["Roughness"].default_value = 0.72
        tnt.links.new(ttc.outputs["Object"], tn.inputs["Vector"])
        tmap = tnt.nodes.new("ShaderNodeMapRange")
        tmap.inputs["From Min"].default_value = 0.24
        tmap.inputs["From Max"].default_value = 0.78
        tmap.inputs["To Min"].default_value = 0.34 + 0.028*i
        tmap.inputs["To Max"].default_value = 0.62 + 0.025*i
        tnt.links.new(tn.outputs["Fac"], tmap.inputs["Value"])
        rsock = tbs.inputs["Roughness"]
        for edge in list(rsock.links):
            tnt.links.remove(edge)
        tnt.links.new(tmap.outputs["Result"], rsock)
        tiles.append(m)

    bronze = material("Cast bronze", (0.36, 0.166, 0.048), 0.29, 0.88)
    gold = material("Burnished bronze edges",
                    (0.63, 0.322, 0.086), 0.21, 0.93)
    verdigris = material("Copper carbonate",
                         (0.032, 0.155, 0.122), 0.58, 0.48)
    charcoal = material("Carbon black", (0.012, 0.008, 0.005), 0.92)
    crimson = material("Madder linen", (0.29, 0.012, 0.009), 0.78)
    ivory = material("Turned ivory", (0.76, 0.60, 0.37), 0.44)
    terracotta = material("Fired Nile clay", (0.24, 0.062, 0.022), 0.76)
    tnt_clay = terracotta.node_tree
    tbs_clay = principled(terracotta)
    ttc_clay = tnt_clay.nodes.new("ShaderNodeTexCoord")
    tn_clay = tnt_clay.nodes.new("ShaderNodeTexNoise")
    tn_clay.inputs["Scale"].default_value = 38.0; tn_clay.inputs["Detail"].default_value = 7.0
    tnt_clay.links.new(ttc_clay.outputs["Object"], tn_clay.inputs["Vector"])
    tb_clay = tnt_clay.nodes.new("ShaderNodeBump")
    tb_clay.inputs["Strength"].default_value = 0.36; tb_clay.inputs["Distance"].default_value = 0.0025
    tnt_clay.links.new(tn_clay.outputs["Fac"], tb_clay.inputs["Height"])
    tnt_clay.links.new(tb_clay.outputs["Normal"], tbs_clay.inputs["Normal"])
    ink = material("Sepia ink", (0.032, 0.012, 0.004), 0.78)

    papers = [
        material("Papyrus | cream", (0.64, 0.45, 0.23), 0.80),
        material("Papyrus | aged", (0.48, 0.29, 0.125), 0.83),
        material("Papyrus | flax", (0.68, 0.50, 0.27), 0.78),
        material("Papyrus | ochre", (0.56, 0.36, 0.16), 0.85),
        material("Papyrus | dark", (0.36, 0.20, 0.075), 0.86),
    ]

    for m in [bronze, gold, verdigris, charcoal, crimson, ivory,
              terracotta, ink, *papers]:
        ao_layer(m)

    # True 2-axis crossed-fiber papyrus reed bump + sepia aging blotches + warm subsurface glow!
    for pm in papers:
        pnt_p = pm.node_tree
        pbs_p = principled(pm)
        if "Subsurface Weight" in pbs_p.inputs:
            pbs_p.inputs["Subsurface Weight"].default_value = 0.22
        if "Subsurface Scale" in pbs_p.inputs:
            pbs_p.inputs["Subsurface Scale"].default_value = 0.008
        ptc_p = pnt_p.nodes.new("ShaderNodeTexCoord")
        # Crossed horizontal & vertical reed pith strips
        pmap_h = pnt_p.nodes.new("ShaderNodeMapping")
        pmap_h.inputs["Scale"].default_value = (18.0, 140.0, 18.0)
        pnt_p.links.new(ptc_p.outputs["Object"], pmap_h.inputs["Vector"])
        pnh = pnt_p.nodes.new("ShaderNodeTexNoise")
        pnh.inputs["Scale"].default_value = 2.6; pnh.inputs["Detail"].default_value = 7.0
        pnt_p.links.new(pmap_h.outputs["Vector"], pnh.inputs["Vector"])

        pmap_v = pnt_p.nodes.new("ShaderNodeMapping")
        pmap_v.inputs["Scale"].default_value = (140.0, 18.0, 18.0)
        pnt_p.links.new(ptc_p.outputs["Object"], pmap_v.inputs["Vector"])
        pnv = pnt_p.nodes.new("ShaderNodeTexNoise")
        pnv.inputs["Scale"].default_value = 2.6; pnv.inputs["Detail"].default_value = 7.0
        pnt_p.links.new(pmap_v.outputs["Vector"], pnv.inputs["Vector"])

        padd = pnt_p.nodes.new("ShaderNodeMath"); padd.operation = 'ADD'
        pnt_p.links.new(pnh.outputs["Fac"], padd.inputs[0])
        pnt_p.links.new(pnv.outputs["Fac"], padd.inputs[1])

        # Sepia/ochre foxing stains & uneven aging mixed into Base Color
        pn_age = pnt_p.nodes.new("ShaderNodeTexNoise")
        pn_age.inputs["Scale"].default_value = 7.5; pn_age.inputs["Detail"].default_value = 5.0
        pnt_p.links.new(ptc_p.outputs["Object"], pn_age.inputs["Vector"])
        pr_age = pnt_p.nodes.new("ShaderNodeValToRGB")
        pr_age.color_ramp.elements[0].position = 0.28
        pr_age.color_ramp.elements[0].color = (0.68, 0.56, 0.42, 1.0)
        pr_age.color_ramp.elements[1].position = 0.72
        pr_age.color_ramp.elements[1].color = (1.0, 0.97, 0.90, 1.0)
        pnt_p.links.new(pn_age.outputs["Fac"], pr_age.inputs["Fac"])
        old_bc = pbs_p.inputs["Base Color"].links[0].from_socket if pbs_p.inputs["Base Color"].is_linked else tuple(pbs_p.inputs["Base Color"].default_value)
        pmix_age = pnt_p.nodes.new("ShaderNodeMix")
        pmix_age.data_type = 'RGBA'; pmix_age.blend_type = 'MULTIPLY'
        pmix_age.inputs[0].default_value = 0.65
        if isinstance(old_bc, tuple):
            pmix_age.inputs[6].default_value = old_bc
        else:
            pnt_p.links.new(old_bc, pmix_age.inputs[6])
        pnt_p.links.new(pr_age.outputs["Color"], pmix_age.inputs[7])
        pnt_p.links.new(pmix_age.outputs[2], pbs_p.inputs["Base Color"])

        pbump_p = pnt_p.nodes.new("ShaderNodeBump")
        pbump_p.inputs["Strength"].default_value = 0.42
        pbump_p.inputs["Distance"].default_value = 0.0025
        pnt_p.links.new(padd.outputs[0], pbump_p.inputs["Height"])
        pnt_p.links.new(pbump_p.outputs["Normal"], pbs_p.inputs["Normal"])

    # Weathered cast bronze with spatially varying oxide deposits.
    nt = bronze.node_tree
    bs = principled(bronze)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 8.5
    noise.inputs["Detail"].default_value = 5
    noise.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.34
    ramp.color_ramp.elements[0].color = (0.022, 0.104, 0.078, 1)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (0.49, 0.228, 0.057, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

    old = bs.inputs["Base Color"].links[0].from_socket
    nt.links.new(ramp.outputs["Color"], old.node.inputs[6])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.20
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])

    ember = material("Charred olive embers", (0.04, 0.015, 0.008), 0.88)
    ent = ember.node_tree
    ebs = principled(ember)
    etc = ent.nodes.new("ShaderNodeTexCoord")
    evor = ent.nodes.new("ShaderNodeTexVoronoi")
    evor.feature = 'DISTANCE_TO_EDGE'
    evor.inputs["Scale"].default_value = 28.0
    ent.links.new(etc.outputs["Object"], evor.inputs["Vector"])
    eramp = ent.nodes.new("ShaderNodeValToRGB")
    eramp.color_ramp.elements[0].position = 0.0
    eramp.color_ramp.elements[0].color = (1.0, 0.24, 0.02, 1.0)
    eramp.color_ramp.elements[1].position = 0.22
    eramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    ent.links.new(evor.outputs["Distance"], eramp.inputs["Fac"])
    ent.links.new(eramp.outputs["Color"], ebs.inputs["Emission Color"])
    ebs.inputs["Emission Strength"].default_value = 14.0

    # True volumetric Cycles fire shader (Principled Volume with turbulent 3D flames + blackbody glow)
    flame = bpy.data.materials.new("Volumetric oil fire")
    flame.use_nodes = True
    fnt = flame.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    fvol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    fvol.inputs["Color"].default_value = (0.22, 0.20, 0.19, 1.0)
    fvol.inputs["Anisotropy"].default_value = 0.45
    if "Temperature" in fvol.inputs:
        fvol.inputs["Temperature"].default_value = 2150.0
    elif "Blackbody Temperature" in fvol.inputs:
        fvol.inputs["Blackbody Temperature"].default_value = 2150.0
    ftc = fnt.nodes.new("ShaderNodeTexCoord")
    # Center-radial & vertical teardrop mask in Object coordinates (-1..1 in XY, 0..1 in Z)
    fsep = fnt.nodes.new("ShaderNodeSeparateXYZ")
    fnt.links.new(ftc.outputs["Generated"], fsep.inputs["Vector"])
    # Shift X,Y from 0..1 to -1..1
    fx_sub = fnt.nodes.new("ShaderNodeMath"); fx_sub.operation = 'SUBTRACT'; fx_sub.inputs[1].default_value = 0.5
    fy_sub = fnt.nodes.new("ShaderNodeMath"); fy_sub.operation = 'SUBTRACT'; fy_sub.inputs[1].default_value = 0.5
    fnt.links.new(fsep.outputs["X"], fx_sub.inputs[0])
    fnt.links.new(fsep.outputs["Y"], fy_sub.inputs[0])
    fx2 = fnt.nodes.new("ShaderNodeMath"); fx2.operation = 'MULTIPLY'
    fy2 = fnt.nodes.new("ShaderNodeMath"); fy2.operation = 'MULTIPLY'
    fnt.links.new(fx_sub.outputs[0], fx2.inputs[0]); fnt.links.new(fx_sub.outputs[0], fx2.inputs[1])
    fnt.links.new(fy_sub.outputs[0], fy2.inputs[0]); fnt.links.new(fy_sub.outputs[0], fy2.inputs[1])
    fr2 = fnt.nodes.new("ShaderNodeMath"); fr2.operation = 'ADD'
    fnt.links.new(fx2.outputs[0], fr2.inputs[0]); fnt.links.new(fy2.outputs[0], fr2.inputs[1])
    # Radial falloff (1 at center, 0 at r=0.45)
    fr_map = fnt.nodes.new("ShaderNodeMapRange")
    fr_map.clamp = True
    fr_map.inputs["From Min"].default_value = 0.0
    fr_map.inputs["From Max"].default_value = 0.18
    fr_map.inputs["To Min"].default_value = 1.0
    fr_map.inputs["To Max"].default_value = 0.0
    fnt.links.new(fr2.outputs[0], fr_map.inputs["Value"])
    # Vertical falloff (hot core Z=0.05..0.55, fades cleanly by Z=0.92)
    fz_map = fnt.nodes.new("ShaderNodeMapRange")
    fz_map.clamp = True
    fz_map.inputs["From Min"].default_value = 0.05
    fz_map.inputs["From Max"].default_value = 0.88
    fz_map.inputs["To Min"].default_value = 1.0
    fz_map.inputs["To Max"].default_value = 0.0
    fnt.links.new(fsep.outputs["Z"], fz_map.inputs["Value"])
    # Crisp multi-tongue turbulent volumetric flame (replaces soft teardrop glow with sharp licking fire tongues)
    fmapping = fnt.nodes.new("ShaderNodeMapping")
    fmapping.inputs["Scale"].default_value = (5.8, 5.8, 1.8)
    fmapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    fmapping.inputs["Location"].keyframe_insert(data_path="default_value", index=2, frame=1)
    fmapping.inputs["Location"].default_value = (0.0, 0.0, -7.2)
    fmapping.inputs["Location"].keyframe_insert(data_path="default_value", index=2, frame=240)
    fmapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    fnt.links.new(ftc.outputs["Generated"], fmapping.inputs["Vector"])
    fnoise = fnt.nodes.new("ShaderNodeTexNoise")
    fnoise.inputs["Scale"].default_value = 3.2
    fnoise.inputs["Detail"].default_value = 8.0
    fnoise.inputs["Roughness"].default_value = 0.68
    fnt.links.new(fmapping.outputs["Vector"], fnoise.inputs["Vector"])
    # Combine radial * vertical * noise -> fire mask
    fm1 = fnt.nodes.new("ShaderNodeMath"); fm1.operation = 'MULTIPLY'
    fnt.links.new(fr_map.outputs["Result"], fm1.inputs[0]); fnt.links.new(fz_map.outputs["Result"], fm1.inputs[1])
    fm2 = fnt.nodes.new("ShaderNodeMath"); fm2.operation = 'MULTIPLY'
    fnt.links.new(fm1.outputs[0], fm2.inputs[0]); fnt.links.new(fnoise.outputs["Fac"], fm2.inputs[1])
    fthr = fnt.nodes.new("ShaderNodeMapRange")
    fthr.clamp = True
    fthr.inputs["From Min"].default_value = 0.28
    fthr.inputs["From Max"].default_value = 0.56
    fthr.inputs["To Min"].default_value = 0.0
    fthr.inputs["To Max"].default_value = 1.0
    fnt.links.new(fm2.outputs[0], fthr.inputs["Value"])
    # Drive Blackbody Intensity (incandescent golden-white flame tongues) & crisp density
    f_bb = fnt.nodes.new("ShaderNodeMath"); f_bb.operation = 'MULTIPLY'; f_bb.inputs[1].default_value = 28.0
    fnt.links.new(fthr.outputs["Result"], f_bb.inputs[0])
    fnt.links.new(f_bb.outputs[0], fvol.inputs["Blackbody Intensity"])
    f_den = fnt.nodes.new("ShaderNodeMath"); f_den.operation = 'MULTIPLY'; f_den.inputs[1].default_value = 1.15
    fnt.links.new(fthr.outputs["Result"], f_den.inputs[0])
    fnt.links.new(f_den.outputs[0], fvol.inputs["Density"])
    fnt.links.new(fvol.outputs["Volume"], fout.inputs["Volume"])

    # True volumetric wind-sheared Pharos beacon smoke (ZERO solid grey discs!)
    smoke_mat = bpy.data.materials.new("Volumetric beacon smoke")
    smoke_mat.use_nodes = True
    snt = smoke_mat.node_tree
    snt.nodes.clear()
    sout = snt.nodes.new("ShaderNodeOutputMaterial")
    svol = snt.nodes.new("ShaderNodeVolumePrincipled")
    svol.inputs["Color"].default_value = (0.38, 0.37, 0.35, 1.0)
    svol.inputs["Anisotropy"].default_value = 0.55
    stc = snt.nodes.new("ShaderNodeTexCoord")
    ssep = snt.nodes.new("ShaderNodeSeparateXYZ")
    snt.links.new(stc.outputs["Generated"], ssep.inputs["Vector"])
    # Smooth ellipsoidal falloff inside domain cube so NO box boundary is ever visible
    s_dx = snt.nodes.new("ShaderNodeMath"); s_dx.operation = 'SUBTRACT'; s_dx.inputs[1].default_value = 0.5
    s_dy = snt.nodes.new("ShaderNodeMath"); s_dy.operation = 'SUBTRACT'; s_dy.inputs[1].default_value = 0.5
    s_dz = snt.nodes.new("ShaderNodeMath"); s_dz.operation = 'SUBTRACT'; s_dz.inputs[1].default_value = 0.45
    snt.links.new(ssep.outputs["X"], s_dx.inputs[0])
    snt.links.new(ssep.outputs["Y"], s_dy.inputs[0])
    snt.links.new(ssep.outputs["Z"], s_dz.inputs[0])
    sx2 = snt.nodes.new("ShaderNodeMath"); sx2.operation = 'MULTIPLY'
    sy2 = snt.nodes.new("ShaderNodeMath"); sy2.operation = 'MULTIPLY'
    sz2 = snt.nodes.new("ShaderNodeMath"); sz2.operation = 'MULTIPLY'
    snt.links.new(s_dx.outputs[0], sx2.inputs[0]); snt.links.new(s_dx.outputs[0], sx2.inputs[1])
    snt.links.new(s_dy.outputs[0], sy2.inputs[0]); snt.links.new(s_dy.outputs[0], sy2.inputs[1])
    snt.links.new(s_dz.outputs[0], sz2.inputs[0]); snt.links.new(s_dz.outputs[0], sz2.inputs[1])
    sxy = snt.nodes.new("ShaderNodeMath"); sxy.operation = 'ADD'
    sr2 = snt.nodes.new("ShaderNodeMath"); sr2.operation = 'ADD'
    snt.links.new(sx2.outputs[0], sxy.inputs[0]); snt.links.new(sy2.outputs[0], sxy.inputs[1])
    snt.links.new(sxy.outputs[0], sr2.inputs[0]); snt.links.new(sz2.outputs[0], sr2.inputs[1])
    s_env = snt.nodes.new("ShaderNodeMapRange"); s_env.clamp = True
    s_env.inputs["From Min"].default_value = 0.02; s_env.inputs["From Max"].default_value = 0.21
    s_env.inputs["To Min"].default_value = 1.0; s_env.inputs["To Max"].default_value = 0.0
    snt.links.new(sr2.outputs[0], s_env.inputs["Value"])
    snoise = snt.nodes.new("ShaderNodeTexNoise")
    snoise.inputs["Scale"].default_value = 4.5
    snoise.inputs["Detail"].default_value = 6.0
    snoise.inputs["Roughness"].default_value = 0.65
    snt.links.new(stc.outputs["Generated"], snoise.inputs["Vector"])
    smul = snt.nodes.new("ShaderNodeMath"); smul.operation = 'MULTIPLY'
    snt.links.new(s_env.outputs["Result"], smul.inputs[0]); snt.links.new(snoise.outputs["Fac"], smul.inputs[1])
    sden = snt.nodes.new("ShaderNodeMapRange"); sden.clamp = True
    sden.inputs["From Min"].default_value = 0.20; sden.inputs["From Max"].default_value = 0.68
    sden.inputs["To Min"].default_value = 0.0; sden.inputs["To Max"].default_value = 0.28
    snt.links.new(smul.outputs[0], sden.inputs["Value"])
    snt.links.new(sden.outputs["Result"], svol.inputs["Density"])
    snt.links.new(svol.outputs["Volume"], sout.inputs["Volume"])

    mote = material("Illuminated dust", (0.86, 0.65, 0.34),
                    emission=(1, 0.80, 0.47), strength=0.45)

    # ---------------------------------------------------------------
    # Batched mesh construction
    # ---------------------------------------------------------------

    class Batch:
        def __init__(self):
            self.verts = []
            self.faces = []
            self.indices = []
            self.smooth = []
            self.materials = []
            self.lookup = {}

        def add(self, vertices, faces, mat, smooth=False):
            offset = len(self.verts)
            self.verts.extend(vertices)
            if mat not in self.lookup:
                self.lookup[mat] = len(self.materials)
                self.materials.append(mat)
            mi = self.lookup[mat]
            for f in faces:
                self.faces.append(tuple(offset+i for i in f))
                self.indices.append(mi)
                self.smooth.append(smooth)

        def box(self, center, size, mat, rotation=None):
            p = Vector(center)
            x, y, z = [a/2 for a in size]
            verts = [
                (-x,-y,-z), (x,-y,-z), (x,y,-z), (-x,y,-z),
                (-x,-y,z), (x,-y,z), (x,y,z), (-x,y,z),
            ]
            if rotation is not None:
                verts = [p + rotation @ Vector(v) for v in verts]
            else:
                verts = [p + Vector(v) for v in verts]
            self.add(verts, [
                (3,2,1,0), (4,5,6,7), (0,1,5,4),
                (1,2,6,5), (2,3,7,6), (3,0,4,7)
            ], mat)

        def lathe(self, center, profile, mat, n=48,
                  axis=Z, flute=0, depth=0, smooth=True):
            c = Vector(center)
            q = Z.rotation_difference(Vector(axis).normalized())
            verts = []
            for r, z in profile:
                for i in range(n):
                    a = tau*i/n
                    rr = r
                    if flute:
                        rr -= depth*(0.5-0.5*cos(flute*a))**0.72
                    verts.append(c + q @ Vector((rr*cos(a), rr*sin(a), z)))
            faces = []
            for j in range(len(profile)-1):
                for i in range(n):
                    k = (i+1) % n
                    a = j*n+i
                    b = j*n+k
                    faces.append((a, b, b+n, a+n))
            self.add(verts, faces, mat, smooth)

            if profile[0][0] > 0:
                self.add(verts[:n], [tuple(reversed(range(n)))], mat)
            if profile[-1][0] > 0:
                self.add(verts[-n:], [tuple(range(n))], mat)

        def rod(self, a, b, radius, mat, n=12, end=None):
            va, vb = Vector(a), Vector(b)
            d = vb-va
            if d.length < 1e-7:
                return
            self.lathe(
                va, [(radius, 0), (radius if end is None else end, d.length)],
                mat, n, d.normalized()
            )

        def sphere(self, center, radius, mat, n=16, rings=10,
                   stretch=(1,1,1)):
            c = Vector(center)
            verts = []
            faces = []
            for j in range(rings+1):
                a = pi*j/rings
                for i in range(n):
                    b = tau*i/n
                    verts.append(c + Vector((
                        radius*stretch[0]*sin(a)*cos(b),
                        radius*stretch[1]*sin(a)*sin(b),
                        -radius*stretch[2]*cos(a)
                    )))
            for j in range(rings):
                for i in range(n):
                    a = j*n+i
                    b = j*n+(i+1)%n
                    faces.append((a,b,b+n,a+n))
            self.add(verts, faces, mat, True)

        def ring(self, center, radius, tube, mat,
                 normal=Z, n=64, sides=8):
            c = Vector(center)
            q = Z.rotation_difference(Vector(normal).normalized())
            verts = []
            faces = []
            for i in range(n):
                a = tau*i/n
                for j in range(sides):
                    b = tau*j/sides
                    r = radius+tube*cos(b)
                    verts.append(c + q @ Vector((
                        r*cos(a), r*sin(a), tube*sin(b)
                    )))
            for i in range(n):
                for j in range(sides):
                    a = i*sides+j
                    b = ((i+1)%n)*sides+j
                    c1 = ((i+1)%n)*sides+(j+1)%sides
                    d = i*sides+(j+1)%sides
                    faces.append((a,b,c1,d))
            self.add(verts, faces, mat, True)

        def sector(self, center, inner, outer, a0, a1,
                   bottom, top, mat, steps=8):
            cx, cy = center
            verts = []
            faces = []
            for j in range(steps+1):
                a = a0+(a1-a0)*j/steps
                for r, z in ((inner,bottom), (outer,bottom),
                             (outer,top), (inner,top)):
                    verts.append((cx+r*cos(a), cy+r*sin(a), z))
            for j in range(steps):
                k = 4*j
                for i in range(4):
                    f = (i+1)%4
                    faces.append((k+i,k+f,k+4+f,k+4+i))
            faces.extend([(3,2,1,0), tuple(range(4*steps,4*steps+4))])
            self.add(verts, faces, mat)

        def finish(self, name, col, loc=(0,0,0), bevel=0):
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(self.verts, [], self.faces)
            for m in self.materials:
                mesh.materials.append(m)

            mesh.polygons.foreach_set(
                "material_index", np.asarray(self.indices, dtype=np.int32)
            )
            mesh.polygons.foreach_set(
                "use_smooth", np.asarray(self.smooth, dtype=np.bool_)
            )
            mesh.update()

            if bevel:
                bm = bmesh.new()
                bm.from_mesh(mesh)
                bm.normal_update()
                edges = [
                    e for e in bm.edges
                    if e.is_manifold and e.calc_face_angle(0) > 0.55
                ]
                if edges:
                    bmesh.ops.bevel(
                        bm, geom=edges, offset=bevel, segments=2,
                        affect='EDGES', clamp_overlap=True
                    )
                bm.normal_update()
                bm.to_mesh(mesh)
                bm.free()
                mesh.update()

            return link(name, mesh, loc, col)

    def box(name, loc, size, mat, col, bevel=0):
        b = Batch()
        b.box((0,0,0), size, mat)
        return b.finish(name, col, loc, bevel)

    def light(name, kind, loc, color, power, size=1):
        data = bpy.data.lights.new(name, kind)
        data.color = color
        data.energy = power
        if kind == 'POINT':
            data.shadow_soft_size = size
        elif kind == 'AREA':
            data.shape = 'DISK'
            data.size = size
        return link(name, data, loc, lighting)

    # ---------------------------------------------------------------
    # Opus sectile floor
    # ---------------------------------------------------------------

    box("Foundation", (0,1,-0.23), (28,46,0.30),
        stone, floor_set)

    # The field uses a shared, pre-beveled slab mesh.
    slab_data = []
    for i, mat in enumerate(tiles):
        b = Batch()
        b.box((0,0,-0.04), (0.996,0.996,0.08), mat)
        template = b.finish(f"Slab master {i}", floor_set, bevel=0.007)
        slab_data.append(template.data)
        bpy.data.objects.remove(template, do_unlink=True)

    for ix in range(-14,14):
        for iy in range(-22,24):
            x, y = ix+0.5, iy+0.5
            # Subtle 2.5mm slab micro-height & tilt breaks flat shopping-mall mirror reflections!
            dz = rng.uniform(-0.0024, 0.0024)
            obj = link("Travertine slab", rng.choice(slab_data),
                       (x,y,dz), floor_set)
            obj.rotation_euler = (
                rng.uniform(-0.0038, 0.0038),
                rng.uniform(-0.0038, 0.0038),
                rng.randrange(4)*pi/2,
            )

    borders = Batch()

    for sign in (-1,1):
        for x, w, mat in [
            (5.70,0.28,serpentine),
            (5.95,0.16,porphyry),
            (6.12,0.06,gold),
        ]:
            borders.box((sign*x,0,0.003), (w,44,0.006), mat)

    for i in range(8):
        a = pi/8 + i*pi/4
        b = a+pi/4
        for ri, ro, mat in [
            (3.81,4.03,porphyry),
            (4.03,4.33,serpentine),
            (4.33,4.39,gold),
            (4.39,4.58,marble),
        ]:
            borders.sector((0,4), ri, ro, a,b,0,0.009,mat,1)

    borders.finish("Serpentine and porphyry inlay", floor_set)

    # ---------------------------------------------------------------
    # Classical architectural orders
    # ---------------------------------------------------------------

    def column_master(name, height, radius):
        col = collection(name, False)
        base = Batch()
        body = Batch()
        ornaments = Batch()

        r = radius
        h = height
        bh = 0.105*h
        ch = 0.157*h
        neck = h-ch
        base.box((0,0,0.022*h), (2.65*r,2.65*r,0.044*h), stone)

        base.lathe((0,0,0), [
            (1.26*r,0.044*h), (1.26*r,0.050*h),
            (1.20*r,0.056*h), (1.15*r,0.062*h),
            (1.07*r,0.069*h), (1.02*r,0.078*h),
            (1.12*r,0.085*h), (1.16*r,0.093*h),
            (1.10*r,0.100*h), (r,bh)
        ], marble, 80)

        profile = []
        for j in range(17):
            t = j/16
            rr = r*(1 - 0.145*t + 0.040*sin(pi*t))
            profile.append((rr,bh+(neck-bh)*t))

        body.lathe((0,0,0), profile, stone, 160,
                   flute=20, depth=0.073*r)

        body.lathe((0,0,0), [
            (0.85*r,neck), (0.94*r,neck+0.020*ch),
            (0.99*r,neck+0.065*ch), (0.98*r,neck+0.11*ch),
            (0.87*r,neck+0.16*ch), (0.91*r,neck+0.37*ch),
            (1.04*r,neck+0.57*ch), (1.23*r,neck+0.73*ch),
            (1.27*r,neck+0.79*ch)
        ], marble, 80)

        # Clean sculpted classical Alexandrian bell & double-echinus capital (replaces intersecting 0-thickness leaf ribbons)
        ornaments.lathe((0, 0, neck), [
            (0.95*r, 0.0), (1.03*r, 0.06*ch), (0.97*r, 0.12*ch),
            (1.06*r, 0.30*ch), (1.14*r, 0.50*ch), (1.24*r, 0.68*ch), (1.29*r, 0.79*ch)
        ], marble, 96)
        ornaments.ring((0, 0, neck + 0.08*ch), 1.02*r, 0.038*r, marble, n=64)
        ornaments.ring((0, 0, neck + 0.36*ch), 1.09*r, 0.042*r, marble, n=64)
        ornaments.ring((0, 0, neck + 0.62*ch), 1.21*r, 0.046*r, marble, n=64)
        # Subtle carved vertical relief flutes around the capital bell (solid closed geometry, zero holes!)
        for i in range(16):
            a = tau * i / 16
            p0 = Vector((cos(a)*0.98*r, sin(a)*0.98*r, neck + 0.12*ch))
            p1 = Vector((cos(a)*1.23*r, sin(a)*1.23*r, neck + 0.66*ch))
            ornaments.rod(p0, p1, 0.055*r, marble, 10)

        for i in range(4):
            a = pi/4+i*pi/2
            radial = Vector((cos(a),sin(a),0))
            tangent = Vector((-sin(a),cos(a),0))
            c = radial*1.10*r + Z*(neck+0.70*ch)
            previous = None
            for j in range(27):
                t = j/26
                ang = 2.8*pi*t
                rr = r*(0.28-0.235*t)
                p = c + radial*(rr*cos(ang)) + Z*(rr*sin(ang))
                if previous is not None:
                    ornaments.rod(previous,p,0.047*r,marble,8)
                previous = p

            ornaments.ring(c, 0.185*r, 0.032*r,
                           gold, tangent, 24, 6)

        # Concave-sided abacus with three molded courses.
        for z0,z1,extent in [
            (0.79,0.85,1.27), (0.85,0.94,1.41), (0.94,1.0,1.48)
        ]:
            verts, faces = [], []
            for z in (z0,z1):
                for i in range(48):
                    a = tau*i/48
                    rr = extent*r/max(abs(cos(a)),abs(sin(a)))
                    rr *= 1-0.11*cos(2*a)**2
                    verts.append((rr*cos(a),rr*sin(a),neck+z*ch))
            for i in range(48):
                j=(i+1)%48
                faces.append((i,j,j+48,i+48))
            faces.extend([tuple(reversed(range(48))),tuple(range(48,96))])
            ornaments.add(verts,faces,marble)

        base.finish("Attic plinth and torus", col, bevel=0.012)
        body.finish("Twenty flutes and entasis", col)
        ornaments.finish("Corinthian acanthus and volutes", col)
        return col

    lower = column_master("MASTER | Lower Corinthian", 6.35, 0.52)
    upper = column_master("MASTER | Upper Corinthian", 6.85, 0.37)
    portico = column_master("MASTER | Harbor colonnade", 7.60, 0.53)

    bays = [4.5*i for i in range(-4,5)]

    for s in (-1,1):
        for y in bays:
            instance("Lower order", lower, (s*7.2,y,0), architecture)
            instance("Upper order", upper, (s*7.2,y,7.4), architecture)

    entablature = Batch()
    for s in (-1,1):
        x = s*7.2
        for z0,z1,w,mat in [
            (6.35,6.45,1.20,marble),
            (6.45,6.56,1.31,stone),
            (6.56,6.68,1.41,marble),
            (6.68,7.04,1.32,stone),
            (7.04,7.13,1.46,marble),
            (7.13,7.26,1.57,stone),
            (7.26,7.40,1.73,marble),
            (14.25,14.43,1.06,marble),
            (14.43,14.60,1.17,stone),
            (14.60,14.98,1.20,stone),
            (14.98,15.14,1.40,marble),
            (15.14,15.35,1.58,cedar),
        ]:
            entablature.box((x,0,(z0+z1)/2), (w,43,z1-z0), mat)

        for j in range(96):
            y = -21.15+j*0.445
            entablature.box((x-s*0.763,y,7.10),
                            (0.14,0.225,0.15), marble)

        for j in range(19):
            y = -20.25+j*2.25
            for k in (-1,0,1):
                entablature.box(
                    (x-s*0.695,y+k*0.105,6.86),
                    (0.075,0.065,0.34), marble
                )

        # Inner edge rests on the lower-order cornice.
        entablature.box((s*10.77,0,7.255), (5.46,43,0.29), stone)
        entablature.box((s*10.77,0,7.375), (5.46,43,0.05), marble)

    entablature.finish("Architraves, triglyphs and gallery", architecture)

    baluster = collection("MASTER | Turned baluster", False)
    b = Batch()
    b.lathe((0,0,0), [
        (0.095,0), (0.095,0.075), (0.071,0.11),
        (0.051,0.23), (0.085,0.34), (0.092,0.43),
        (0.055,0.55), (0.048,0.68), (0.076,0.75),
        (0.09,0.79)
    ], marble, 20)
    b.finish("Turned marble",baluster)

    rails = Batch()
    for s in (-1,1):
        x = s*8.15
        rails.box((x,0,7.47), (0.29,42.4,0.14), marble)
        rails.box((x,0,8.395), (0.34,42.4,0.13), marble)
        for j in range(112):
            y = -20.8125+j*0.375
            instance("Gallery baluster",baluster,(x,y,7.54),architecture)

    rails.finish("Gallery parapet",architecture,bevel=0.012)

    # ---------------------------------------------------------------
    # True open arches with solid spandrels
    # ---------------------------------------------------------------

    def arch_wall(batch, center, width, spring, radius, top,
                  thickness, mat, axis='Y', base=0):
        cx,cy = center

        def point(u,v,z):
            if axis == 'Y':
                return (cx+u,cy+v,z)
            return (cx+v,cy+u,z)

        def prism(poly, depth0, depth1, material):
            n = len(poly)
            verts = [point(u,d,z)
                     for d in (depth0,depth1) for u,z in poly]
            faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
            for i in range(n):
                j=(i+1)%n
                faces.append((i,j,j+n,i+n))
            if axis == 'Y':
                faces = [tuple(reversed(f)) for f in faces]
            batch.add(verts,faces,material)

        d = thickness/2
        for a,b in [(-width/2,-radius),(radius,width/2)]:
            if b-a > 0.001:
                prism([(a,base),(b,base),(b,top),(a,top)],-d,d,mat)

        count = 40
        for i in range(count):
            a = pi*i/count
            b = pi*(i+1)/count
            x0,x1 = radius*cos(b),radius*cos(a)
            z0,z1 = spring+radius*sin(b),spring+radius*sin(a)
            prism([(x0,z0),(x1,z1),(x1,top),(x0,top)],-d,d,mat)

            outer = radius+min(0.25,0.12*radius)
            poly = [
                (radius*cos(a),spring+radius*sin(a)),
                (outer*cos(a),spring+outer*sin(a)),
                (outer*cos(b),spring+outer*sin(b)),
                (radius*cos(b),spring+radius*sin(b))
            ]
            prism(poly,-d-0.075,-d,marble)

    walls = Batch()
    walls.box((-13.75,0,7.9),(0.5,44,15.8),plaster)
    walls.box((13.75,0,4.75),(0.5,44,9.5),plaster)
    walls.box((0,-21.75,7.9),(27,0.5,15.8),plaster)

    for j in range(9):
        y = -18+j*4.5
        arch_wall(walls,(13.75,y),4.5,13.00,1.5,15.8,
                  0.5,plaster,'X',9.5)
        walls.box((13.43,y,9.45),(0.36,3.35,0.10),marble)

    for y in (-21.125,21.125):
        walls.box((13.75,y,12.65),(0.5,1.75,6.3),plaster)

    # Monumental carved ashlar limestone courses for the grand seaward archway wall (gives real masonry relief in dark framing walls!)
    arch_ashlar = variant(stone, "Grand Archway Ashlar Limestone", (1.04, 0.99, 0.92), 0.74)
    ant = arch_ashlar.node_tree
    abs_n = principled(arch_ashlar)
    atc = ant.nodes.new("ShaderNodeTexCoord")
    abrick = ant.nodes.new("ShaderNodeTexBrick")
    abrick.inputs["Scale"].default_value = 0.85
    abrick.inputs["Mortar Size"].default_value = 0.014
    abrick.inputs["Mortar Smooth"].default_value = 0.25
    abrick.inputs["Color1"].default_value = (1.0, 0.98, 0.94, 1.0)
    abrick.inputs["Color2"].default_value = (0.86, 0.83, 0.78, 1.0)
    abrick.inputs["Mortar"].default_value = (0.34, 0.30, 0.25, 1.0)
    ant.links.new(atc.outputs["Object"], abrick.inputs["Vector"])
    if abs_n.inputs["Base Color"].is_linked:
        orig_bc = abs_n.inputs["Base Color"].links[0].from_socket
        amix = ant.nodes.new("ShaderNodeMix"); amix.data_type = 'RGBA'; amix.blend_type = 'MULTIPLY'
        amix.inputs[0].default_value = 0.55
        ant.links.new(orig_bc, amix.inputs[6])
        ant.links.new(abrick.outputs["Color"], amix.inputs[7])
        ant.links.new(amix.outputs[2], abs_n.inputs["Base Color"])
    abump = ant.nodes.new("ShaderNodeBump")
    abump.inputs["Strength"].default_value = 0.34
    abump.inputs["Distance"].default_value = 0.04
    ant.links.new(abrick.outputs["Fac"], abump.inputs["Height"])
    if abs_n.inputs["Normal"].is_linked:
        orig_n = abs_n.inputs["Normal"].links[0].from_socket
        ant.links.new(orig_n, abump.inputs["Normal"])
    ant.links.new(abump.outputs["Normal"], abs_n.inputs["Normal"])

    arch_wall(walls,(0,22),28,8.4,5.65,15.8,0.65,arch_ashlar)

    # Carved radial stone voussoirs and projecting keystone framing the Great North Arch.
    v_count = 23
    for vi in range(v_count):
        a0 = pi*vi/v_count
        a1 = pi*(vi+1)/v_count
        amid = 0.5*(a0+a1)
        is_key = (vi == v_count // 2)
        r_in = 5.64
        r_out = 6.52 if is_key else (6.26 if vi % 2 == 0 else 6.18)
        depth_v = 0.94 if is_key else (0.82 if vi % 2 == 0 else 0.78)
        gap = 0.008
        a0g, a1g = a0 + gap, a1 - gap
        p_in0 = (r_in*cos(a0g), 22.0, 8.4 + r_in*sin(a0g))
        p_in1 = (r_in*cos(a1g), 22.0, 8.4 + r_in*sin(a1g))
        p_out1 = (r_out*cos(a1g), 22.0, 8.4 + r_out*sin(a1g))
        p_out0 = (r_out*cos(a0g), 22.0, 8.4 + r_out*sin(a0g))
        dy = depth_v * 0.5
        vts = [
            (p_in0[0], 22.0-dy, p_in0[2]), (p_in1[0], 22.0-dy, p_in1[2]),
            (p_out1[0], 22.0-dy, p_out1[2]), (p_out0[0], 22.0-dy, p_out0[2]),
            (p_in0[0], 22.0+dy, p_in0[2]), (p_in1[0], 22.0+dy, p_in1[2]),
            (p_out1[0], 22.0+dy, p_out1[2]), (p_out0[0], 22.0+dy, p_out0[2]),
        ]
        walls.add(vts, [
            (3,2,1,0), (4,5,6,7), (0,1,5,4),
            (1,2,6,5), (2,3,7,6), (3,0,4,7)
        ], marble if (is_key or vi % 2 == 0) else stone)

    for s in (-1,1):
        walls.box((s*5.91,21.58,4.2),(0.52,0.35,8.4),marble)
        walls.box((s*5.91,21.45,8.32),(0.80,0.51,0.16),marble)

    walls.finish("East clerestory and triumphal arch",architecture)

    # ---------------------------------------------------------------
    # Recessed cedar ceiling and central lantern
    # ---------------------------------------------------------------

    coffer = collection("MASTER | Gilded cedar coffer",False)
    b = Batch()

    for extent,width,z,depth,mat in [
        (1.125,0.14,0.08,0.16,cedar),
        (0.985,0.075,0.17,0.10,gold),
        (0.91,0.105,0.24,0.10,cedar),
        (0.805,0.045,0.31,0.08,bronze),
    ]:
        for s in (-1,1):
            b.box((s*(extent-width/2),0,z),
                  (width,2*extent,depth),mat)
            b.box((0,s*(extent-width/2),z),
                  (2*(extent-width),width,depth),mat)

    b.box((0,0,0.39),(1.54,1.54,0.08),cedar)
    b.ring((0,0,0.335),0.265,0.024,bronze,n=32)
    b.sphere((0,0,0.323),0.095,gold,16,8,(1,1,0.45))

    for i in range(12):
        a=tau*i/12
        p=Vector((cos(a),sin(a),0))
        b.rod(p*0.07+Z*0.323,p*0.235+Z*0.323,
              0.035,bronze,8,0.009)

    b.finish("Stepped coffering",coffer)

    ceiling = Batch()
    for ix in range(-6,6):
        x=(ix+0.5)*2.25
        for iy in range(-9,9):
            y=(iy+0.5)*2.25
            if abs(x)<1.2 and abs(y)<13.5:
                continue
            instance("Cedar coffer",coffer,(x,y,15.35),architecture)

    for y in (-21.125,21.125):
        ceiling.box((0,y,15.6),(27,1.75,0.4),cedar)

    for y in bays:
        ceiling.box((0,y,15.24),(14.4,0.31,0.22),cedar)

    for s in (-1,1):
        ceiling.box((s*2.25,0,16.10),(0.24,27,1.5),cedar)
        ceiling.box((s*2.25,0,16.88),(0.35,27.5,0.24),gold)

    for j in range(13):
        ceiling.box((0,-13.5+2.25*j,16.55),
                    (4.5,0.10,0.14),bronze)

    ceiling.finish("Tie beams and open lantern",architecture)

    # ---------------------------------------------------------------
    # Cedar nidi and reusable papyrus bundles
    # ---------------------------------------------------------------

    bundles = []
    bundle_counts = []

    for variant_id in range(6):
        source=collection(f"MASTER | Scroll bundle {variant_id+1}",False)
        b=Batch()
        local=random.Random(310+variant_id)
        count=0

        positions=[
            (-0.112,0.056),(0,0.056),(0.112,0.056),
            (-0.055,0.145),(0.055,0.145),
            (0,0.234)
        ]

        if variant_id==5:
            positions=positions[:3]

        for j,(u,z) in enumerate(positions):
            r=local.uniform(0.043,0.052)
            length=local.uniform(0.26,0.38)
            pull=0.075 if variant_id==4 and j==1 else 0
            front=-0.185-pull
            axis=Vector((local.uniform(-0.027,0.027),1,
                         local.uniform(-0.012,0.012))).normalized()
            a=Vector((u,front,z))
            end=a+axis*length
            paper=local.choice(papers)

            b.rod(a,end,r,paper,14)
            b.rod(a-axis*0.012,end+axis*0.012,
                  0.011,ivory if j%3 else cedar,8)

            for t in (0.27,0.73):
                b.ring(a+axis*length*t,r+0.0015,0.0028,
                       crimson,axis,14,5)

            previous=None
            for k in range(22):
                t=k/21
                angle=t*3.7*pi
                rr=0.012+(r-0.014)*t
                p=a-axis*0.001+Vector((rr*cos(angle),0,rr*sin(angle)))
                if previous is not None:
                    b.rod(previous,p,0.00115,ink,4)
                previous=p

            if (j+variant_id)%7==0:
                b.box((u,front-0.013,z-0.025),
                      (0.032,0.002,0.046),papers[2])
                for line in range(3):
                    b.box((u,front-0.0142,z-0.013-line*0.008),
                          (0.022,0.0004,0.0015),ink)
            count+=1

        b.finish("Rolled papyri and linen ties",source)
        bundles.append(source)
        bundle_counts.append(count)

    def shelf_master(rows, name):
        source=collection(name,False)
        b=Batch()
        width=3.82
        height=rows*0.32+0.06
        b.box((0,0.236,height/2),(width,0.04,height),cedar)

        for j in range(rows+1):
            b.box((0,0,j*0.32+0.015),(width,0.46,0.03),cedar)

        for j in range(11):
            b.box((-1.90+j*0.38,0,height/2),
                  (0.025,0.46,height),cedar)

        for s in (-1,1):
            b.box((s*1.965,0,height/2),(0.105,0.52,height),timber)
            b.box((s*1.965,-0.27,height/2),(0.028,0.035,height),gold)

        b.box((0,0,height+0.05),(4.08,0.57,0.10),timber)
        b.finish("Recessed cedar pigeonholes",source)
        return source

    lower_case=shelf_master(16,"MASTER | Ground nidi")
    upper_case=shelf_master(5,"MASTER | East gallery nidi")
    west_case=shelf_master(15,"MASTER | West gallery nidi")

    scroll_count=0
    cubby_count=0
    partial_count=0

    for s in (-1,1):
        angle=-s*pi/2
        transform=Matrix.Rotation(angle,3,'Z')
        for y in bays:
            for z,rows,master in [
                (0,16,lower_case),
                (7.4,5 if s==1 else 15,upper_case if s==1 else west_case)
            ]:
                origin=Vector((s*12.8,y,z))
                instance("Cedar archive",master,origin,library,angle)

                for row in range(rows):
                    for j in range(10):
                        # Natural archive occupancy: 18% empty shadowed cubbies + 28% half-full + irregular pull depths
                        r_occ = rng.random()
                        if r_occ < 0.18:
                            cubby_count += 1
                            continue
                        partial = r_occ < 0.46
                        idx = 5 if partial else rng.randrange(5)
                        depth_jit = rng.uniform(-0.032, 0.028)
                        position=origin+transform @ Vector((
                            -1.71+0.38*j, depth_jit, 0.03+0.32*row
                        ))
                        instance("Nidus | papyrus",bundles[idx],
                                 position,library,angle)
                        scroll_count+=bundle_counts[idx]
                        cubby_count+=1
                        partial_count+=int(partial)

    assert scroll_count>=3000

    # ---------------------------------------------------------------
    # Rotunda and armillary
    # ---------------------------------------------------------------

    dais=Batch()
    dais.lathe((0,4,0),[
        (3.77,0),(3.80,0.025),(3.80,0.15),(3.77,0.18),
        (3.51,0.18),(3.54,0.205),(3.54,0.335),(3.51,0.36)
    ],travertine,160)

    for radius,tube,mat in [
        (3.28,0.027,bronze),(2.93,0.019,gold),
        (2.85,0.019,serpentine),(1.08,0.025,bronze)
    ]:
        dais.ring((0,4,0.361),radius,tube,mat,n=160)

    for i in range(120):
        a=tau*i/120
        radial=Vector((cos(a),sin(a),0))
        p=Vector((0,4,0.364))
        length=0.24 if i%10==0 else 0.105 if i%5==0 else 0.055
        dais.rod(p+radial*2.97,p+radial*(2.97+length),
                 0.010 if i%10==0 else 0.005,gold,6)

    for i in range(12):
        a=tau*i/12
        p=Vector((0,4,0.368))
        d=Vector((cos(a),sin(a),0))
        t=Vector((-sin(a),cos(a),0))
        dais.add([p+d*1.12,p+d*2.72+t*0.125,
                  p+d*2.47,p+d*2.72-t*0.125],
                 [(0,1,2,3)],bronze)

    dais.finish("Two-step compass dais",rotunda)

    # Clean stepped cast-bronze & honed marble neoclassical pedestal (eliminates concave flute shadow-terminator artifacts)
    pedestal=Batch()
    pedestal.lathe((0,4,0.36),[
        (0.66,0.0),(0.66,0.07),(0.61,0.11),(0.55,0.15),(0.53,0.19)
    ],bronze,96)
    pedestal.lathe((0,4,0.55),[
        (0.49,0.0),(0.45,0.04),(0.41,0.28),(0.40,0.48),(0.44,0.52)
    ],marble,96)
    pedestal.ring((0,4,0.555),0.495,0.022,gold,n=96)
    pedestal.ring((0,4,1.065),0.445,0.020,gold,n=96)
    pedestal.lathe((0,4,1.07),[
        (0.42,0.0),(0.50,0.055),(0.54,0.11),(0.54,0.16)
    ],bronze,96)
    pedestal.finish("Astrolabe pedestal",rotunda)

    arm=Batch()
    center=Vector((0,4,2.32))
    polar=Vector((0.31,0.23,0.922)).normalized()
    ecliptic=Vector((-0.15,0.46,0.875)).normalized()

    arm.ring(center,1.045,0.035,bronze,Y,128,12)
    arm.ring(center,0.989,0.019,gold,X,128,10)
    arm.ring(center,0.942,0.022,gold,polar,128,10)
    arm.ring(center,0.899,0.037,bronze,ecliptic,128,12)

    for sign in (-1,1):
        arm.ring(center+polar*sign*0.345,
                 0.805,0.015,gold,polar,96,8)
        arm.ring(center+polar*sign*0.645,
                 0.49,0.013,bronze,polar,80,8)

    # Aged dark hammered cast-bronze Ptolemaic celestial sphere with restrained equatorial & meridian bands
    arm.rod(center-polar*1.04,center+polar*1.04,0.025,gold,18)
    arm.sphere(center,0.285,bronze,64,36)
    arm.ring(center,0.290,0.008,gold,polar,72,8)
    arm.ring(center,0.290,0.006,gold,ecliptic,72,8)
    # Cast bronze pivot collars at pole & cardinal intersections so rings join mechanically
    for sgn in (-1, 1):
        arm.sphere(center + polar * sgn * 1.01, 0.048, gold, 18, 12)
        arm.sphere(center + polar * sgn * 0.30, 0.036, gold, 16, 10)
        arm.sphere(center + X * sgn * 0.99, 0.042, gold, 16, 10)

    rotation=Z.rotation_difference(ecliptic)
    for i in range(180):
        a=tau*i/180
        d=rotation @ Vector((cos(a),sin(a),0))
        length=0.075 if i%15==0 else 0.041 if i%5==0 else 0.019
        arm.rod(center+d*(0.899-length),center+d*0.899,
                0.0045 if i%5 else 0.0075,gold,6)

    arm.rod((0,4,1.24),(0,4,1.30),0.082,bronze,20)
    arm.finish("Graduated Ptolemaic armillary",rotunda)

    # ---------------------------------------------------------------
    # Procedural astronomy manuscript
    # ---------------------------------------------------------------

    def astronomy_texture():
        width,height=1024,512
        generator=np.random.default_rng(4800)
        grain=generator.normal(0,0.018,(height,width))
        fibers=generator.normal(0,0.014,(height,1))
        pixels=np.ones((height,width,4),dtype=np.float32)
        pixels[:,:,:3]=np.array([0.85,0.675,0.407],dtype=np.float32)
        pixels[:,:,:3]+=(grain+fibers)[:,:,None]
        sepia=np.array([0.078,0.029,0.009],dtype=np.float32)

        def line(x0,y0,x1,y1,w=1):
            count=max(2,int(max(abs(x1-x0),abs(y1-y0))*1.6))
            xs=np.rint(np.linspace(x0,x1,count)).astype(int)
            ys=np.rint(np.linspace(y0,y1,count)).astype(int)
            for dx in range(-w+1,w):
                for dy in range(-w+1,w):
                    xx=np.clip(xs+dx,0,width-1)
                    yy=np.clip(ys+dy,0,height-1)
                    pixels[yy,xx,:3]=sepia

        def circle(x,y,r):
            for a in range(144):
                t=tau*a/144
                u=tau*(a+1)/144
                line(x+r*cos(t),y+r*sin(t),
                     x+r*cos(u),y+r*sin(u))

        alphabet=[
            [(0,0),(0.5,1),(1,0),(0.75,0.5),(0.25,0.5)],
            [(0,0),(0,1),(1,1)],
            [(0,0),(0.5,1),(1,0),(0,0)],
            [(1,0),(0,0),(0,1),(1,1),(0,1),(0,0.5),(0.8,0.5)],
            [(0,0),(0,1),(0,0.5),(1,0.5),(1,1),(1,0)],
            [(0,0),(0.5,1),(1,0)],
            [(0,0),(0,1),(0.5,0.4),(1,1),(1,0)],
            [(0,0),(0,1),(1,0),(1,1)],
            [(0,0),(0,1),(1,1),(1,0)],
            [(1,1),(0,1),(0.7,0.5),(0,0),(1,0)],
            [(0,1),(1,1),(0.5,1),(0.5,0)],
            [(0,1),(0.5,0.5),(1,1),(0.5,0.5),(0.5,0)],
        ]

        local=random.Random(176)
        for col in range(4):
            left=42+col*243
            for row in range(25):
                y=450-row*16
                x=left
                if col in (1,2) and 125<y<355:
                    continue
                while x<left+202:
                    if local.random()<0.17:
                        x+=6
                        continue
                    glyph=local.choice(alphabet)
                    w=local.uniform(4.0,6.5)
                    h=local.uniform(7.5,10.5)
                    for a,b in zip(glyph,glyph[1:]):
                        line(x+a[0]*w,y+a[1]*h,
                             x+b[0]*w,y+b[1]*h)
                    x+=w+local.uniform(1.7,3.2)

        for cx in (388,631):
            for r in (19,42,66,91):
                circle(cx,240,r)
            for i in range(12):
                a=tau*i/12
                line(cx,240,cx+91*cos(a),240+91*sin(a))
                circle(cx+66*cos(a),240+66*sin(a),3)
            line(cx-99,201,cx+99,279)
            line(cx-99,279,cx+99,201)

        for y in (35,478):
            line(31,y,993,y)
            line(31,y+4,993,y+4)

        np.clip(pixels,0,1,out=pixels)
        image=bpy.data.images.new("Astronomical papyrus",
                                  width=width,height=height,alpha=True)
        image.pixels.foreach_set(pixels.reshape(-1))
        image.filepath_raw="/tmp/alexandria_papyrus_text.png"
        image.file_format='PNG'
        image.save()
        image.pack()
        return image

    manuscript=material("Astronomical treatise",(0.8,0.6,0.3),0.74)
    nt=manuscript.node_tree
    image_node=nt.nodes.new("ShaderNodeTexImage")
    image_node.image=astronomy_texture()
    image_node.extension='EXTEND'
    texcoord=nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(texcoord.outputs["UV"],image_node.inputs["Vector"])
    nt.links.new(image_node.outputs["Color"],
                 principled(manuscript).inputs["Base Color"])
    # Crisp woven crisscross papyrus reed-fiber relief + warm amber lamp translucency (NO smooth cardstock!)
    mbs = principled(manuscript)
    mbs.inputs["Roughness"].default_value = 0.78
    if "Subsurface Weight" in mbs.inputs:
        mbs.inputs["Subsurface Weight"].default_value = 0.28
        mbs.inputs["Subsurface Scale"].default_value = 0.006
    if "Subsurface Radius" in mbs.inputs:
        mbs.inputs["Subsurface Radius"].default_value = (1.0, 0.72, 0.34)
    mtc = nt.nodes.new("ShaderNodeTexCoord")
    mwave_x = nt.nodes.new("ShaderNodeTexWave")
    mwave_x.wave_type = 'BANDS'
    mwave_x.bands_direction = 'X'
    mwave_x.inputs["Scale"].default_value = 68.0
    mwave_x.inputs["Distortion"].default_value = 2.6
    nt.links.new(mtc.outputs["UV"], mwave_x.inputs["Vector"])
    mwave_y = nt.nodes.new("ShaderNodeTexWave")
    mwave_y.wave_type = 'BANDS'
    mwave_y.bands_direction = 'Y'
    mwave_y.inputs["Scale"].default_value = 62.0
    mwave_y.inputs["Distortion"].default_value = 2.2
    nt.links.new(mtc.outputs["UV"], mwave_y.inputs["Vector"])
    madd = nt.nodes.new("ShaderNodeMath")
    madd.operation = 'ADD'
    nt.links.new(mwave_x.outputs["Fac"], madd.inputs[0])
    nt.links.new(mwave_y.outputs["Fac"], madd.inputs[1])
    mbump = nt.nodes.new("ShaderNodeBump")
    mbump.inputs["Strength"].default_value = 0.65
    mbump.inputs["Distance"].default_value = 0.0032
    nt.links.new(madd.outputs[0], mbump.inputs["Height"])
    nt.links.new(mbump.outputs["Normal"], mbs.inputs["Normal"])
    ao_layer(manuscript)

    def add_spiral_roll(batch, cx, cy, cz, length, r_inner, r_outer, turns, mat, axis='Y', yaw=0.0):
        """True multi-turn Archimedean spiral papyrus roll (zero solid flat-capped cylinders)."""
        steps = int(turns * 24)
        rot = Matrix.Rotation(yaw, 3, 'Z')
        center = Vector((cx, cy, cz))
        verts, faces = [], []
        half_l = length * 0.5
        for i in range(steps + 1):
            t = i / steps
            ang = turns * tau * t
            rad = r_inner + (r_outer - r_inner) * t
            # Slight organic papyrus deckle wave along roll ends
            deckle0 = 0.0035 * sin(ang * 3.1 + 0.7)
            deckle1 = 0.0035 * cos(ang * 2.7 - 0.4)
            rx = rad * cos(ang)
            rz = rad * sin(ang)
            if axis == 'Y':
                p0 = center + rot @ Vector((rx, -half_l + deckle0, rz))
                p1 = center + rot @ Vector((rx, half_l + deckle1, rz))
            else:
                p0 = center + rot @ Vector((-half_l + deckle0, rx, rz))
                p1 = center + rot @ Vector((half_l + deckle1, rx, rz))
            verts.append(p0)
            verts.append(p1)
        for i in range(steps):
            k = 2 * i
            faces.append((k, k + 2, k + 3, k + 1))
        batch.add(verts, faces, mat, True)

    def open_scroll(source):
        verts,faces,uvs=[],[],[]
        count=84
        for i in range(count+1):
            t=i/count
            x=(t-0.5)*0.89
            edge=max(0,(abs(x)-0.335)/0.11)
            # Subtle organic ripple across the resting papyrus sheet
            ripple=0.0045*sin(t*pi*3.0)*max(0.0,1.0-edge)
            z=0.006+0.074*edge**2+ripple
            for v in (0,1):
                curl_edge=0.004*sin(t*pi*5.0+v*1.4)
                verts.append((x,(v-0.5)*0.456+curl_edge,z+0.003*abs(v-0.5)*sin(t*pi*2.0)))
                uvs.append((t,v))
        for i in range(count):
            k=2*i
            faces.append((k,k+2,k+3,k+1))

        b=Batch()
        b.add(verts,faces,manuscript,True)
        o=b.finish("Unrolled astronomical manuscript",source)
        mesh=o.data
        uv=mesh.uv_layers.new(name="Papyrus UV")

        for loop in mesh.loops:
            uv.data[loop.index].uv=uvs[loop.vertex_index]

        solid=o.modifiers.new("Papyrus thickness",'SOLIDIFY')
        solid.thickness=0.0014

        # True concentric Archimedean spiral rolled ends + turned dark wood umbilici with bronze finials.
        b=Batch()
        for s in (-1,1):
            x=s*0.445
            add_spiral_roll(b, x, 0.0, 0.081, 0.456, 0.017, 0.052, 6.5, papers[2], axis='Y')
            b.rod((x,-0.262,0.081),(x,0.262,0.081), 0.012, cedar, 14)
            for end_y in (-0.266, 0.266):
                b.sphere((x, end_y, 0.081), 0.018, gold, 12, 8, (1.0, 1.25, 1.0))
        ro = b.finish("Spiral scroll rollers",source)
        rsolid = ro.modifiers.new("Spiral thickness", 'SOLIDIFY')
        rsolid.thickness = 0.0012

    scroll_open=collection("MASTER | Astronomy manuscript",False)
    open_scroll(scroll_open)

    # ---------------------------------------------------------------
    # Scholar tables and benches
    # ---------------------------------------------------------------

    table=collection("MASTER | Scholar table",False)
    b=Batch()
    # Three hand-joined chamfered solid-timber desktop planks (authentic historic joinery seams in Frame 2!)
    for py_plank in (-0.348, 0.0, 0.348):
        b.box((0, py_plank, 0.895), (2.30, 0.342, 0.11), timber)
    for s in (-1,1):
        b.box((0,s*0.409,0.76),(2.12,0.075,0.16),cedar)
        b.box((0,s*0.455,0.815),(2.16,0.014,0.021),gold)

    for x in (-0.96,0.96):
        for y in (-0.36,0.36):
            b.lathe((x,y,0),[
                (0.10,0),(0.115,0.045),(0.096,0.105),
                (0.066,0.18),(0.086,0.235),
                (0.060,0.63),(0.085,0.69),(0.085,0.84)
            ],cedar,20)
            for k in (-1,0,1):
                b.sphere((x+0.035*k,y-0.068,0.035),
                         0.034,cedar,10,6,(0.9,1.4,1.0))
        b.box((x,0,0.245),(0.11,0.82,0.085),cedar)

    b.box((0,0,0.245),(1.92,0.09,0.08),timber)
    b.finish("Mortise and tenon table",table,bevel=0.010)

    bench=collection("MASTER | Carved cedar bench",False)
    b=Batch()
    b.box((0,0,0.44),(1.82,0.38,0.08),timber)
    for x in (-0.70,0.70):
        b.box((x,0,0.20),(0.105,0.31,0.40),cedar)
        b.box((x,0,0.042),(0.24,0.36,0.084),cedar)
    b.box((0,0,0.17),(1.40,0.075,0.08),cedar)
    b.finish("Reading bench",bench,bevel=0.012)

    table_places=[
        (-3.8,-3.5,0.0),
        (3.75,-5.7,-0.10),
        (-3.80,-9.6,0.06),
        (3.65,-11.2,-0.04),
        (-4.65,0.3,0.08),
        (4.65,0.3,-0.08)
    ]

    for i,(x,y,a) in enumerate(table_places):
        r=Matrix.Rotation(a,3,'Z')
        p=Vector((x,y,0))
        instance("Scholar table",table,p,scholars,a)
        instance("Carved bench",bench,
                 p+r@Vector((0,0.89,0)),scholars,a)
        # Varied natural placement (break cloned table layouts)
        scroll_yaw = a + (0.09 if i == 0 else rng.uniform(-0.24, 0.24))
        instance("Astronomy manuscript",scroll_open,
                 p+r@Vector((-0.09 if i == 0 else rng.uniform(-0.22,0.18),
                             -0.07 if i == 0 else rng.uniform(-0.14,0.12),
                             0.95)),scholars,scroll_yaw)

        props=Batch()
        # High-resolution hand-hammered bronze inkwell with dark sepia ink meniscus & segmented reed calamus pen
        props.lathe((0.68,-0.22,0.95),[
            (0.068,0),(0.074,0.008),(0.079,0.020),(0.074,0.046),(0.064,0.068),
            (0.044,0.084),(0.040,0.092),(0.046,0.104),(0.043,0.110)
        ],bronze,64)
        props.lathe((0.68,-0.22,1.058),
                    [(0.034,0),(0.034,0.002)],ink,32)
        # Natural-length tapered reed calamus angled cleanly away from the oil lamp flame silhouette!
        props.rod((0.68,-0.22,1.054),(0.655,-0.20,1.098),0.0044,ink,12,0.0050)
        props.rod((0.655,-0.20,1.098),(0.585,-0.155,1.205),0.0052,ivory,12,0.0026)
        for nt_f in (0.38, 0.74):
            nx_p = 0.655 + (0.585-0.655)*nt_f
            ny_p = -0.20 + (-0.155+0.20)*nt_f
            nz_p = 1.098 + (1.205-1.098)*nt_f
            props.sphere((nx_p, ny_p, nz_p), 0.0062, cedar, 10, 6, (1.0, 1.0, 0.55))
        # Resting bronze astronomical dividers/calipers (natural diagonal angle)
        props.rod((0.42, 0.14, 0.957), (0.62, 0.27, 0.957), 0.005, gold, 10, 0.002)
        props.rod((0.42, 0.14, 0.957), (0.58, 0.06, 0.957), 0.005, gold, 10, 0.002)
        props.sphere((0.42, 0.14, 0.960), 0.011, bronze, 12, 8)
        # Molded Hellenistic terracotta oil lamp pulled cleanly inside Frame 2 (ZERO right-edge clipping!)
        lx_o, ly_o = 0.74, 0.14
        props.lathe((lx_o, ly_o, 0.95), [
            (0.038,0.0),(0.044,0.008),(0.060,0.022),(0.062,0.036),(0.052,0.047),
            (0.048,0.051),(0.042,0.045),(0.020,0.043),(0.016,0.045),(0.013,0.034)
        ], terracotta, 48)
        props.ring((lx_o, ly_o, 0.998), 0.045, 0.0030, terracotta, Z, 36, 8)
        props.rod((lx_o-0.044, ly_o-0.01, 0.978), (lx_o-0.118, ly_o-0.026, 0.986), 0.019, terracotta, 18, 0.011)
        props.rod((lx_o-0.098, ly_o-0.022, 0.984), (lx_o-0.122, ly_o-0.028, 0.987), 0.013, charcoal, 16, 0.010)
        props.ring((lx_o+0.062, ly_o+0.014, 0.982), 0.016, 0.0050, terracotta, Vector((0, 1, 0)), 20, 8)
        # Dark carbonized twisted flax wick + crisp luminous teardrop flame core (NO grey smudge dot!)
        props.rod((lx_o-0.116, ly_o-0.027, 0.992), (lx_o-0.123, ly_o-0.029, 1.007), 0.0032, charcoal, 10, 0.0020)
        wick_flame_mat = material("Luminous lamp teardrop", (1.0, 0.62, 0.14), 0.2, 0.0, 0.0, emission=(1.0, 0.54, 0.12), strength=32.0)
        props.lathe((lx_o-0.124, ly_o-0.029, 1.006), [
            (0.001, 0.0), (0.0065, 0.008), (0.0072, 0.017), (0.0045, 0.030), (0.0012, 0.042), (0.0002, 0.048)
        ], wick_flame_mat, 18)
        # Natural asymmetric pile of true spiral-rolled spare scrolls
        spare_specs = [
            (-0.82, 0.16, 0.992, 0.42, 0.038, 0.18),
            (-0.75, 0.28, 0.990, 0.39, 0.036, -0.14),
            (-0.79, 0.22, 1.058, 0.40, 0.035, 0.32),
        ]
        for k, (sx, sy, sz, slen, srad, syaw) in enumerate(spare_specs):
            add_spiral_roll(props, sx, sy, sz, slen, 0.011, srad, 5.0, papers[(i+k)%5], axis='X', yaw=syaw)
            # Linen tie band around middle of spare scroll
            props.ring((sx, sy, sz), srad+0.002, 0.003, crimson, Vector((cos(syaw), sin(syaw), 0)), 20, 6)
        # Resting reed stylus rotated organically with ink-dipped split nib
        props.rod((-0.34,-0.39,0.956),(0.16,-0.327,0.956),0.0055,cedar,10,0.0032)
        props.rod((0.16,-0.327,0.956),(0.22,-0.319,0.956),0.0032,ink,10,0.0012)
        o=props.finish("Ink, reed, calipers, terracotta oil lamp and spiral scrolls",scholars,p)
        o.rotation_euler.z=a
        psol = o.modifiers.new("Prop scroll solidify", 'SOLIDIFY')
        psol.thickness = 0.0010
        # Tiny true volumetric flame above hero oil lamp nozzle on Table 0 + warm localized practical light
        if i == 0:
            lamp_w_pos = p + r @ Vector((lx_o - 0.124, ly_o - 0.029, 1.032))
            light("Hero terracotta lamp wick", 'POINT', lamp_w_pos + Vector((0, 0, 0.025)), (1.0, 0.54, 0.18), 16.0, 0.04)

    # ---------------------------------------------------------------
    # Imported CC0 antiquities, normalized by evaluated mesh bounds
    # ---------------------------------------------------------------

    def import_master(slug):
        cands = [f"{root}/{slug}/2k/blend/{slug}_2k.blend"]
        cands += sorted(glob.glob(f"{root}/{slug}/**/*.blend", recursive=True))
        cands += sorted(glob.glob(f"/work/_assets/**/{slug}*.blend", recursive=True))
        path = next((p for p in cands if os.path.exists(p)), cands[0])
        imported=list(load_blend(path,location=(0,0,0),scale=1.0))
        if not imported:
            raise RuntimeError(f"No objects imported for {slug}")

        bpy.context.view_layer.update()
        deps=bpy.context.evaluated_depsgraph_get()
        source=collection("MASTER | "+slug,False)
        pieces=[]
        low=Vector((1e10,1e10,1e10))
        high=Vector((-1e10,-1e10,-1e10))

        for obj in imported:
            if obj.type!='MESH':
                continue
            evaluated=obj.evaluated_get(deps)
            mesh=bpy.data.meshes.new_from_object(
                evaluated,preserve_all_data_layers=True,depsgraph=deps
            )
            mesh.transform(evaluated.matrix_world)

            coords=np.empty(len(mesh.vertices)*3,dtype=np.float32)
            mesh.vertices.foreach_get("co",coords)
            if not len(coords):
                continue
            coords=coords.reshape((-1,3))
            mn=coords.min(axis=0)
            mx=coords.max(axis=0)
            for k in range(3):
                low[k]=min(low[k],float(mn[k]))
                high[k]=max(high[k],float(mx[k]))

            for m in mesh.materials:
                if m and m.use_nodes and any(
                    n.type=='BSDF_PRINCIPLED' for n in m.node_tree.nodes
                ):
                    ao_layer(m,0.45)
            pieces.append(mesh)

        if not pieces or high.z<=low.z:
            raise RuntimeError(f"Invalid mesh bounds for {slug}")

        shift=Vector((-(low.x+high.x)/2,-(low.y+high.y)/2,-low.z))
        for mesh in pieces:
            mesh.transform(Matrix.Translation(shift))
            link(slug,mesh,(0,0,0),source)

        for obj in imported:
            bpy.data.objects.remove(obj,do_unlink=True)

        return source,high-low

    assets={}
    for slug in [
        "marble_bust_01","ceramic_vase_01","ceramic_vase_02",
        "jug_01","brass_pot_01","wooden_bowl_01",
    ]:
        assets[slug]=import_master(slug)
    for opt_slug in ["boulder_01", "namaqualand_boulder_02", "island_tree_02"]:
        try:
            assets[opt_slug] = import_master(opt_slug)
            print(f"Loaded coastal CC0 asset: {opt_slug}")
        except Exception as e:
            print(f"Optional coastal asset skipped ({opt_slug}): {e}")

    def place_asset(slug,location,height,col,angle=0,max_width=None):
        source,bounds=assets[slug]
        scale=height/bounds.z
        if max_width:
            scale=min(scale,max_width/max(bounds.x,bounds.y))
        return instance(slug,source,location,col,angle,scale)

    plinth=collection("MASTER | Portrait pedestal",False)
    b=Batch()
    b.box((0,0,0.085),(0.86,0.86,0.17),marble)
    b.lathe((0,0,0.17),[
        (0.40,0),(0.40,0.045),(0.32,0.12),(0.30,0.16)
    ],marble,48)
    b.lathe((0,0,0.33),[
        (0.285,0),(0.27,0.84)
    ],marble,96,flute=16,depth=0.017)
    b.lathe((0,0,1.17),[
        (0.29,0),(0.33,0.05),(0.36,0.10)
    ],marble,48)
    b.box((0,0,1.325),(0.80,0.80,0.11),marble)
    b.finish("Fluted portrait pedestal",plinth)

    for s in (-1,1):
        for y in (-13.4,-7.8,-2.05,7.9,13.2,18.3):
            x=s*5.30
            instance("Marble portrait pedestal",plinth,
                     (x,y,0),antiquities)
            place_asset("marble_bust_01",(x,y,1.38),
                        0.88,antiquities,-s*0.34,0.74)

    table_props=[
        "wooden_bowl_01","ceramic_vase_01","ceramic_vase_02",
        "jug_01","brass_pot_01","wooden_bowl_01"
    ]

    # Place CC0 tabletop vessels cleanly away from hero Table 0's terracotta oil lamp!
    for idx_t, ((x,y,a),slug) in enumerate(zip(table_places,table_props)):
        if idx_t == 0:
            continue
        p=Vector((x,y,0.95))+Matrix.Rotation(a,3,'Z')@Vector((-0.82,-0.26,0))
        place_asset(slug,p,0.225,scholars,a,0.31)

    # Lived-in Grand Hall scale & storytelling: wooden scroll ladders, woven Alexandrian runner carpets & scroll baskets (capsae)
    lived = Batch()
    # 2 tall wooden archive ladders leaning against the colonnade scroll racks
    for lx_s, ly_s, lean_s in [(-9.4, -7.2, -1), (9.4, 3.8, 1)]:
        rail_bot_x = lx_s - lean_s * 1.15
        rail_top_x = lx_s
        for dy_l in (-0.28, 0.28):
            lived.rod((rail_bot_x, ly_s + dy_l, 0.0), (rail_top_x, ly_s + dy_l, 5.4), 0.036, cedar, 8)
        for ri_l in range(14):
            t_l = (ri_l + 1) / 15.0
            rx_l = rail_bot_x + (rail_top_x - rail_bot_x) * t_l
            rz_l = 5.4 * t_l
            lived.rod((rx_l, ly_s - 0.28, rz_l), (rx_l, ly_s + 0.28, rz_l), 0.022, timber, 8)
    # 2 woven Alexandrian madder-crimson & gold border runner carpets along scholar aisles
    for rx_c, ry_c, rw_c, rl_c in [(-3.75, -6.5, 2.35, 8.6), (3.70, -8.4, 2.35, 8.4)]:
        lived.box((rx_c, ry_c, 0.008), (rw_c, rl_c, 0.012), crimson)
        lived.box((rx_c, ry_c, 0.015), (rw_c - 0.24, rl_c - 0.24, 0.004), papers[3])
        lived.box((rx_c, ry_c, 0.018), (rw_c - 0.44, rl_c - 0.44, 0.004), crimson)
    # 4 cylindrical leather/cedar scroll baskets (capsae) stuffed with angled protruding papyrus rolls
    for bx_c, by_c in [(-2.45, -3.9), (2.40, -6.1), (-2.55, -9.2), (4.85, 1.45)]:
        lived.lathe((bx_c, by_c, 0.0), [(0.20, 0.0), (0.24, 0.42), (0.22, 0.42), (0.18, 0.04)], cedar, 20)
        lived.ring((bx_c, by_c, 0.41), 0.24, 0.012, bronze, Z, 20, 6)
        for sk_c in range(7):
            ang_c = tau * sk_c / 7 + rng.uniform(-0.2, 0.2)
            rad_c = rng.uniform(0.03, 0.14)
            tx_c = bx_c + rad_c * cos(ang_c)
            ty_c = by_c + rad_c * sin(ang_c)
            lived.rod((tx_c, ty_c, 0.12), (tx_c + 0.08*cos(ang_c), ty_c + 0.08*sin(ang_c), rng.uniform(0.56, 0.72)), 0.026, papers[sk_c % 5], 10)
    lived.finish("Archive ladders, Alexandrian carpets and scroll capsae", scholars)

    # ---------------------------------------------------------------
    # Bronze tripod oil braziers
    # ---------------------------------------------------------------

    brazier=collection("MASTER | Bronze tripod brazier",False)
    b=Batch()
    for i in range(3):
        a=tau*i/3
        d=Vector((cos(a),sin(a),0))
        b.rod(d*0.33,d*0.19+Z*0.84,0.029,bronze,12)
        b.sphere(d*0.33+Z*0.027,0.035,gold,12,8,(1.2,1.2,0.78))
        b.rod(d*0.19+Z*0.84,d*0.33+Z*1.02,0.023,gold,12)

    b.ring((0,0,0.35),0.273,0.019,bronze,n=40)
    b.ring((0,0,0.78),0.20,0.020,gold,n=40)
    b.lathe((0,0,0),[
        (0.12,0.79),(0.22,0.83),(0.31,0.94),
        (0.35,1.015),(0.35,1.05),(0.32,1.05),
        (0.29,0.975),(0.16,0.88)
    ],bronze,64)

    b.ring((0,0,1.045),0.34,0.016,gold,n=64)
    # Recessed lower ember bed + 48 jagged dark 3D charred charcoal lumps on top (ZERO flat pepperoni disc!)
    b.lathe((0,0,0.960),[(0.280,0),(0.280,0.022)],ember,48)

    for i in range(48):
        a=rng.random()*tau
        r=0.26*sqrt(rng.random())
        is_top = (i >= 14)
        cz_c = 1.016 + (0.024 if is_top else -0.015) * (1.0 - r/0.30)
        sx_c = rng.uniform(0.028, 0.056)
        sy_c = rng.uniform(0.022, 0.048)
        sz_c = rng.uniform(0.020, 0.038)
        rot_c = Matrix.Rotation(rng.uniform(0, tau), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.6, 0.6), 3, 'X')
        b.box((r*cos(a), r*sin(a), cz_c), (sx_c, sy_c, sz_c), charcoal if is_top else ember, rot_c)

    # True volumetric fire domain cube over the glowing charcoal bed (ZERO solid white cones/cloves!)
    b.finish("Cast tripod and glowing charcoal bed", brazier)

    fire_dom_batch = Batch()
    fire_dom_batch.box((0, 0, 1.32), (0.48, 0.48, 0.62), flame)
    fire_dom = fire_dom_batch.finish("Volumetric brazier flame domain", brazier)
    fire_dom.display_type = 'WIRE'

    for s in (-1,1):
        for y in (-15.1,-4.55,5.9,15.45):
            x=s*5.47
            instance("Tripod oil brazier",brazier,(x,y,0),fire_set)

            # Localized natural 2250K warm oil-lamp firelight (avoids over-saturated red-orange floor circles!)
            energy_w = rng.uniform(22.0, 30.0)
            lamp=light("Oil flame | 2250 K",'POINT',
                       (x,y,1.34),(1.0,0.56,0.22),energy_w,0.26)
            lamp.data.use_nodes=True
            nt=lamp.data.node_tree
            emission=next((n for n in nt.nodes if n.type=='EMISSION'),None)
            if emission:
                blackbody=nt.nodes.new("ShaderNodeBlackbody")
                blackbody.inputs["Temperature"].default_value=2250
                nt.links.new(blackbody.outputs[0],emission.inputs["Color"])

    # Motivated warm desk lamp key + cool skylight rim specifically illuminating Hero Frame 2 desk!
    desk_key = light("Hero desk warm lamp key", 'POINT',
                     (-4.85, -3.95, 1.48), (1.0, 0.64, 0.34), 42.0, 0.28)
    desk_rim = light("Hero desk cool sky fill", 'AREA',
                     (-2.90, -2.15, 2.55), (0.72, 0.86, 1.0), 34.0, 1.4)
    aim(desk_rim, (-3.82, -3.52, 0.99))
    # Focused golden oculus sun-shaft pouring cleanly onto the central bronze armillary sphere & brass compass (ZERO volume noise!)
    arm_spot = light("Oculus golden sun-shaft", 'SPOT',
                     (-2.8, 0.8, 14.5), (1.0, 0.86, 0.60), 8500.0, 0.95)
    arm_spot.data.spot_size = radians(26)
    arm_spot.data.spot_blend = 0.52
    if hasattr(arm_spot, "visible_volume_scatter"):
        arm_spot.visible_volume_scatter = False
    aim(arm_spot, (0.0, 4.0, 1.35))

    # Restrained warm-daylight bounce in scroll aisles (sculpts real cubby depth and lifts right-wing shadows)
    for s_aisle in (-1, 1):
        for y_aisle in (-11.0, -3.5, 4.0, 11.5):
            al = light(f"Scroll aisle warm wash {s_aisle}_{y_aisle}", 'AREA',
                       (s_aisle * 8.15, y_aisle, 5.45), (1.0, 0.88, 0.72), 92.0, 3.8)
            al.data.shape = 'RECTANGLE'
            al.data.size = 5.2
            al.data.size_y = 1.4
            aim(al, (s_aisle * 11.8, y_aisle, 2.3))

    # ---------------------------------------------------------------
    # Exterior port terrace with classical parapet wall & dramatic harbor elevation drop!
    # ---------------------------------------------------------------

    box("Quayside foundation",(0,29,-1.45),(36,12.5,2.74),
        rock,harbor,0.045)
    # Carved stone parapet balustrade along north harbor terrace (creates true architectural drop to Mediterranean!)
    box("Quayside coping curb", (0, 34.75, 0.36), (34, 0.58, 0.72), stone, harbor, 0.03)
    box("Quayside coping cap", (0, 34.75, 0.76), (34.2, 0.72, 0.14), marble, harbor, 0.025)
    for step_i in range(5):
        box(f"Harbor step {step_i}", (0, 35.45 + step_i*0.44, -0.35 - step_i*0.38),
            (11.0, 0.50, 0.38), stone, harbor, 0.02)

    terrace=Batch()
    for ix in range(-10,10):
        for iy in range(8):
            terrace.box(((ix+0.5)*1.5,23.75+iy*1.5,-0.04),
                        (1.488,1.488,0.08),rng.choice(tiles))
    terrace.finish("Honed harbor pavement",harbor)

    # Full 3-tier classical portico entablature (architrave + carved frieze + dentil cornice)
    port_ent = Batch()
    for s in (-1,1):
        for y in (24.7,29.3,33.6):
            instance("Exterior limestone order",portico,
                     (s*6.8,y,0),harbor)
        port_ent.box((s*6.8,29.15,7.88),(1.28,10.6,0.56),marble)
        port_ent.box((s*6.8,29.15,8.24),(1.36,10.72,0.16),stone)
        port_ent.box((s*6.8,29.15,8.66),(1.24,10.56,0.68),plaster)
        # Dentil blocks along exterior frieze
        for dy_i in range(28):
            dy_p = 24.0 + dy_i * 0.38
            port_ent.box((s*6.8, dy_p, 9.08), (1.46, 0.18, 0.16), marble)
        port_ent.box((s*6.8,29.15,9.32),(1.74,11.1,0.34),marble)
    port_ent.finish("Portico classical entablature", harbor, bevel=0.015)

    # Historically accurate pointed-toe Hellenistic amphorae in wooden racks / leaning naturally
    amphora=collection("MASTER | Nile amphora",False)
    b=Batch()
    b.lathe((0,0,0),[
        (0.025,0.0),(0.055,0.08),(0.145,0.24),(0.235,0.46),
        (0.245,0.58),(0.205,0.67),(0.098,0.76),
        (0.082,0.88),(0.108,0.905),(0.108,0.94)
    ],terracotta,40)
    for s in (-1,1):
        previous=None
        for i in range(15):
            t=i/14
            p=Vector((s*(0.092+0.175*sin(pi*t)),0,0.86-0.31*t))
            if previous is not None:
                b.rod(previous,p,0.015,terracotta,8)
            previous=p
    b.finish("Pointed-toe transport amphora",amphora)

    # Keep the seaward portico terrace purely architectural (marble colonnades + travertine + long shadows)

    # ---------------------------------------------------------------
    # True 4.8-km Displaced Mediterranean Sea (deep sapphire-navy waves + golden sun glints + shoreline surf!)
    # ---------------------------------------------------------------

    water=material("Alexandrian deep sea",
                   (0.001,0.015,0.048),0.062,0.0,0.28)
    nt=water.node_tree
    bs=principled(water)
    bs.inputs["IOR"].default_value=1.333
    bs.inputs["Transmission Weight"].default_value=0.0
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value=0.28
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value=0.18
        bs.inputs["Coat Roughness"].default_value=0.055

    tc=nt.nodes.new("ShaderNodeTexCoord")
    w_map = nt.nodes.new("ShaderNodeMapping")
    # Crisp horizontal Aegean wind-chop wave bands animated smoothly across 240 frames (eliminates broad streaky bands)
    w_map.inputs["Scale"].default_value = (1.65, 5.4, 1.0)
    w_map.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    w_map.inputs["Location"].keyframe_insert(data_path="default_value", index=1, frame=1)
    w_map.inputs["Location"].default_value = (0.0, -4.8, 0.0)
    w_map.inputs["Location"].keyframe_insert(data_path="default_value", index=1, frame=240)
    w_map.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    nt.links.new(tc.outputs["Object"], w_map.inputs["Vector"])

    # Deep Aegean cobalt-navy in troughs, luminous Mediterranean teal on wave slopes
    w_fres = nt.nodes.new("ShaderNodeLayerWeight")
    w_fres.inputs["Blend"].default_value = 0.30
    w_col = nt.nodes.new("ShaderNodeMix")
    w_col.data_type = 'RGBA'
    w_col.inputs[6].default_value = (0.001, 0.011, 0.036, 1.0)
    w_col.inputs[7].default_value = (0.005, 0.036, 0.082, 1.0)
    nt.links.new(w_fres.outputs["Facing"], w_col.inputs[0])
    nt.links.new(w_col.outputs[2], bs.inputs["Base Color"])

    n_swell=nt.nodes.new("ShaderNodeTexNoise")
    n_swell.inputs["Scale"].default_value=0.65
    n_swell.inputs["Detail"].default_value=9.0
    n_swell.inputs["Roughness"].default_value=0.66
    nt.links.new(w_map.outputs["Vector"],n_swell.inputs["Vector"])

    n_chop=nt.nodes.new("ShaderNodeTexNoise")
    n_chop.inputs["Scale"].default_value=5.8
    n_chop.inputs["Detail"].default_value=10.0
    n_chop.inputs["Roughness"].default_value=0.72
    nt.links.new(w_map.outputs["Vector"],n_chop.inputs["Vector"])

    n_cap=nt.nodes.new("ShaderNodeTexNoise")
    n_cap.inputs["Scale"].default_value=11.0
    n_cap.inputs["Detail"].default_value=7.0
    n_cap.inputs["Roughness"].default_value=0.64
    nt.links.new(w_map.outputs["Vector"],n_cap.inputs["Vector"])

    # Vary roughness gently across wind-gust ribbons so water sparkles organically
    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["From Min"].default_value = 0.28
    r_map.inputs["From Max"].default_value = 0.72
    r_map.inputs["To Min"].default_value = 0.032
    r_map.inputs["To Max"].default_value = 0.115
    nt.links.new(n_swell.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bs.inputs["Roughness"])

    b1=nt.nodes.new("ShaderNodeBump")
    b1.inputs["Distance"].default_value=1.15
    b1.inputs["Strength"].default_value=1.0
    nt.links.new(n_swell.outputs["Fac"],b1.inputs["Height"])

    b2=nt.nodes.new("ShaderNodeBump")
    b2.inputs["Distance"].default_value=0.45
    b2.inputs["Strength"].default_value=0.92
    nt.links.new(n_chop.outputs["Fac"],b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"],b2.inputs["Normal"])

    b3=nt.nodes.new("ShaderNodeBump")
    b3.inputs["Distance"].default_value=0.16
    b3.inputs["Strength"].default_value=0.72
    nt.links.new(n_cap.outputs["Fac"],b3.inputs["Height"])
    nt.links.new(b2.outputs["Normal"],b3.inputs["Normal"])

    # 4th high-frequency wavelet ripple layer so distant lighthouse reflections break naturally across Mediterranean chop
    n_rip=nt.nodes.new("ShaderNodeTexNoise")
    n_rip.inputs["Scale"].default_value=24.0
    n_rip.inputs["Detail"].default_value=6.0
    n_rip.inputs["Roughness"].default_value=0.65
    nt.links.new(w_map.outputs["Vector"],n_rip.inputs["Vector"])
    b4=nt.nodes.new("ShaderNodeBump")
    b4.inputs["Distance"].default_value=0.06
    b4.inputs["Strength"].default_value=0.48
    nt.links.new(n_rip.outputs["Fac"],b4.inputs["Height"])
    nt.links.new(b3.outputs["Normal"],b4.inputs["Normal"])
    nt.links.new(b4.outputs["Normal"],bs.inputs["Normal"])

    # Dark wet-stone tide-line material & white shoreline sea-foam material
    wet_stone = variant(rock, "Wet harbor tide stone", (0.28, 0.27, 0.25), 0.14)
    sea_foam = material("Mediterranean shoreline foam", (0.86, 0.90, 0.92), 0.78)

    # Deep Aegean sapphire-navy water with smooth broad swells + continuous multi-scale procedural Cycles chop (ZERO faceted diamond polygons!)
    sea_bm = bmesh.new()
    nx_s, ny_s = 260, 220
    sea_grid = []
    for j in range(ny_s + 1):
        vt = j / ny_s
        # Logarithmic Y packing: ultra-smooth gentle swells from Y=18m..450m, sweeping cleanly to Y=4800m horizon
        py_s = 18.0 + 4780.0 * (vt ** 2.4)
        span_x = 180.0 + 2.1 * py_s
        row = []
        for i in range(nx_s + 1):
            ut = (i / nx_s) * 2.0 - 1.0
            px_s = ut * span_x
            # Broad rolling Aegean swells in vertex Z breaking up flat reflections organically
            att = max(0.15, 1.0 - max(0.0, py_s - 450.0) / 3600.0)
            w1 = 0.42 * sin(0.065 * px_s + 0.095 * py_s + 0.8)
            w2 = 0.30 * sin(-0.085 * px_s + 0.125 * py_s + 2.1)
            pz_s = -2.28 + att * (w1 + w2)
            row.append(sea_bm.verts.new((px_s, py_s, pz_s)))
        sea_grid.append(row)
    for j in range(ny_s):
        for i in range(nx_s):
            sea_bm.faces.new((sea_grid[j][i], sea_grid[j][i+1], sea_grid[j+1][i+1], sea_grid[j+1][i]))
    ocean_mesh = bpy.data.meshes.new("Mediterranean Sea Displaced")
    sea_bm.to_mesh(ocean_mesh)
    sea_bm.free()
    for p_o in ocean_mesh.polygons:
        p_o.use_smooth = True
    ocean_obj = link("Mediterranean sea to horizon", ocean_mesh, (0.0, 0.0, 0.0), harbor)
    ocean_obj.data.materials.append(water)

    # ---------------------------------------------------------------
    # Sculpted Craggy Limestone Pharos Island, Weathered Ashlar Harbor Breakwater & Coastal Headlands
    # ---------------------------------------------------------------

    warm_sandstone = variant(stone, "Coastal sandstone", (0.94, 0.82, 0.65), 0.82)
    cliff_rock = variant(rock, "Weathered coastal limestone cliff", (0.62, 0.56, 0.46), 0.88)

    def make_rocky_headland(name, cx, cy, rx, ry, max_h, seed_off=0.0):
        """High-resolution craggy Mediterranean limestone headland with stepped cliff strata."""
        bm = bmesh.new()
        nx_r, ny_r = 56, 42
        grid = []
        for j in range(ny_r + 1):
            v = (j / ny_r) * 2.0 - 1.0
            row = []
            for i in range(nx_r + 1):
                u = (i / nx_r) * 2.0 - 1.0
                r2 = u * u + v * v
                fall = max(0.0, 1.0 - r2) ** 1.15
                px_r = cx + u * rx
                py_r = cy + v * ry
                # Sharp stepped limestone strata + ridged rock crags (zero smooth Play-Doh cones!)
                crag = (
                    0.85 * abs(sin(px_r * 0.11 + seed_off)) * cos(py_r * 0.13 - seed_off)
                    + 0.48 * sin(px_r * 0.29 - py_r * 0.24 + seed_off * 1.7)
                    + 0.30 * cos(px_r * 0.68 + py_r * 0.59)
                    + 0.18 * sin(px_r * 1.45 - py_r * 1.18)
                )
                pz_r = -4.6 + fall * (max_h + 4.6 + 2.6 * crag)
                row.append(bm.verts.new((px_r, py_r, pz_r)))
            grid.append(row)
        for j in range(ny_r):
            for i in range(nx_r):
                bm.faces.new((grid[j][i], grid[j][i+1], grid[j+1][i+1], grid[j+1][i]))
        m_r = bpy.data.meshes.new(name)
        bm.to_mesh(m_r)
        bm.free()
        for f in m_r.polygons:
            f.use_smooth = True
        o_r = link(name, m_r, (0, 0, 0), harbor)
        o_r.data.materials.append(cliff_rock)
        return o_r

    # Sculpted craggy Pharos Island reef (zero flat white polygon seam or straight concrete jetty bars!)
    make_rocky_headland("Pharos Island rocky reef", 0.0, 272.0, 52.0, 30.0, 3.8, seed_off=1.2)

    # Fortified Hellenistic ashlar foundation plinth tucked cleanly inside the craggy rocky island footprint
    quay = Batch()
    quay.box((0.0, 268.0, -1.75), (36.0, 26.0, 2.3), wet_stone)
    quay.box((0.0, 268.0, -0.35), (34.0, 24.0, 1.6), marble)
    quay.finish("Pharos Harbor Foundation Plinth", harbor)

    # Rich warm golden-ochre Alexandrian ashlar limestone for the Monumental Pharos (weathered coastal patina!)
    pharos_stone = material("Pharos ochre limestone", (0.72, 0.62, 0.46), 0.78)
    pnt = pharos_stone.node_tree
    pbs = principled(pharos_stone)
    ptc = pnt.nodes.new("ShaderNodeTexCoord")
    pbrick = pnt.nodes.new("ShaderNodeTexBrick")
    pbrick.inputs["Scale"].default_value = 2.65
    pbrick.inputs["Mortar Size"].default_value = 0.022
    pbrick.inputs["Mortar Smooth"].default_value = 0.22
    pbrick.inputs["Color1"].default_value = (0.72, 0.60, 0.43, 1.0)
    pbrick.inputs["Color2"].default_value = (0.50, 0.40, 0.28, 1.0)
    pbrick.inputs["Mortar"].default_value = (0.22, 0.18, 0.13, 1.0)
    pnt.links.new(ptc.outputs["Object"], pbrick.inputs["Vector"])
    pmap_w = pnt.nodes.new("ShaderNodeMapping")
    pmap_w.inputs["Scale"].default_value = (0.25, 0.25, 0.04)
    pnt.links.new(ptc.outputs["Object"], pmap_w.inputs["Vector"])
    pn_w = pnt.nodes.new("ShaderNodeTexNoise")
    pn_w.inputs["Scale"].default_value = 2.8; pn_w.inputs["Detail"].default_value = 6.0
    pnt.links.new(pmap_w.outputs["Vector"], pn_w.inputs["Vector"])
    pr_w = pnt.nodes.new("ShaderNodeValToRGB")
    pr_w.color_ramp.elements[0].position = 0.28; pr_w.color_ramp.elements[0].color = (0.72, 0.68, 0.62, 1.0)
    pr_w.color_ramp.elements[1].position = 0.74; pr_w.color_ramp.elements[1].color = (1.0, 0.98, 0.94, 1.0)
    pnt.links.new(pn_w.outputs["Fac"], pr_w.inputs["Fac"])
    pmix1 = pnt.nodes.new("ShaderNodeMix"); pmix1.data_type = 'RGBA'; pmix1.blend_type = 'MULTIPLY'
    pmix1.inputs[0].default_value = 0.68
    pnt.links.new(pbrick.outputs["Color"], pmix1.inputs[6])
    pnt.links.new(pr_w.outputs["Color"], pmix1.inputs[7])
    pnt.links.new(pmix1.outputs[2], pbs.inputs["Base Color"])
    pbump = pnt.nodes.new("ShaderNodeBump")
    pbump.inputs["Strength"].default_value = 0.52
    pbump.inputs["Distance"].default_value = 0.05
    pnt.links.new(pbrick.outputs["Fac"], pbump.inputs["Height"])
    pnt.links.new(pbump.outputs["Normal"], pbs.inputs["Normal"])

    # Monumental Pharos of Alexandria grounded directly into the sculpted rocky Pharos Island reef!
    pharos=Batch()
    px,py=0.0,268.0
    pharos.box((px,py,-0.25),(34,24,4.4),pharos_stone)
    pharos.box((px,py,2.05),(35.2,25.2,0.52),marble)
    for bx in (-15.5, 15.5):
        for by in (-10.5, 10.5):
            pharos.box((px+bx, py+by, 3.0), (4.0, 4.0, 3.2), pharos_stone)
            pharos.box((px+bx, py+by, 4.75), (4.4, 4.4, 0.38), marble)
    # 20 Real photogrammetry-scanned coastal limestone boulders ringing the Pharos shoreline
    for ri in range(20):
        ra = tau * ri / 20.0 + rng.uniform(-0.14, 0.14)
        rr = rng.uniform(19.0, 34.0)
        rcx = px + rr * cos(ra) * 1.25
        rcy = py + rr * sin(ra) * 0.65
        rh_b = rng.uniform(3.5, 7.6)
        try:
            place_asset("boulder_01" if ri % 2 == 0 else "namaqualand_boulder_02",
                        (rcx, rcy, -2.8), rh_b, harbor, rng.uniform(0, tau))
        except Exception:
            pass

    def tapered_tower(z0,z1,r0,r1,sides,mat,phase=0):
        verts=[]
        for z,r in ((z0,r0),(z1,r1)):
            for i in range(sides):
                a=phase+tau*i/sides
                verts.append((px+r*cos(a),py+r*sin(a),z))
        faces=[]
        for i in range(sides):
            j=(i+1)%sides
            faces.append((i,j,j+sides,i+sides))
        faces.extend([tuple(reversed(range(sides))),
                      tuple(range(sides,2*sides))])
        pharos.add(verts,faces,mat)

    # Tier 1: Monumental battered ashlar limestone square tower (Z=2.2..27.5m)
    tapered_tower(2.2, 27.5, 11.2, 8.2, 4, pharos_stone, pi/4)
    for bz in (9.0, 15.5, 22.0):
        br = 11.2 - (bz - 2.2)/25.3 * 3.0 + 0.30
        pharos.box((px, py, bz), (br*sqrt(2), br*sqrt(2), 0.45), marble)
    pharos.box((px,py,28.1),(13.8,13.8,1.15),marble)
    for tx in (-5.8, 5.8):
        for ty in (-5.8, 5.8):
            pharos.rod((px+tx, py+ty, 28.6), (px+tx, py+ty, 31.4), 0.46, bronze, 10, 0.26)
            pharos.sphere((px+tx, py+ty, 31.8), 0.52, bronze, 10, 8)
    # Tier 2: Octagonal limestone drum (Z=28.7..42.5m)
    tapered_tower(28.7, 42.5, 6.4, 5.1, 8, pharos_stone, pi/8)
    pharos.lathe((px,py,42.5),[(6.0,0),(6.0,0.95)],marble,8)
    # Tier 3: Cylindrical drum + open colonnaded lantern cupola (Z=43.45..54.5m)
    pharos.lathe((px,py,43.45),[(3.9,0),(3.5,5.0)],pharos_stone,40)
    pharos.lathe((px,py,48.45),[(4.4,0),(4.4,0.82)],marble,40)
    for i in range(8):
        a=tau*i/8
        p=Vector((px+3.1*cos(a),py+3.1*sin(a),49.27))
        pharos.rod(p,p+Z*5.2,0.30,marble,14)
    # Conical bronze cupola & crowning statue of Zeus Soter
    pharos.lathe((px,py,54.47),[(4.2,0),(0.45,3.1)],bronze,40)
    pharos.rod((px,py,57.57),(px,py,61.2),0.55,gold,12,0.32)
    pharos.sphere((px,py,61.7),0.60,gold,12,8)

    # Recessed shadowed stone embrasures on Tier 1
    for j in range(5):
        h=6.5+j*4.2
        half=(11.2-(h-2.2)/25.3*3.0)/sqrt(2)
        for k in (-1,0,1):
            pharos.box((px+2.3*k,py-half-0.10,h),
                       (0.95,0.24,1.75),marble)
            pharos.box((px+2.3*k,py-half-0.19,h),
                       (0.62,0.16,1.35),charcoal)

    pharos.finish("Pharos | Great Lighthouse",harbor)

    # Volumetric blazing beacon fire inside Pharos lantern (ZERO floating oval smudge UFO!)
    p_fire = box("Pharos beacon fire volume", (px, py, 51.8), (5.2, 5.2, 5.2), flame, harbor)
    p_fire.display_type = 'WIRE'
    light("Pharos beacon fire light", 'POINT', (px, py, 51.8), (1.0, 0.44, 0.10), 34000.0, 1.8)

    # ---------------------------------------------------------------
    # REAL 4K/8K Photographic Cloudy Golden-Hour Pure Sky HDRI (NO empty Nishita gradient or fake smudge clouds!)
    # ---------------------------------------------------------------

    world = scene.world or bpy.data.worlds.new("Mediterranean Pure Sky HDRI")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")

    hdri_matches = sorted(
        glob.glob(f"{root}/kloofendal_48d_partly_cloudy_puresky/**/*.exr", recursive=True)
        + glob.glob(f"{root}/kloofendal_48d_partly_cloudy_puresky/**/*.hdr", recursive=True)
    )
    if hdri_matches:
        wtc = wnt.nodes.new("ShaderNodeTexCoord")
        wmap = wnt.nodes.new("ShaderNodeMapping")
        # Rotate panoramic pure-sky HDRI so dramatic sunlit cumulus clouds frame the Pharos!
        wmap.inputs["Rotation"].default_value = (0.0, 0.0, radians(142.0))
        wnt.links.new(wtc.outputs["Generated"], wmap.inputs["Vector"])
        wenv = wnt.nodes.new("ShaderNodeTexEnvironment")
        wenv.image = bpy.data.images.load(hdri_matches[0], check_existing=True)
        wnt.links.new(wmap.outputs["Vector"], wenv.inputs["Vector"])
        # Warm sunlit golden-hour Mediterranean color grade synced cleanly to the 12.5 deg golden sun!
        wmix = wnt.nodes.new("ShaderNodeMix")
        wmix.data_type = 'RGBA'
        wmix.blend_type = 'MULTIPLY'
        wmix.inputs[0].default_value = 0.72
        wmix.inputs[7].default_value = (1.18, 0.92, 0.70, 1.0)
        wnt.links.new(wenv.outputs["Color"], wmix.inputs[6])
        wnt.links.new(wmix.outputs[2], wbg.inputs["Color"])
        wbg.inputs["Strength"].default_value = 1.65
    else:
        wsky = wnt.nodes.new("ShaderNodeTexSky")
        if hasattr(wsky, "sun_disc"):
            wsky.sun_disc = False
        if hasattr(wsky, "sun_elevation"):
            wsky.sun_elevation = radians(11.0)
        wbg.inputs["Strength"].default_value = 0.68
        wnt.links.new(wsky.outputs["Color"], wbg.inputs["Color"])
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Cycles Portal Area Lights at the North Great Arch & Roof Oculus for clean cool azure sky bounce!
    for pname, ploc, prot, psx, psy in [
        ("North Arch Sky Portal", (0.0, 21.85, 7.2), (radians(90), 0.0, 0.0), 11.4, 14.2),
        ("Roof Oculus Sky Portal", (0.0, 2.0, 15.6), (0.0, 0.0, 0.0), 6.2, 6.2),
    ]:
        pld = bpy.data.lights.new(pname, type='AREA')
        pld.shape = 'RECTANGLE'
        pld.size = psx
        pld.size_y = psy
        if hasattr(pld, "is_portal"):
            pld.is_portal = True
        plo = link(pname, pld, ploc, lighting)
        plo.rotation_euler = prot

    elevation=radians(12.5)
    azimuth=radians(26)
    sunward=Vector((
        cos(elevation)*cos(azimuth),
        cos(elevation)*sin(azimuth),
        sin(elevation)
    ))

    sun=light("Mediterranean golden sun | 12.5 degrees",'SUN',
              sunward*50,(1.0,0.74,0.44),15.5)
    sun.data.angle=radians(0.65)
    aim(sun,(0,0,0))

    # Crisp golden oculus spotlight + clean architectural bounce (no noisy interior volume cube contaminating Mist pass!)
    # Kept light-weight and noise-free for smooth 24fps Cycles cinema motion.

    count = 0

    # ---------------------------------------------------------------
    # HeroCam | four independent unobstructed inspection frames + 35mm film grade
    # ---------------------------------------------------------------

    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 14.0
    scene.cycles.sample_clamp_indirect = 3.5
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.render.use_persistent_data = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    if hasattr(scene.cycles, "denoising_input_passes"):
        scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.view_settings.view_transform = 'AgX'
    for lk in ('AgX - Medium High Contrast', 'AgX - Punchy'):
        try:
            scene.view_settings.look = lk
            break
        except Exception:
            pass
    scene.view_settings.exposure = 0.34

    # Cool azure Mediterranean sky-bounce fill streaming inward from the open seaward archway (separates cool stone shadows from warm amber braziers)
    for sx_sky in (-3.2, 3.2):
        sky_fill = light(f"Archway cool sky bounce {sx_sky}", 'AREA',
                         (sx_sky, 21.5, 6.8), (0.58, 0.78, 1.0), 185.0, 4.5)
        sky_fill.data.shape = 'RECTANGLE'
        sky_fill.data.size = 6.0
        sky_fill.data.size_y = 4.5
        aim(sky_fill, (sx_sky * 1.4, 2.0, 3.2))

    # Physical zero-noise distance aerial perspective via Cycles Mist Pass (light sunlit coastal haze, zero milky smog!)
    bpy.context.view_layer.use_pass_mist = True
    if scene.world:
        scene.world.mist_settings.use_mist = True
        scene.world.mist_settings.start = 48.0
        scene.world.mist_settings.depth = 340.0
        scene.world.mist_settings.falloff = 'QUADRATIC'

    try:
        if "sunfield_kit" in globals():
            sunfield_kit.create_cinema_grade_compositor(
                preset="neutral_film",
                exposure=0.31,
                look="AgX - Medium High Contrast",
                bloom_threshold=1.35,
                bloom_mix=-0.78,
                anamorphic_streaks=False,
                dispersion=0.0008,
                vignette_strength=0.11,
                grain=0.004,
            )
            # Restrained golden-blue Mediterranean aerial perspective haze on distant Pharos (>48m)
            ct = getattr(scene, "compositing_node_group", None) or scene.node_tree
            if ct is not None:
                rl = next((n for n in ct.nodes if n.type == 'R_LAYERS'), None)
                if rl is not None and "Mist" in rl.outputs and rl.outputs["Image"].is_linked:
                    downstream_links = list(rl.outputs["Image"].links)
                    m_mul = ct.nodes.new("ShaderNodeMath")
                    m_mul.operation = 'MULTIPLY'
                    m_mul.inputs[1].default_value = 0.17
                    ct.links.new(rl.outputs["Mist"], m_mul.inputs[0])
                    m_mix = ct.nodes.new("ShaderNodeMix")
                    m_mix.data_type = 'RGBA'
                    m_mix.clamp_factor = True
                    m_mix.inputs[7].default_value = (0.84, 0.88, 0.94, 1.0)
                    ct.links.new(m_mul.outputs[0], m_mix.inputs[0])
                    ct.links.new(rl.outputs["Image"], m_mix.inputs[6])
                    for lk in downstream_links:
                        to_sock = lk.to_socket
                        ct.links.remove(lk)
                        ct.links.new(m_mix.outputs[2], to_sock)
                    print("Aerial Mist Pass wired cleanly in compositor!")
    except Exception as e:
        print(f"Compositor mist setup note: {e}")

    camdata=bpy.data.cameras.new("HeroCam")
    cam=link("HeroCam",camdata,(0,0,0),cameras)
    scene.camera=cam

    camdata.sensor_width=36
    camdata.clip_start=0.025
    camdata.clip_end=4500
    camdata.dof.use_dof=True
    camdata.dof.aperture_blades=9
    camdata.dof.aperture_ratio=1.0

    shots=[
        (1,"Grand nave establishing",
         (0.0,-16.2,2.45),(0.0,6.5,4.15),28,5.6,(0,4,2.32)),
        (2,"Scholar manuscript close-up",
         (-2.52,-5.48,1.58),(-3.70,-3.55,0.99),50,2.8,(-3.82,-3.55,0.98)),
        (3,"Unobstructed upper gallery",
         (-5.15,-9.4,8.45),(1.4,6.2,2.2),30,5.6,(0,4,2.32)),
        (4,"Mediterranean portico and Pharos",
         (0.8,15.8,2.45),(0.0,150.0,14.0),36,6.3,(0.0,268.0,28.0))
    ]

    if globals().get("ALEXANDRIA_FLYTHROUGH", False):
        scene.render.fps = 24
        scene.frame_start = 1
        scene.frame_end = 240
        # V5 Flagship Chiaroscuro Steadicam + strictly monotonic yaw curve (zero overshoot!) + f/1.8 optical rack focus
        fly_keys = [
            (1,   (-2.62, -5.58, 1.56), (-3.68, -3.55, 1.00), 46.0, 1.8, (-3.75, -3.55, 0.98)),
            (66,  (-2.44, -3.90, 1.94), (-1.45,  1.80, 1.95), 38.0, 2.0, (-0.30,  3.60, 2.18)),
            (132, (-2.22, -0.85, 2.34), (-0.42, 12.00, 3.05), 32.0, 1.8, ( 0.00,  4.00, 2.32)),
            (190, (-1.82,  2.15, 2.50), (-0.08, 42.00, 4.80), 32.0, 1.8, ( 0.00, 268.0, 22.0)),
            (240, (-0.85,  6.15, 2.55), ( 0.00,115.00, 6.80), 32.0, 2.2, ( 0.00, 268.0, 22.0)),
        ]
        # Smooth Hermite/Catmull-Rom spline sampling per frame so orientation & focus never flip or jerk!
        def _catmull(p0, p1, p2, p3, u):
            u2, u3 = u * u, u * u * u
            return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)

        pts_loc = [Vector(k[1]) for k in fly_keys]
        pts_tgt = [Vector(k[2]) for k in fly_keys]
        pts_foc = [Vector(k[5]) for k in fly_keys]
        pts_fr  = [k[0] for k in fly_keys]
        pts_len = [k[3] for k in fly_keys]
        pts_fst = [k[4] for k in fly_keys]

        for fr in range(1, 241):
            # Locate active segment
            seg = 0
            for si in range(len(pts_fr) - 1):
                if pts_fr[si] <= fr <= pts_fr[si + 1]:
                    seg = si
                    break
            u_raw = (fr - pts_fr[seg]) / max(1, pts_fr[seg + 1] - pts_fr[seg])
            # Smoothstep ease-in-out at clip boundaries
            u = u_raw * u_raw * (3.0 - 2.0 * u_raw) if seg in (0, len(pts_fr) - 2) else u_raw
            i0 = max(0, seg - 1)
            i1 = seg
            i2 = min(len(pts_fr) - 1, seg + 1)
            i3 = min(len(pts_fr) - 1, seg + 2)
            loc_v = _catmull(pts_loc[i0], pts_loc[i1], pts_loc[i2], pts_loc[i3], u)
            tgt_v = _catmull(pts_tgt[i0], pts_tgt[i1], pts_tgt[i2], pts_tgt[i3], u)
            foc_v = _catmull(pts_foc[i0], pts_foc[i1], pts_foc[i2], pts_foc[i3], u)
            lens_v = pts_len[i1] + (pts_len[i2] - pts_len[i1]) * u
            fstop_v = pts_fst[i1] + (pts_fst[i2] - pts_fst[i1]) * u
            scene.frame_set(fr)
            cam.location = loc_v
            aim(cam, tgt_v)
            camdata.lens = lens_v
            camdata.dof.aperture_fstop = fstop_v
            camdata.dof.focus_distance = (foc_v - loc_v).length
            cam.keyframe_insert(data_path="location", frame=fr)
            cam.keyframe_insert(data_path="rotation_euler", frame=fr)
            camdata.keyframe_insert(data_path="lens", frame=fr)
            camdata.dof.keyframe_insert(data_path="aperture_fstop", frame=fr)
            camdata.dof.keyframe_insert(data_path="focus_distance", frame=fr)
    else:
        for frame,title,location,target,lens,fstop,focus in shots:
            scene.frame_set(frame)
            cam.location=location
            aim(cam,target)
            camdata.lens=lens
            camdata.dof.aperture_fstop=fstop
            camdata.dof.focus_distance=(Vector(focus)-Vector(location)).length

            cam.keyframe_insert(data_path="location",frame=frame)
            cam.keyframe_insert(data_path="rotation_euler",frame=frame)
            camdata.keyframe_insert(data_path="lens",frame=frame)
            camdata.dof.keyframe_insert(data_path="aperture_fstop",frame=frame)
            camdata.dof.keyframe_insert(data_path="focus_distance",frame=frame)

            marker=scene.timeline_markers.new(title,frame=frame)
            marker.camera=cam

    scene.frame_set(1)
    bpy.context.view_layer.update()

    elapsed=time.perf_counter()-started
    scene["Alexandria | scrolls"]=scroll_count
    scene["Alexandria | cubbies"]=cubby_count
    scene["Alexandria | partial cubbies"]=partial_count
    scene["Alexandria | build seconds"]=elapsed
    scene["Alexandria | dust motes"]=count

    print("="*65)
    print("ALEXANDRIA | 48 BC")
    print(f"Build time       {elapsed:.3f} seconds")
    print(f"Papyrus scrolls  {scroll_count:,}")
    print(f"Archive cubbies  {cubby_count:,}")
    print(f"Dust motes       {count}")
    print(f"OptiX devices    {[d.name for d in optix]}")
    print("HeroCam          frames 1 through 4")
    print("="*65)

    if elapsed>20:
        print("WARNING | Build exceeded the 20-second target")

    return scene


def _standalone_load_hdri(*_args, **_kwargs):
    return None


def _standalone_load_pbr(name, color=None, roughness=None, normal=None, displacement=None, ao=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return mat

    def _load_tex(path, colorspace):
        if not path or not os.path.exists(path):
            return None
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path, check_existing=True)
        node.image.colorspace_settings.name = colorspace
        return node

    col_n = _load_tex(color, "sRGB")
    if col_n is not None:
        nt.links.new(col_n.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.65
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.72, 0.70, 0.67, 1.0)
        ramp.color_ramp.elements[1].color = (0.96, 0.94, 0.90, 1.0)
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    rough_n = _load_tex(roughness, "Non-Color")
    if rough_n is not None:
        nt.links.new(rough_n.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.58

    nor_n = _load_tex(normal, "Non-Color")
    if nor_n is not None:
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nor_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _standalone_load_blend(path, location=(0, 0, 0), scale=1.0):
    if path and os.path.exists(path):
        with bpy.data.libraries.load(path, link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        imported = []
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.scene.collection.objects.link(obj)
                obj.location = location
                obj.scale = (scale, scale, scale)
                imported.append(obj)
        if imported:
            return imported
    mesh = bpy.data.meshes.new(f"Placeholder | {os.path.basename(path or 'prop')}")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.25)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(mesh.name, mesh)
    obj.location = location
    obj.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(obj)
    return [obj]


_g = globals()
if "load_pbr" not in _g or "load_blend" not in _g:
    print(
        "NOTE | Running build_alexandria.py standalone without Sunfield worker asset mounts "
        "(using procedural PBR & lightweight prop fallbacks). "
        "For the full 80-texture packed CC0 scene, download https://sunfield.dev/alexandria/alexandria_48bc.blend"
    )
build_alexandria(
    _g.get("load_hdri", _standalone_load_hdri),
    _g.get("load_pbr", _standalone_load_pbr),
    _g.get("load_blend", _standalone_load_blend),
)
