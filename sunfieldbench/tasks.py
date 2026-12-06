"""Eight deterministic 3D agent & headless Blender tasks for SunfieldBench v0.1."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BenchTask:
    task_id: str
    category: str
    title: str
    description: str
    bpy_setup: str
    required_passes: tuple[str, ...]
    require_zero_collisions: bool = True
    require_zero_floating: bool = True
    min_framing_coverage: float = 0.02
    max_cost_usd: float = 0.05
    render_cycles: bool = False
    fork_branches: int = 0


BENCHMARK_TASKS: tuple[BenchTask, ...] = (
    BenchTask(
        task_id="studio_product_grounding",
        category="product_photography",
        title="Grounded Product Hero Placement",
        description="Place a brushed-metal cylinder hero flush at Z=0 on the studio floor, framed cleanly with zero floating.",
        bpy_setup="""
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.35, depth=0.90, location=(0.0, 0.0, 0.45))
obj = bpy.context.active_object
obj.name = 'BenchHeroProduct'
bpy.ops.object.shade_smooth()
""",
        required_passes=("rgb", "depth"),
        render_cycles=True,
    ),
    BenchTask(
        task_id="collision_free_tabletop",
        category="robotics_synthetic",
        title="Collision-Free Multi-Object Tabletop",
        description="Spawn 4 distinct graspable tabletop primitives with strict BVHTree zero-collision and zero-floating invariants.",
        bpy_setup="""
specs = [
    ('Prop_A', 'primitive_cube_add', (-0.8, -0.4, 0.20), (0.20, 0.20, 0.20)),
    ('Prop_B', 'primitive_cylinder_add', (0.0, -0.5, 0.25), (0.18, 0.18, 0.25)),
    ('Prop_C', 'primitive_uv_sphere_add', (0.7, -0.3, 0.22), (0.22, 0.22, 0.22)),
    ('Prop_D', 'primitive_cube_add', (0.2, 0.5, 0.18), (0.24, 0.18, 0.18)),
]
for name, op, loc, sc in specs:
    getattr(bpy.ops.mesh, op)(location=loc, scale=sc)
    o = bpy.context.active_object
    o.name = name
""",
        required_passes=("rgb", "depth", "normals", "segmentation"),
    ),
    BenchTask(
        task_id="multi_lighting_fork",
        category="product_photography",
        title="Parallel Multi-Lighting Fork",
        description="Branch one studio scene into 3 independent tmpfs sandboxes and verify distinct lighting variations.",
        bpy_setup="""
bpy.ops.mesh.primitive_torus_add(location=(0.0, 0.0, 0.12), major_radius=0.35, minor_radius=0.12)
obj = bpy.context.active_object
obj.name = 'ForkSpecimen'
bpy.ops.object.shade_smooth()
""",
        required_passes=("rgb",),
        fork_branches=3,
    ),
    BenchTask(
        task_id="camera_framing_precision",
        category="spatial_reasoning",
        title="Calibrated Camera Frustum Coverage",
        description="Compose a centered hero sculpture occupying meaningful camera frame coverage with zero viewport clipping.",
        bpy_setup="""
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.42, location=(0.0, 0.0, 0.42))
obj = bpy.context.active_object
obj.name = 'FramedSculpture'
bpy.ops.object.shade_smooth()
""",
        required_passes=("rgb", "wireframe"),
        min_framing_coverage=0.02,
    ),
    BenchTask(
        task_id="robotics_aov_completeness",
        category="robotics_synthetic",
        title="Synchronized 4-Pass Ground-Truth AOVs",
        description="Verify synchronized RGB, linear Z-depth, world-space normals, and instance segmentation passes plus 3D world AABBs.",
        bpy_setup="""
from mathutils import Vector
bpy.ops.mesh.primitive_monkey_add(size=0.75, location=(0.0, 0.0, 0.5))
obj = bpy.context.active_object
obj.name = 'AOVSpecimen'
bpy.context.view_layer.update()
min_z = min((obj.matrix_world @ Vector(c)).z for c in obj.bound_box)
obj.location.z -= min_z
bpy.ops.object.shade_smooth()
""",
        required_passes=("rgb", "depth", "normals", "segmentation"),
        render_cycles=True,
    ),
    BenchTask(
        task_id="material_roughness_sweep",
        category="lookdev",
        title="Physically Based Metallic & Dielectric Shader Rig",
        description="Assign distinct metallic and glossy dielectric Principled BSDF materials and verify clean Cycles OptiX AgX render.",
        bpy_setup="""
for idx, (x, met, rough) in enumerate([(-0.55, 1.0, 0.15), (0.55, 0.0, 0.08)]):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.32, location=(x, 0.0, 0.32))
    o = bpy.context.active_object
    o.name = f'ShaderSphere_{idx}'
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new(f'BenchMat_{idx}')
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = met
    bsdf.inputs['Roughness'].default_value = rough
    o.data.materials.append(m)
""",
        required_passes=("rgb", "normals"),
        render_cycles=True,
    ),
    BenchTask(
        task_id="stacked_contact_geometry",
        category="spatial_reasoning",
        title="Zero-Penetration Stacked Geometry",
        description="Stack two architectural blocks cleanly flush without mesh interpenetration or floating warnings.",
        bpy_setup="""
bpy.ops.mesh.primitive_cube_add(size=0.60, location=(0.0, 0.0, 0.30))
bpy.context.active_object.name = 'BasePlinth'
bpy.ops.mesh.primitive_cube_add(size=0.34, location=(0.0, 0.0, 0.772))
bpy.context.active_object.name = 'TopCube'
""",
        required_passes=("rgb", "depth"),
    ),
    BenchTask(
        task_id="budget_guardrail_probe",
        category="infrastructure",
        title="Cycles Pre-Flight Cost Guardrail Verification",
        description="Verify metered Cycles OptiX render completes cleanly inside a strict $0.05 max_cost_usd ceiling.",
        bpy_setup="""
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.35, depth=0.75, location=(0.0, 0.0, 0.375))
bpy.context.active_object.name = 'BudgetCone'
bpy.ops.object.shade_smooth()
""",
        required_passes=("rgb",),
        max_cost_usd=0.05,
        render_cycles=True,
    ),
)
