import bpy
import struct
import mathutils

#utilities
def findArmature():
    armatureName = bpy.context.scene.ActiveSkeleton.skeletonEnum
    if armatureName == 'None':
        return None
    if armatureName == '':
        print("Warning! Armature name is empty. Is this intended?")
        return None
    return bpy.data.objects.get(armatureName)

def getCurrentAction():
    arm = findArmature()
    return arm.animation_data.action if arm and arm.animation_data else None


def slot_curves(action, slot):
    """Yield the F-curves for one slot, including actions without keyframes."""
    if action is None or slot is None:
        return
    for layer in action.layers:
        for strip in layer.strips:
            if strip.type == 'KEYFRAME':
                bag = strip.channelbag(slot)
                if bag is not None:
                    yield from bag.fcurves


def active_curves(armature):
    data = armature.animation_data if armature else None
    if data:
        yield from slot_curves(data.action, data.action_slot)


def action_slots_for_rig(armature):
    """Resolve at most one matching slot per action without reassigning the rig."""
    data = armature.animation_data
    if not data:
        return
    current = data.action_slot
    paths = {bone.path_from_id() for bone in armature.pose.bones}
    channels = {'location', 'rotation_euler', 'rotation_quaternion',
                'rotation_axis_angle', 'proxyIsHiddenAnimation'}
    for action in bpy.data.actions:
        candidates = []
        for slot in action.slots:
            if slot.target_id_type != 'OBJECT':
                continue
            if action == data.action and slot != current:
                continue
            users = slot.users()
            if users and armature not in users:
                continue
            keyed = {curve.data_path.rpartition('.')[0] for curve in slot_curves(action, slot)
                     if curve.data_path.startswith('pose.bones[')
                     and curve.data_path.rpartition('.')[2] in channels}
            if keyed and keyed <= paths:
                candidates.append(slot)
        if len(candidates) == 1:
            yield action, candidates[0]
        elif current:
            for slot in candidates:
                if slot.identifier == current.identifier:
                    yield action, slot
                    break


def clean_name(name):
    """Strip Blender's numeric suffix, preserving names such as fx.ALO."""
    base, dot, suffix = name.rpartition(".")
    return base if dot and len(suffix) == 3 and suffix.isdecimal() else name


def setModeToObject():
    if (bpy.context.mode != 'OBJECT'):
        bpy.ops.object.mode_set(mode='OBJECT')

def setModeToEdit():
    if (bpy.context.mode != 'EDIT'):
        bpy.ops.object.mode_set(mode='EDIT')

#pack

def pack_int(int):
    return struct.pack("<I", int)

def pack_float(float):
    return struct.pack("<f", float)

def pack_u_char(char):
    return struct.pack("<B", char)

def pack_char(char):
    return struct.pack("<b", char)

def pack_short(short):
    return struct.pack("<h", short)

def pack_u_short(short):
    return struct.pack("<H", short)


#unpack

def read_u_short(short):
    return struct.unpack("<H", short)[0]

def read_short(short):
    return struct.unpack("<h", short)[0]

def read_float(float):
    return struct.unpack("<f", float)[0]

def read_int(int):
    return struct.unpack("<I", int)[0]

def even(n):
    if n % 2 == 0:
        return True
    else:
        return False
