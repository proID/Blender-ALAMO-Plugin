"""Run with blender --background --factory-startup --python-exit-code 1 --python tests/blender_smoke.py."""
import math
from pathlib import Path
import struct
import sys
import tempfile

import bpy

if not bpy.app.background or not bpy.app.factory_startup:
    raise RuntimeError("Run only in a fresh background session with --factory-startup")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import io_alamo_tools as alamo


def check_registration(enabled):
    for owner, name in ((bpy.types.Scene, "ActiveSkeleton"), (bpy.types.Scene, "modelFileName"),
                        (bpy.types.Object, "HasCollision"), (bpy.types.Action, "AnimationEndFrame"),
                        (bpy.types.Material, "shaderList"), (bpy.types.Material, "BaseTexture"),
                        (bpy.types.PoseBone, "proxyIsHiddenAnimation")):
        assert hasattr(owner, name) == enabled, name


def triangle(name, shader="MeshAlpha.fx"):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    mesh.uv_layers.new()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    material = bpy.data.materials.new(name)
    material.shaderList.shaderList = shader
    mesh.materials.append(material)
    return obj


def make_rig():
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    bpy.context.scene.ActiveSkeleton.skeletonEnum = rig.name
    bpy.ops.object.mode_set(mode='EDIT')
    bone = rig.data.edit_bones[0]
    bone.name = "Marker.ALO"
    bone.head, bone.tail = (0, 0, 0), (0, 1, 0)
    bone.EnableProxy = True
    bone.ProxyName = "FX.ALO"
    bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.pose.select_all(action='SELECT')
    pose = rig.pose.bones[0]
    pose.rotation_mode = 'XYZ'
    for frame, x, angle in [(0, 0, 0), (7, 3.5, 0.7)]:
        pose.location.x = x
        pose.rotation_euler.z = angle
        pose.keyframe_insert(data_path="location", index=0, frame=frame)
        pose.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)
    data = rig.animation_data
    action, slot = data.action, data.action_slot
    action.name = "Travel"
    action.AnimationEndFrame = 7
    # Object channels must not count towards per-frame ALA bone tracks.
    rig.keyframe_insert(data_path="location", index=0, frame=0)
    for frame in range(8):
        pose.proxyIsHiddenAnimation = not bool(0xB3 & (1 << frame))
        pose.keyframe_insert(data_path="proxyIsHiddenAnimation", frame=frame)
    bpy.context.scene.frame_set(2)
    assert bpy.ops.alamo.delete_keyframe_proxy.poll()
    assert bpy.ops.alamo.delete_keyframe_proxy() == {'FINISHED'}
    assert not bpy.ops.alamo.delete_keyframe_proxy.poll()
    pose.proxyIsHiddenAnimation = False
    assert bpy.ops.alamo.set_keyframe_proxy() == {'FINISHED'}
    assert bpy.ops.alamo.delete_keyframe_proxy.poll()
    assert alamo.validation.checkProxyKeyframes()
    # Other slots, empty actions, and actions on non-rig objects stay separate.
    action.slots.new(id_type='OBJECT', name="Unused")
    bpy.data.actions.new("Empty")
    bpy.ops.object.mode_set(mode='OBJECT')
    assert data.action_slot == slot
    return rig


def expect_error(operator, text, **kwargs):
    try:
        result = operator(**kwargs)
    except RuntimeError as exc:
        assert text in str(exc), exc
    else:
        assert result == {'CANCELLED'}, result


