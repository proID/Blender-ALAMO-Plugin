import bpy
from . import settings, utils

from bpy.props import (StringProperty,
                       BoolProperty,
                       IntProperty,
                       FloatProperty,
                       EnumProperty,
                       PointerProperty,
                       )
from bpy.types import (Panel,
                       Operator,
                       PropertyGroup,
                       )
import struct
import mathutils
import math
from math import pi
from mathutils import Vector
from bpy.props import *
from bpy_extras.io_utils import ExportHelper, ImportHelper
import sys
import os
import bmesh


class IncompatibleAnimationError(ValueError):
    """An animation uses a different skeleton or unsupported format."""


class animation_data():
        def __init__(self):

            self.num_frames = 0
            self.fps = 0
            self.num_bones = 0

            self.bone_name_list = []
            self.bone_index = []

            self.translation_offset = []
            self.translation_index = []
            self.translation_data = []
            self.translation_block_size = 0
            self.translation_scale = []
            self.translation_data = []

            self.scaleIndex = []
            self.scale_offset = []

            self.rotation_index = []
            self.default_rotation = []
            self.rotation_block_size = 0
            self.rotation_data = []

            self.visibilityAnimation = []
            self.visibilityDict = {}

def read_length(file):
    #the hight bit is used to tell if chunk holds data or chunks, so if it is set it has to be ignored when calculating length
    length = struct.unpack("<I", file.read(4))[0]
    if length >= 2147483648:
        length -= 2147483648
    return length

def read_visibility_data(data, bone_Name):
    length = utils.read_int(file.read(4))
    # Visibility is little-endian within each byte, including 0x0B and 0xB0.
    packed = file.read(length)
    if len(packed) * 8 < data.num_frames:
        raise ValueError(f"Truncated visibility track for {bone_Name}")
    data.visibilityDict[bone_Name] = ''.join(f'{v:08b}'[::-1] for v in packed)[:data.num_frames]


def read_translation_data(data):
    counter_limit = data.num_frames * data.translation_block_size * 3
    counter = 0
    while (counter < counter_limit):
        vector = mathutils.Vector((0, 0, 0))
        vector[0] = utils.read_u_short(file.read(2))
        vector[1] = utils.read_u_short(file.read(2))
        vector[2] = utils.read_u_short(file.read(2))
        data.translation_data.append(vector)
        counter += 3

def read_rotation_data(data):
    counter_limit = data.num_frames * data.rotation_block_size * 4
    counter = 0
    while (counter < counter_limit):
        q = mathutils.Quaternion()
        q[1] = utils.read_short(file.read(2))
        q[2] = utils.read_short(file.read(2))
        q[3] = utils.read_short(file.read(2))
        q[0] = utils.read_short(file.read(2))

        for i in range(4):
            q[i] = q[i] / 32767.0

        data.rotation_data.append(q)
        counter += 4

def read_next_chunk(path):
    data = animation_data()
    file_size = os.path.getsize(path)
    while file.tell() < file_size:
        active_chunk = file.read(4)
        if active_chunk == b"\x00\x10\x00\00":
            file.seek(4, 1)  # skip size
        elif active_chunk == b"\x01\x10\x00\00":
            if(struct.unpack("<I", file.read(4))[0] != 36):
                raise IncompatibleAnimationError("Convert this animation to Forces of Corruption format first")
            read_animation_information(data);
        elif active_chunk == b"\x02\x10\x00\00":
            file.seek(4, 1)  # skip size
        elif active_chunk == b"\x03\x10\x00\00":
            length = read_length(file)
            global end_position
            end_position = file.tell() + length
            if end_position > file_size:
                raise ValueError("Truncated ALA bone chunk")
            read_bone_animation_info(data);
        elif active_chunk == b"\x0A\x10\x00\00":
            file.seek(4, 1)  # skip size
            read_translation_data(data)
        elif active_chunk == b"\x09\x10\x00\00":
            file.seek(4, 1)  # skip size
            read_rotation_data(data)
    return data

def read_animation_information(data):
    file.seek(2, 1)  # skip mini chunk and size
    data.num_frames = utils.read_int(file.read(4))
    file.seek(2, 1)  # skip mini chunk and size
    data.fps = utils.read_float(file.read(4))
    file.seek(2, 1)  # skip mini chunk and size
    data.num_bones = utils.read_int(file.read(4))
    file.seek(2, 1)  # skip mini chunk and size
    data.rotation_block_size = int(utils.read_int(file.read(4)) / 4)
    file.seek(2, 1)  # skip mini chunk and size
    data.translation_block_size = int(utils.read_int(file.read(4)) / 3)
    file.seek(2, 1)  # skip mini chunk and size
    data.scale_block_size = utils.read_int(file.read(4))

