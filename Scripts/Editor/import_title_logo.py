"""Set up the title logo in /Game/UI/TitleLogo (docs/tech/title-logo.md) from the generator's output
(Scripts/Art/title_logo/make_title_logo.py -> Content/UI/TitleLogo/Logo_*.png + layout.json):
  - every texture listed in layout.json, (re)imported from its .png in place as a UI texture: nearest
    filtering, no mips, UI group, UserInterface2D (RGBA) compression, sRGB, never streamed;
  - DA_TitleLogo (UTitleLogoAsset): created when missing; its Canvas and Layers are rewritten from
    layout.json, every other setting (placement, look, animation) is left as the designers set it;
  - Logo_* textures the generator no longer makes, and the old title material M_TitleLogo, are
    deleted (asset and .png) when nothing references them.
Run in the editor (not in Play): py "<this file>". Needs the C++ module with UTitleLogoAsset.
"""
import json
import os
import unreal

EAL = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
DEST = '/Game/UI/TitleLogo'
SRC_DIR = os.path.join(unreal.Paths.project_content_dir(), 'UI', 'TitleLogo')
LAYOUT = os.path.join(unreal.Paths.project_dir(), 'Scripts', 'Art', 'title_logo', 'layout.json')
KINDS = {
    'Backing': unreal.TitleLogoLayerKind.BACKING,
    'Decoration': unreal.TitleLogoLayerKind.DECORATION,
    'Gear': unreal.TitleLogoLayerKind.GEAR,
    'Shadow': unreal.TitleLogoLayerKind.SHADOW,
    'Title': unreal.TitleLogoLayerKind.TITLE,
    'Subtitle': unreal.TitleLogoLayerKind.SUBTITLE,
}

if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('TITLE_LOGO: stop Play first')


def setup_texture(name):
    path = os.path.abspath(os.path.join(SRC_DIR, name + '.png'))
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    texture = unreal.load_asset('%s/%s' % (DEST, name))
    if not isinstance(texture, unreal.Texture2D):
        raise RuntimeError('TITLE_LOGO import failed: %s' % path)
    texture.set_editor_property('filter', unreal.TextureFilter.TF_NEAREST)
    texture.set_editor_property('mip_gen_settings', unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property('never_stream', True)
    texture.set_editor_property('srgb', True)
    texture.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(texture, only_if_is_dirty=False)
    return texture


def setup_asset(layout, textures):
    asset_path = '%s/DA_TitleLogo' % DEST
    if EAL.does_asset_exist(asset_path):
        asset = unreal.load_asset(asset_path)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property('data_asset_class', unreal.TitleLogoAsset)
        asset = TOOLS.create_asset('DA_TitleLogo', DEST, unreal.TitleLogoAsset, factory)
        unreal.log('TITLE_LOGO created %s' % asset_path)
    layers = []
    for e in layout['layers']:
        layer = unreal.TitleLogoLayer()
        layer.set_editor_property('name', e['name'])
        layer.set_editor_property('texture', textures[e['texture']])
        layer.set_editor_property('kind', KINDS[e['kind']])
        layer.set_editor_property('offset', unreal.IntPoint(*e['offset']))
        layer.set_editor_property('size', unreal.IntPoint(*e['size']))
        layer.set_editor_property('frames', int(e['frames']))
        layer.set_editor_property('columns', int(e['columns']))
        layer.set_editor_property('frames_per_second', float(e['fps']))
        layers.append(layer)
    asset.set_editor_property('canvas', unreal.IntPoint(*layout['canvas']))
    asset.set_editor_property('layers', layers)
    asset.set_editor_property('visual_centre', unreal.Vector2D(*layout['visual_centre']))
    EAL.save_loaded_asset(asset, only_if_is_dirty=False)
    unreal.log('TITLE_LOGO %s: canvas %s, %d layers' % (asset_path, layout['canvas'], len(layers)))


def remove_stale(current):
    """Old Logo_* textures and the old title material: delete when unreferenced (asset, then .png)."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    stale = []
    for data in registry.get_assets_by_path(DEST, recursive=False):
        name = str(data.asset_name)
        cls = str(data.asset_class_path.asset_name)
        if (name.startswith('Logo_') and cls == 'Texture2D' and name not in current) or name == 'M_TitleLogo':
            stale.append(name)
    # The material first: it references an old texture.
    for name in sorted(stale, key=lambda n: n != 'M_TitleLogo'):
        path = '%s/%s' % (DEST, name)
        # DA_TitleLogo was just rewritten without it (the registry may not know yet), so it doesn't count.
        refs = [r for r in EAL.find_package_referencers_for_asset(path, False) if not str(r).endswith('/DA_TitleLogo')]
        if refs:
            unreal.log_warning('TITLE_LOGO kept %s: referenced by %s' % (path, list(refs)))
            continue
        ok = EAL.delete_asset(path)
        png = os.path.join(SRC_DIR, name + '.png')
        if ok and os.path.exists(png):
            os.remove(png)
        unreal.log('TITLE_LOGO removed %s: %s' % (path, ok))


with open(LAYOUT) as f:
    layout = json.load(f)
textures = {name: setup_texture(name) for name in layout['textures']}
unreal.log('TITLE_LOGO textures ready: %d' % len(textures))
setup_asset(layout, textures)
remove_stale(set(layout['textures']))