def roundtrip(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    dest = folder / "Sample.alo"
    clip = folder / "Sample_Travel.ALA"
    # Invalid input must not truncate an existing file.
    clip.write_bytes(b"keep")
    expect_error(bpy.ops.export_anim.ala, "armature", filepath=str(clip))
    assert clip.read_bytes() == b"keep"
    clip.unlink()

    obj = triangle("Hull")
    obj.data.name = "HullGeometry"
    obj.data.materials[0].BaseTexture = "Expected.dds"
    obj.data.materials[0].Shininess = 4
    obj.keyframe_insert(data_path="location", frame=0)
    collision = triangle("Collision", "MeshCollision.fx")
    collision.Hidden = collision.HasCollision = True
    rig = make_rig()
    data = rig.animation_data
    scene.frame_set(4, subframe=0.25)
    state = (data.action, data.action_slot, bpy.context.object, bpy.context.mode, len(bpy.data.meshes))
    assert bpy.ops.export_mesh.alo(filepath=str(dest), exportAnimations=True) == {'FINISHED'}
    assert (data.action, data.action_slot, bpy.context.object, bpy.context.mode, len(bpy.data.meshes)) == state
    assert obj.data.name == "HullGeometry"
    assert scene.frame_current == 4 and scene.frame_subframe == 0.25
    assert set(folder.iterdir()) == {dest, clip}
    raw = clip.read_bytes()
    assert struct.unpack_from("<II", raw) == (0x1000, (len(raw) - 8) | 0x80000000)
    # Mini-chunks 11, 12 and 13 are the per-frame rotation, translation and scale widths.
    assert [struct.unpack_from("<I", raw, 18 + i * 6)[0] for i in (3, 4, 5)] == [4, 3, 0]
    assert b"\x07\x10\0\0\x01\0\0\0\xb3" in raw
    # Matching prefix, incompatible skeleton. Automatic discovery can skip this clip.
    stray = folder / "Sample_Other.ALA"
    stray.write_bytes(raw.replace(b"Marker.ALO", b"Absent.ALO"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    untouched = triangle("External")
    constraint = untouched.constraints.new('CHILD_OF')
    constraint.inverse_matrix[0][3] = 4
    assert bpy.ops.import_mesh.alo(filepath=str(dest), importAnimations=True) == {'FINISHED'}
    assert constraint.inverse_matrix[0][3] == 4
    assert not untouched.hide_get()
    assert len(bpy.data.actions) == 1
    assert bpy.data.objects["Collision"].HasCollision
    hull = bpy.data.objects["Hull"]
    assert hull.data.materials[0].BaseTexture == "Expected.dds"
    assert hull.data.materials[0].Shininess == 4
    rig = alamo.utils.findArmature()
    assert rig.animation_data.action.name == "Travel"
    assert rig.animation_data.action.AnimationEndFrame == 7
    expect_error(bpy.ops.import_anim.ala, "Absent.ALO", filepath=str(stray))
    assert len(bpy.data.actions) == 1
    for i in range(8):
        bpy.context.scene.frame_set(i)
        pose = rig.pose.bones["Marker.ALO"]
        assert pose.proxyIsHiddenAnimation == (not bool(0xB3 & (1 << i))), i
    assert math.isclose(pose.location.x, 3.5, abs_tol=0.0001)
    assert math.isclose(pose.rotation_quaternion.angle, 0.7, abs_tol=0.0002)
    assert bpy.ops.export_anim.ala(filepath=str(folder / "Single")) == {'FINISHED'}
    assert (folder / "Single.ala").is_file()
    assert bpy.context.scene.frame_current == 7 and bpy.context.mode == 'OBJECT'


def check_shadow():
    tetra = [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)]
    vertices = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
    indices, open_faces = alamo.shadow.restore_surface(vertices, tetra[:-1])
    assert len(indices) == 4 and len(open_faces) == 3
    mesh = bpy.data.meshes.new("Open")
    mesh.from_pydata(vertices, [], tetra[:-1])
    assert alamo.shadow.fill_holes(mesh, 0) == 0
    assert len(mesh.polygons) == 3
    assert alamo.shadow.fill_holes(mesh, 3) == 1
    assert len(mesh.polygons) == 4
    assert alamo.shadow.fill_holes(mesh, 3) == 0
    bpy.data.meshes.remove(mesh)
    assert alamo.shadow.restore_surface(vertices, tetra + [tetra[0]]) is None
    # Split an endpoint across two faces with a zero-width connector.
    stitched = [tetra[0], (4, 3, 1), *tetra[2:], (0, 4, 1)]
    indices, faces = alamo.shadow.restore_surface(vertices + [vertices[0]], stitched)
    assert len(indices) == 4 and len(faces) == 4
    # A reversed pair forming an internal flap is absent from the outer hull.
    extra = [(0.5, 0.25, 0.25)]
    indices, faces = alamo.shadow.restore_surface(vertices + extra, tetra + [(1, 2, 4), (2, 1, 4)])
    assert len(indices) == 4 and len(faces) == 4
    # Triangles sharing only a point must not weld two separate closed shells.
    other = [(a + 4, b + 4, c + 4) for a, b, c in tetra]
    duplicate = [(0, 0, 0), (-1, 0, 0), (0, -1, 0), (0, 0, -1)]
    indices, faces = alamo.shadow.restore_surface(vertices + duplicate, tetra + other)
    assert len(indices) == 8 and len(faces) == 8


alamo.register()
try:
    check_registration(True)
    check_shadow()
    with tempfile.TemporaryDirectory() as test_dir:
        roundtrip(Path(test_dir))
finally:
    alamo.unregister()
check_registration(False)
alamo.register()
check_registration(True)
alamo.unregister()
check_registration(False)
print("ALAMO smoke tests passed on Blender", bpy.app.version_string)