def read_bone_name(data):
    length = struct.unpack("<B", file.read(1))[0]
    name = file.read(length).rstrip(b'\x00').decode('utf-8', errors='replace')
    candidate = name
    suffix = 1
    while candidate in data.bone_name_list:
        candidate = f"{name}.{suffix:03d}"
        suffix += 1
    return candidate


def read_bone_animation_info(data):
    bone_Name = None
    while file.tell()<end_position:
        active_child_chunk = file.read(1)
        if active_child_chunk == b"\04":
            bone_Name = read_bone_name(data)
            data.bone_name_list.append(bone_Name)
            continue
        elif active_child_chunk == b"\05":
            file.seek(1, 1)  # skip mini chunk size
            data.bone_index.append(utils.read_int(file.read(4)))
            continue
        elif active_child_chunk == b"\06":
            file.seek(1, 1)  # skip mini chunk size
            vector = mathutils.Vector((0, 0, 0))
            vector[0] = utils.read_float(file.read(4))
            vector[1] = utils.read_float(file.read(4))
            vector[2] = utils.read_float(file.read(4))
            data.translation_offset.append(vector)
            continue
        elif active_child_chunk == b"\07":
            file.seek(1, 1)  # skip mini chunk size
            vector = mathutils.Vector((0, 0, 0))
            vector[0] = utils.read_float(file.read(4))
            vector[1] = utils.read_float(file.read(4))
            vector[2] = utils.read_float(file.read(4))
            data.translation_scale.append(vector)
            continue
        elif active_child_chunk == b'\08':
            file.seek(1, 1)  # skip mini chunk size
            scale_offset = []
            scale_offset.append(struct.unpack("<f", file.read(4))[0])
            scale_offset.append(struct.unpack("<f", file.read(4))[0])
            scale_offset.append(struct.unpack("<f", file.read(4))[0])
            continue
        elif active_child_chunk == b'\n':
            bytes = file.read(1) + bytearray(3)
            length = struct.unpack("<I", bytes)[0]  # get string length
            file.seek(length,1)
            continue
        elif active_child_chunk == b'\010':
            file.seek(1, 1)  # skip mini chunk size
            scale_offset = []
            scale_offset.append(struct.unpack("<f", file.read(4))[0])
            scale_offset.append(struct.unpack("<f", file.read(4))[0])
            scale_offset.append(struct.unpack("<f", file.read(4))[0])
            continue
        elif active_child_chunk == b"\t":
            file.seek(1, 1)  # skip mini chunk size
            scale_scale = []
            scale_scale.append(struct.unpack("<f", file.read(4))[0])
            scale_scale.append(struct.unpack("<f", file.read(4))[0])
            scale_scale.append(struct.unpack("<f", file.read(4))[0])
            continue
        elif active_child_chunk == b"\016":
            file.seek(1, 1)  # skip mini chunk size
            index = utils.read_short(file.read(2))
            data.translation_index.append(index)
            if index != -1:
                index = int(index / 3)
            continue
        elif active_child_chunk == b"\017":
            file.seek(1, 1)  # skip mini chunk size
            scaleIndex = []
            scaleIndex.append(utils.read_short(file.read(2)))
            continue
        elif active_child_chunk == b"\020":
            file.seek(1, 1)  # skip mini chunk and size
            index = utils.read_short(file.read(2))
            if index != -1:
                index = int(index / 4)
            data.rotation_index.append(index)
            continue
        elif active_child_chunk == b"\021":
            file.seek(1, 1)  # skip mini chunk and size
            q = mathutils.Quaternion()
            q[1] = utils.read_short(file.read(2))
            q[2] = utils.read_short(file.read(2))
            q[3] = utils.read_short(file.read(2))
            q[0] = utils.read_short(file.read(2))

            for i in range(4):
                q[i] = q[i] / 32767.0

            data.default_rotation.append(q)
            continue

    chunk = file.read(4)
    if chunk == b"\x07\x10\x00\00":
        read_visibility_data(data, bone_Name)
    else:
        file.seek(-len(chunk), 1)

