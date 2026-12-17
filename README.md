# ALAMO Tools for Blender 5.3

Import and export ALAMO models (`.alo`) and Forces of Corruption animations (`.ala`).
This community fork builds on [andrewfullard's 5.x branch](https://github.com/andrewfullard/Blender-ALAMO-Plugin/tree/4771f36a4551db02b938278eb02349ffcefc09d9).
The [unchanged upstream snapshot](https://github.com/proID/Blender-ALAMO-Plugin/tree/5.x-version) is available for comparison.

**Tested on Blender 5.3.1 for Windows x64** in background mode. Checks cover installation, registration,
model and animation round trips and disabling the add-on. In-game rendering and the interactive UI still need evaluation.

## Install

1. Download [Blender-ALAMO-Plugin-0.5.3.zip](https://github.com/proID/Blender-ALAMO-Plugin/releases/download/v0.5.3/Blender-ALAMO-Plugin-0.5.3.zip) from the release. Keep it zipped.
2. Open **Edit → Preferences → Add-ons**. Choose **Install from Disk** in the top-right menu and select the release ZIP.
3. Enable **ALAMO Tools**. Verify that **File → Import** and **File → Export** each list ALO and ALA.
4. Start with an empty scene. Import a copy of an ALO and export to a separate folder. Retain the source files.

Only one copy of `io_alamo_tools` should be enabled. The release includes the add-on and MIT license.
Supply your own game models and textures. For texture previews keep the `Models` and `Textures` directories next to one another.

## Supported formats

The exporter supports the .alo model format used in both Empire at War and its addon Forces of Corruption.  
The animation format differs between the base game and the addon. Only the latter is supported.  
If necessary animations can be converted with an external [tool](https://modtools.petrolution.net/tools/AnimationConverter).

## Exporting Objects

When exporting or importing it's a good idea to open the Blender [console](https://docs.blender.org/manual/en/latest/advanced/command_line/introduction.html).
Warnings and errors are displayed here.
Common issues when exporting include missing UVs or vertex weights when using shaders that need them and not assigning a material.  

## Transform

Every object should remain without an object level transformation, so the origin should remain at the center without rotation
and scaling.  
Object transforms will be ignored when exporting. To move an object to a specific location it has to be attached to a bone.  
This is done by using a [child of constraint](https://docs.blender.org/manual/en/latest/animation/constraints/relationship/child_of.html).  
To automate this process the 'Create Constraint Bone' button can be used. An active armature has to be selected and the selected
object must not have a child of constraint. This will create a new bone in the active skeleton at using the transform of the object. The object will be constrained to the bone and the transform will be reset. As a result the object should remain at the same position and rotation.

## Shadow meshes

A mesh using `MeshShadowVolume.fx` or `RSkinShadowVolume.fx` must be a closed manifold for export.
The importer rejoins vertices along shadow extrusion seams and separates shells that only touch.
By default it keeps open boundaries visible for editing. In Edit Mode use **Select → Select All by Trait → Non-Manifold**
to inspect an invalid shadow mesh.

**Fill Shadow Holes (Edges)** is an optional ALO import setting. Its default of `0` leaves holes open.
For a missing cap with twelve boundary edges, try `12` on a copy. The importer accepts the repair only if
the resulting shadow is closed and consistently wound. Inspect the new triangles before export.
An intentional opening may need manual work. The exporter still rejects open shadows.

## UI

### Sidebar

The sidebar(default hotkey: 'N') offers an ALAMO properties option. 
This lists the file format specific properties of the active object.

Validate:

- Check for any problems that would cause an export to fail.

Object tools (Mesh in object-mode):

- HasCollision: treated as collider ingame
- Hidden: invisible ingame

Armature Settings (always avaible):

- ActiveSkeleton: Files can only contain a single skeleton. Choose the skeleton that is used when exporting

Bone Tools (Bone in edit-mode):

- billboardMode: Sets the billboard mode. Can only be set on individually-selected bones.
- Visible: Visibility of attached object
- EnableProxy: bone is a proxy to spawn effects ingame, enables additional options: 
- proxyIsHidden: flag that determines if the proxy is initially hidden
- altDecreaseStayHidden: prevents proxies to become visible when the alt level decreases
- ProxyName: name of the effect to be attached to the proxy. Can only be set on individually-selected bones.

Bone properties (Bone in pose-mode):

- proxyIsHiddenAnimation: animated visibility of the proxy
- Action End Frames: per action, length of the animation

Debug:

- Unmodified original UI

### Gotchas

- Any clicks on the sidebar, but not on an active control, will be treated as a click in the 3d view. This can cause you to lose your selection.
- On validation, errors only pop up briefly, and warnings don't pop up at all. Recommend opening an Info panel when validating.

### Alamo material properties

Section in the Material Properties tab dedicated to shader settings, including textures.  
The shader to be used ingame can be selected from the shaderList. The avaible options change depending on the shader.  
Most options can be left at default values, however textures should be chosen.  
To do this load the texture into Blender as an image. The texture options offer an dropdown menu with all avaible images.  
Note that only the texture name is written to the file, the texture itself must be placed in the appropriate 
mod directory in order to be found by the game.  

## Animations

Select the active skeleton in the ALAMO sidebar. Single ALA export reads its active action slot.
Set **Action End Frames** to the last frame to export, counting from frame zero.
The exporter samples location and rotation from the evaluated pose and writes proxy visibility per frame.
Scale animation is unsupported.

**Import Animations** looks next to the model for `ModelName_ClipName.ala` files.
It warns and skips incompatible skeletons. **Export Animations** writes one ALA per matching action.
For actions with several slots, select the appropriate slot on the rig before export.
Unrelated object animation and empty actions are ignored. Review batch exports in a new directory.

## Build and test

Run from the repository root with Python 3 and Blender on the path.

```sh
python scripts/package.py
blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python tests/blender_smoke.py
```

The build writes the installable ZIP to `dist/`. The test creates a temporary rig, meshes and animation.
It checks both success and expected error paths. Look for `ALAMO smoke tests passed` and exit code zero.
No game files are required.

## Adding custom shaders

All shader settings are stored in 'settings.py'.  
The 'material_parameter_dict' contains a shader name as a key. The corresponding item is a list of strings. 
Every string is a shader parameter. Every paramater name needs to match the shaders HLSL parameter name exactly.  
If a new parameter is used that is not yet used by another shader it has to be added to Blenders material properties.  
Register the property in `UI_material.py` and delete it in `unregister()`.
See the [Blender property documentation](https://docs.blender.org/api/current/bpy.props.html).

Every shader also needs a vertex format. This tells the engine what vertex data to pass to the vertex shader. 
This is implemented with a second dictionary called 'vertex_format_dict', with the key being the shader name and the item the formats name as a string.  

If a shader uses normal mapping its name has to be added to the 'bumpMappingList' list.  

## References

- [ALAMO Object File Format](https://modtools.petrolution.net/docs/AloFileFormat)
- [ALAMO Animation File Format](https://modtools.petrolution.net/docs/AlaFileFormat)