def create_animation(data):
    action = utils.getCurrentAction()
    action.AnimationEndFrame = data.num_frames-1
    action.use_fake_user = True

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = data.num_frames-1
    scene.render.fps = int(data.fps)
    scene.frame_set(0)

    utils.setModeToObject()

    armature = utils.findArmature()
    armature.select_set(True)  # select the skeleton
    bpy.context.view_layer.objects.active = armature

    bpy.ops.object.mode_set(mode='POSE')  # enter pose mode

    bpy.ops.pose.rot_clear()
    bpy.ops.pose.scale_clear()
    bpy.ops.pose.transforms_clear()

    fps_counter = 0 #initialize fps_counter, coresponds to current animation frame

    while fps_counter < data.num_frames:
        bone_counter = 0
        while bone_counter < data.num_bones:
            #unpack data
            if data.rotation_index[bone_counter] != -1:
                rotation_unpacked = data.rotation_data[fps_counter * data.rotation_block_size + data.rotation_index[bone_counter]]
            else:
                rotation_unpacked = data.default_rotation[bone_counter]

            offset = data.translation_offset[bone_counter]
            if data.translation_index[bone_counter] != -1:
                scale = data.translation_scale[bone_counter]
                t_packed = data.translation_data[fps_counter * data.translation_block_size + int(data.translation_index[bone_counter] / 3)] #translation index counts floats, data is stored as vector, thats why divide by 3
                for i in range(3):
                    t_packed[i] = t_packed[i] * scale[i]
                location_unpacked = offset + t_packed
            else:
                location_unpacked = offset

            translationMatrix = mathutils.Matrix.Translation(location_unpacked).to_4x4()
            rotationMatrix = rotation_unpacked.to_matrix().to_4x4()

            if data.bone_name_list[bone_counter] in armature.pose.bones:
                pose = armature.pose.bones[data.bone_name_list[bone_counter]]  #pose bone of current bone
                bone = armature.data.bones[data.bone_name_list[bone_counter]]    #bone of current bone

                if(pose.parent != None):
                    pose.matrix = pose.parent.matrix @ translationMatrix @ rotationMatrix
                else:
                    pose.matrix = translationMatrix @ rotationMatrix

                if data.rotation_index[bone_counter] != -1 or fps_counter == 0 or fps_counter == data.num_frames - 1:
                     pose.keyframe_insert(data_path='rotation_quaternion')

                if data.translation_index[bone_counter] != -1 or fps_counter == 0:
                    pose.keyframe_insert(data_path='location')

                if bone.name in data.visibilityDict:
                    pose.proxyIsHiddenAnimation = (data.visibilityDict[pose.name][scene.frame_current] == '0')
                    pose.keyframe_insert(data_path='proxyIsHiddenAnimation')

            bone_counter += 1
        fps_counter += 1
        scene.frame_set(scene.frame_current + 1)
    scene.frame_set(0)

def validate(data):
    armature = utils.findArmature()
    if armature is None:
        raise IncompatibleAnimationError("Select an ALAMO armature before importing an animation")
    if data.num_frames < 1 or data.num_bones < 1 or data.num_bones != len(data.bone_name_list):
        raise ValueError("Invalid ALA frame or bone count")
    for name in data.bone_name_list:
        if name not in armature.data.bones:
            raise IncompatibleAnimationError(f'Bone "{name}" does not belong to {armature.name}')


class AnimationImporter:
    def loadAnimation(self, filePath):
        global file
        with open(filePath, 'rb') as file:
            data = read_next_chunk(filePath)
        validate(data)

        name = os.path.splitext(os.path.basename(filePath))[0]
        model = bpy.context.scene.modelFileName
        if model and name.casefold().startswith(model.casefold() + "_"):
            name = name[len(model) + 1:]

        arm = utils.findArmature()
        animation = arm.animation_data_create()
        action = bpy.data.actions.new(name)
        animation.action = action
        animation.action_slot = action.slots.new(id_type='OBJECT', name=arm.name)
        create_animation(data)


class ALA_Importer(bpy.types.Operator):
    """ALA Importer"""      # blender will use this as a tooltip for menu items and buttons.
    bl_idname = "import_anim.ala"        # unique identifier for buttons and menu items to reference.
    bl_label = "Import ALA File"         # display name in the interface.
    bl_options = {'REGISTER', 'UNDO'}  # enable undo for the operator.
    filename_ext = ".ala"
    filter_glob : StringProperty(default="*.ala", options={'HIDDEN'})
    bl_info = {
        "name": "ALA Importer",
        "category": "Import",
    }

    filepath : StringProperty(name="File Path", description="Filepathused for importing the ALA file", maxlen=1024, default="")

    def execute(self, context):        # execute() is called by blender when running the operator.

        importer = AnimationImporter()
        animPath = self.properties.filepath
        try:
            importer.loadAnimation(animPath)
        except (ValueError, OSError, struct.error) as exc:
            self.report({'ERROR'}, f"ALAMO - {exc}")
            return {'CANCELLED'}
        utils.setModeToObject()
        return {'FINISHED'}            # this lets blender know the operator finished successfully.

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
