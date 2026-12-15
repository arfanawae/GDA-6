"""
setup_downtown.py - one-click editor setup for the Downtown project (Unreal Engine 5.5).

HOW TO RUN (inside the Unreal Editor, after the C++ module has been built):
    Tools > Execute Python Script...  -> pick this file
  or Output Log -> switch the "Cmd" box to "Python" ->  py "C:/path/to/GDA-6/Tools/EditorScripts/setup_downtown.py"

WHAT IT CREATES (existing assets are kept unless FORCE = True):
    Input       IA_* (16 actions) + IMC_OnFoot, IMC_Vehicle, IMC_Global with keyboard/mouse/gamepad keys
    Data        DT_Provinces (DataTable from DT_Provinces.json, re-imported every run so new data arrives)
                DA_WantedConfig, DA_Crime_Shooting / CarJack / Murder / CopKill
    UI          WBP_HUD, BP_HUD, WBP_WorldMap (Thai font picked up from _Downtown/UI/Shared/Fonts if present)
    Core        BP_PlayerCharacter, BP_PlayerController, BP_GameMode - all references filled in

Everything is logged to the Output Log (category LogPython) with a summary at the end.
Nothing here touches levels; open a map afterwards and press Play.
"""
import os

import unreal

# ------------------------------------------------------------------------------------------------ options
FORCE = False               # True = delete and recreate assets that already exist
REIMPORT_PROVINCES = True   # re-import DT_Provinces.json every run (picks up pipeline updates)
ROOT = "/Game/_Downtown"

# ------------------------------------------------------------------------------------------------ logging
_report = {"created": [], "updated": [], "skipped": [], "warnings": [], "errors": []}


def info(msg):
    unreal.log(f"[DowntownSetup] {msg}")


def warn(msg):
    _report["warnings"].append(msg)
    unreal.log_warning(f"[DowntownSetup] {msg}")


def error(msg):
    _report["errors"].append(msg)
    unreal.log_error(f"[DowntownSetup] {msg}")


EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


# ------------------------------------------------------------------------------------------------ helpers
def native(name):
    """C++ classes of the Downtown module (unreal.DTGameMode, ...). None if the module is not loaded."""
    cls = getattr(unreal, name, None)
    if cls is None:
        error(f"C++ class {name} not found - build the Downtown module and restart the editor first.")
    return cls


def set_props(obj, label, props):
    """Sets editor properties one by one; a failing one is reported and the rest still applied."""
    ok = True
    for key, value in props.items():
        if value is None:
            error(f"{label}.{key}: the asset it should point to is missing or failed to load - left unset")
            ok = False
            continue
        try:
            obj.set_editor_property(key, value)
        except Exception as exc:  # property renamed / wrong type
            warn(f"{label}.{key}: {exc}")
            ok = False
    return ok


def set_first(obj, names, value):
    """Sets the first property name that exists (Python names of bools differ between versions)."""
    for name in names:
        try:
            obj.set_editor_property(name, value)
            return True
        except Exception:
            continue
    return False


def create_asset(name, folder, asset_class, factory):
    """Returns (asset, created). Keeps an existing asset unless FORCE."""
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        if not FORCE:
            _report["skipped"].append(path)
            return EAL.load_asset(path), False
        EAL.delete_asset(path)
    EAL.make_directory(folder)
    try:
        asset = ASSET_TOOLS.create_asset(name, folder, asset_class, factory)
    except Exception as exc:
        error(f"cannot create {path}: {exc}")
        return None, False
    if asset is None:
        error(f"cannot create {path} (factory returned nothing)")
        return None, False
    _report["created"].append(path)
    return asset, True


def make_factory(factory_name, **props):
    cls = getattr(unreal, factory_name, None)
    if cls is None:
        return None
    factory = cls()
    for key, value in props.items():
        factory.set_editor_property(key, value)
    return factory


def blueprint(name, folder, parent_class):
    if parent_class is None:
        return None
    factory = make_factory("BlueprintFactory", parent_class=parent_class)
    bp, _ = create_asset(name, folder, unreal.Blueprint, factory)
    return bp


def widget_blueprint(name, folder, parent_class):
    if parent_class is None:
        return None
    factory = make_factory("WidgetBlueprintFactory", parent_class=parent_class)
    bp, _ = create_asset(name, folder, unreal.WidgetBlueprint, factory)
    return bp


def generated_class(bp_path):
    try:
        return EAL.load_blueprint_class(bp_path)
    except Exception as exc:
        error(f"cannot load class of {bp_path}: {exc}")
        return None


def configure_blueprint(bp_path, props):
    """Compiles the blueprint, writes class defaults, saves."""
    bp = EAL.load_asset(bp_path)
    if bp is None:
        return False
    lib = getattr(unreal, "BlueprintEditorLibrary", None)
    if lib is not None:
        try:
            lib.compile_blueprint(bp)
        except Exception as exc:
            warn(f"compile {bp_path}: {exc}")
    cls = generated_class(bp_path)
    if cls is None:
        return False
    cdo = unreal.get_default_object(cls)
    label = bp_path.split("/")[-1]
    ok = set_props(cdo, label, props)
    EAL.save_asset(bp_path, only_if_is_dirty=False)
    ok = verify_props(cdo, label, props) and ok
    if ok:
        _report["updated"].append(bp_path)
    return ok


def _ref_name(value):
    """Comparable name for objects/classes (path), plain value otherwise."""
    if value is None:
        return "None"
    for getter in ("get_path_name", "get_name"):
        fn = getattr(value, getter, None)
        if callable(fn):
            try:
                return str(fn())
            except Exception:
                pass
    return str(value)


def verify_props(obj, label, props):
    """Reads every object/class reference back after saving; reports values that did not stick."""
    ok = True
    for key, wanted in props.items():
        if wanted is None or isinstance(wanted, (bool, int, float, str)):
            continue
        try:
            got = obj.get_editor_property(key)
        except Exception as exc:
            warn(f"{label}.{key}: cannot read back ({exc})")
            continue
        if _ref_name(got) != _ref_name(wanted):
            error(f"{label}.{key} did not stick: wanted {_ref_name(wanted)}, got {_ref_name(got)} - set it by hand in Class Defaults")
            ok = False
    return ok


def key(name):
    k = unreal.Key()
    k.set_editor_property("key_name", name)
    try:
        if not unreal.InputLibrary.key_is_valid(k):
            warn(f"unknown key '{name}'")
    except Exception:
        pass
    return k


# ------------------------------------------------------------------------------------------------ input
VALUE_TYPES = {"bool": "BOOLEAN", "1d": "AXIS1D", "2d": "AXIS2D"}
ACTIONS = {
    "IA_Move": "2d", "IA_Look": "2d", "IA_Jump": "bool", "IA_Sprint": "bool", "IA_Aim": "bool",
    "IA_Fire": "bool", "IA_Reload": "bool", "IA_SwitchWeapon": "bool", "IA_Interact": "bool",
    "IA_Throttle": "1d", "IA_Brake": "1d", "IA_Steer": "1d", "IA_Handbrake": "bool",
    "IA_VehicleLook": "2d", "IA_ExitVehicle": "bool", "IA_Map": "bool",
}

# (action, key, modifiers)  modifiers: "swizzle" (YXZ), "negate" (all axes), "negate_y"
CONTEXTS = {
    "IMC_OnFoot": [
        ("IA_Move", "W", ["swizzle"]), ("IA_Move", "S", ["swizzle", "negate"]),
        ("IA_Move", "D", []), ("IA_Move", "A", ["negate"]), ("IA_Move", "Gamepad_Left2D", []),
        ("IA_Look", "Mouse2D", ["negate_y"]), ("IA_Look", "Gamepad_Right2D", ["negate_y"]),
        ("IA_Jump", "SpaceBar", []), ("IA_Jump", "Gamepad_FaceButton_Bottom", []),
        ("IA_Sprint", "LeftShift", []), ("IA_Sprint", "Gamepad_LeftThumbstick", []),
        ("IA_Aim", "RightMouseButton", []), ("IA_Aim", "Gamepad_LeftTrigger", []),
        ("IA_Fire", "LeftMouseButton", []), ("IA_Fire", "Gamepad_RightTrigger", []),
        ("IA_Reload", "R", []), ("IA_Reload", "Gamepad_FaceButton_Left", []),
        ("IA_SwitchWeapon", "Q", []), ("IA_SwitchWeapon", "Gamepad_FaceButton_Top", []),
        ("IA_Interact", "F", []), ("IA_Interact", "Gamepad_FaceButton_Right", []),
    ],
    "IMC_Vehicle": [
        ("IA_Throttle", "W", []), ("IA_Throttle", "Gamepad_RightTriggerAxis", []),
        ("IA_Brake", "S", []), ("IA_Brake", "Gamepad_LeftTriggerAxis", []),
        ("IA_Steer", "D", []), ("IA_Steer", "A", ["negate"]), ("IA_Steer", "Gamepad_LeftX", []),
        ("IA_Handbrake", "SpaceBar", []), ("IA_Handbrake", "Gamepad_FaceButton_Bottom", []),
        ("IA_VehicleLook", "Mouse2D", ["negate_y"]), ("IA_VehicleLook", "Gamepad_Right2D", ["negate_y"]),
        ("IA_ExitVehicle", "F", []), ("IA_ExitVehicle", "Gamepad_FaceButton_Right", []),
    ],
    "IMC_Global": [
        ("IA_Map", "M", []), ("IA_Map", "Gamepad_Special_Left", []),
    ],
}


def make_modifier(kind, outer):
    if kind == "swizzle":
        return unreal.new_object(unreal.InputModifierSwizzleAxis, outer=outer)
    mod = unreal.new_object(unreal.InputModifierNegate, outer=outer)
    if kind == "negate_y":
        set_first(mod, ["x", "b_x", "bX"], False)
        set_first(mod, ["z", "b_z", "bZ"], False)
    return mod


def setup_input():
    folder_actions = f"{ROOT}/Input/Actions"
    folder_contexts = f"{ROOT}/Input/Contexts"
    actions = {}
    ia_factory = make_factory("InputAction_Factory")
    for name, value_type in ACTIONS.items():
        ia, created = create_asset(name, folder_actions, unreal.InputAction, ia_factory)
        if ia is None:
            continue
        if created:
            set_props(ia, name, {"value_type": getattr(unreal.InputActionValueType, VALUE_TYPES[value_type])})
            if name == "IA_Map":
                set_first(ia, ["trigger_when_paused", "b_trigger_when_paused", "bTriggerWhenPaused"], True)
            EAL.save_asset(f"{folder_actions}/{name}", only_if_is_dirty=False)
        actions[name] = ia

    imc_factory = make_factory("InputMappingContext_Factory")
    contexts = {}
    for name, rows in CONTEXTS.items():
        imc, created = create_asset(name, folder_contexts, unreal.InputMappingContext, imc_factory)
        if imc is None:
            continue
        contexts[name] = imc
        if not created:
            continue
        mappings = []
        for action_name, key_name, modifiers in rows:
            if action_name not in actions:
                continue
            m = unreal.EnhancedActionKeyMapping()
            m.set_editor_property("action", actions[action_name])
            m.set_editor_property("key", key(key_name))
            if modifiers:
                m.set_editor_property("modifiers", [make_modifier(k, imc) for k in modifiers])
            mappings.append(m)
        if not set_first(imc, ["mappings"], mappings):
            # newer engine layout: mappings live in a struct
            try:
                data = imc.get_editor_property("default_key_mappings")
                data.set_editor_property("mappings", mappings)
                imc.set_editor_property("default_key_mappings", data)
            except Exception as exc:
                error(f"{name}: could not write key mappings ({exc}) - add them by hand, see Docs/EditorSetup.md section 1")
        EAL.save_asset(f"{folder_contexts}/{name}", only_if_is_dirty=False)
        info(f"{name}: {len(mappings)} key mappings")
    return actions, contexts


# ------------------------------------------------------------------------------------------------ data
CRIMES = {  # name: (heat, requires witness, minimum stars) - see Docs/GDD.md
    "DA_Crime_Shooting": (10.0, True, 0),
    "DA_Crime_CarJack": (20.0, True, 0),
    "DA_Crime_Murder": (40.0, True, 0),
    "DA_Crime_CopKill": (100.0, False, 2),
}


def setup_data():
    folder = f"{ROOT}/Wanted"
    crimes = {}
    crime_class = native("DTCrimeData")
    if crime_class:
        for name, (heat, witness, stars) in CRIMES.items():
            factory = make_factory("DataAssetFactory", data_asset_class=crime_class)
            asset, created = create_asset(name, folder, crime_class, factory)
            if asset is None:
                continue
            if created:
                set_props(asset, name, {"heat": heat, "minimum_stars": stars})
                set_first(asset, ["requires_witness", "b_requires_witness", "bRequiresWitness"], witness)
                EAL.save_asset(f"{folder}/{name}", only_if_is_dirty=False)
            crimes[name] = asset

    wanted = None
    wanted_class = native("DTWantedConfig")
    if wanted_class:
        factory = make_factory("DataAssetFactory", data_asset_class=wanted_class)
        wanted, created = create_asset("DA_WantedConfig", folder, wanted_class, factory)
        if created:
            EAL.save_asset(f"{folder}/DA_WantedConfig", only_if_is_dirty=False)
    return crimes, wanted


def import_provinces():
    folder = f"{ROOT}/Data/Provinces"
    path = f"{folder}/DT_Provinces"
    json_file = os.path.join(unreal.Paths.project_content_dir(), "_Downtown", "Data", "Provinces", "DT_Provinces.json")
    json_file = os.path.abspath(json_file)
    if not os.path.isfile(json_file):
        error(f"{json_file} not found - git pull, or run Tools/GeoPipeline/build_provinces.py")
        return None
    if EAL.does_asset_exist(path) and not (REIMPORT_PROVINCES or FORCE):
        _report["skipped"].append(path)
        return EAL.load_asset(path)

    row_struct = getattr(unreal, "DTProvinceRow", None)
    if row_struct is None:
        error("struct DTProvinceRow not found - build the Downtown module first")
        return None
    struct = row_struct.static_struct()

    # The CSV importer rejects .json in UE 5.5 ("Unknown extension 'json'"), so create the DataTable
    # directly and fill it with DataTableFunctionLibrary.fill_data_table_from_json_file.
    existed = EAL.does_asset_exist(path)
    if existed and FORCE:
        EAL.delete_asset(path)
        existed = False
    if not existed:
        factory = make_factory("DataTableFactory", struct=struct)
        created_table, _ = create_asset("DT_Provinces", folder, unreal.DataTable, factory)
        if created_table is None:
            return None
    table_asset = EAL.load_asset(path)
    try:
        ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_file(table_asset, json_file, struct)
    except Exception as exc:
        error(f"DT_Provinces: filling from JSON failed ({exc})")
        return None
    if not ok:
        error(f"DT_Provinces: Unreal could not read {json_file} - see the LogDataTable lines above")
        return None
    EAL.save_asset(path, only_if_is_dirty=False)

    table = EAL.load_asset(path)
    if table is None:
        error("DT_Provinces could not be loaded after filling it")
        return None
    try:
        rows = unreal.DataTableFunctionLibrary.get_data_table_row_names(table)
        info(f"DT_Provinces: {len(rows)} rows imported")
        if len(rows) != 77:
            warn(f"DT_Provinces has {len(rows)} rows (expected 77)")
    except Exception:
        pass
    if existed:
        _report["updated"].append(path)
    return table


def find_thai_font():
    folder = f"{ROOT}/UI/Shared/Fonts"
    if not EAL.does_directory_exist(folder):
        return None
    for asset_path in EAL.list_assets(folder, recursive=True, include_folder=False):
        asset = EAL.load_asset(asset_path)
        if isinstance(asset, unreal.Font):
            return asset
    return None


def try_mannequin(cdo):
    """Uses the UE5 mannequin if the Third Person content pack is in the project (optional)."""
    mesh_path = next((p for p in ("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple",
                                  "/Game/Characters/Mannequins/Meshes/SKM_Manny") if EAL.does_asset_exist(p)), None)
    if mesh_path is None:
        warn("no UE5 mannequin found - add it with Content Browser > Add > Add Feature or Content Pack > Third Person, "
             "then re-run this script (or set the Mesh on BP_PlayerCharacter by hand)")
        return
    try:
        mesh_comp = cdo.get_editor_property("mesh")
        mesh_comp.set_editor_property("skeletal_mesh_asset", EAL.load_asset(mesh_path))
        mesh_comp.set_editor_property("relative_location", unreal.Vector(0.0, 0.0, -90.0))
        mesh_comp.set_editor_property("relative_rotation", unreal.Rotator(0.0, 0.0, -90.0))
        # UE 5.5 Third Person pack: Animations/ABP_Manny (older packs: Anims/Unarmed/ABP_Unarmed)
        anim_path = next((p for p in ("/Game/Characters/Mannequins/Animations/ABP_Manny",
                                      "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed") if EAL.does_asset_exist(p)), None)
        if anim_path:
            mesh_comp.set_editor_property("anim_class", EAL.load_blueprint_class(anim_path))
        else:
            warn("mannequin animation blueprint not found - the character will T-pose")
        info(f"BP_PlayerCharacter mesh = {mesh_path} (check it in the blueprint viewport)")
    except Exception as exc:
        warn(f"could not assign the mannequin automatically ({exc}) - set it in BP_PlayerCharacter > Mesh")


# ------------------------------------------------------------------------------------------------ main
def main():
    info("===== Downtown editor setup (UE 5.5) =====")
    if native("DTGameMode") is None:
        info("aborted: the Downtown C++ module is not loaded")
        return

    actions, contexts = setup_input()
    crimes, wanted = setup_data()
    table = import_provinces()

    # UI
    hud_widget = widget_blueprint("WBP_HUD", f"{ROOT}/UI/HUD", native("DTHUDWidget"))
    world_map = widget_blueprint("WBP_WorldMap", f"{ROOT}/UI", native("DTWorldMapWidget"))
    hud = blueprint("BP_HUD", f"{ROOT}/Core", native("DTHUD"))
    if hud and hud_widget:
        configure_blueprint(f"{ROOT}/Core/BP_HUD", {"hud_widget_class": generated_class(f"{ROOT}/UI/HUD/WBP_HUD")})
    if hud_widget:
        banner_font = find_thai_font()
        if banner_font:
            font_info = unreal.SlateFontInfo()
            font_info.set_editor_property("font_object", banner_font)
            font_info.set_editor_property("size", 40)
            configure_blueprint(f"{ROOT}/UI/HUD/WBP_HUD", {"banner_font": font_info})
            info(f"WBP_HUD province banner font = {banner_font.get_name()}")
    if world_map:
        font = find_thai_font()
        props = {}
        if font:
            font_info = unreal.SlateFontInfo()
            font_info.set_editor_property("font_object", font)
            font_info.set_editor_property("size", 12)
            props["label_font"] = font_info
            info(f"WBP_WorldMap label font = {font.get_name()}")
        else:
            warn("no font in /Game/_Downtown/UI/Shared/Fonts - import Noto Sans Thai or Sarabun there and re-run "
                 "(map names use English until then)")
        configure_blueprint(f"{ROOT}/UI/WBP_WorldMap", props)
        if not font:
            cdo = unreal.get_default_object(generated_class(f"{ROOT}/UI/WBP_WorldMap"))
            set_first(cdo, ["thai_names", "b_thai_names", "bThaiNames"], False)
            EAL.save_asset(f"{ROOT}/UI/WBP_WorldMap", only_if_is_dirty=False)

    # Player character
    char_folder = f"{ROOT}/Characters/Player"
    character = blueprint("BP_PlayerCharacter", char_folder, native("DTPlayerCharacter"))
    if character:
        configure_blueprint(f"{char_folder}/BP_PlayerCharacter", {
            "move_action": actions.get("IA_Move"), "look_action": actions.get("IA_Look"),
            "jump_action": actions.get("IA_Jump"), "sprint_action": actions.get("IA_Sprint"),
            "aim_action": actions.get("IA_Aim"), "fire_action": actions.get("IA_Fire"),
            "reload_action": actions.get("IA_Reload"), "switch_weapon_action": actions.get("IA_SwitchWeapon"),
            "interact_action": actions.get("IA_Interact"), "shooting_crime": crimes.get("DA_Crime_Shooting"),
        })
        cdo = unreal.get_default_object(generated_class(f"{char_folder}/BP_PlayerCharacter"))
        try_mannequin(cdo)
        EAL.save_asset(f"{char_folder}/BP_PlayerCharacter", only_if_is_dirty=False)

    # Player controller
    controller = blueprint("BP_PlayerController", f"{ROOT}/Core", native("DTPlayerController"))
    if controller:
        configure_blueprint(f"{ROOT}/Core/BP_PlayerController", {
            "on_foot_context": contexts.get("IMC_OnFoot"), "vehicle_context": contexts.get("IMC_Vehicle"),
            "global_context": contexts.get("IMC_Global"), "map_action": actions.get("IA_Map"),
            "world_map_class": generated_class(f"{ROOT}/UI/WBP_WorldMap") if world_map else None,
        })

    # Game mode
    game_mode = blueprint("BP_GameMode", f"{ROOT}/Core", native("DTGameMode"))
    if game_mode:
        configure_blueprint(f"{ROOT}/Core/BP_GameMode", {
            "default_pawn_class": generated_class(f"{char_folder}/BP_PlayerCharacter") if character else None,
            "player_controller_class": generated_class(f"{ROOT}/Core/BP_PlayerController") if controller else None,
            "hud_class": generated_class(f"{ROOT}/Core/BP_HUD") if hud else None,
            "province_table": table,
            "wanted_config": wanted,
        })

    # ------------------------------------------------------------------ summary
    info("===== summary =====")
    info(f"created {len(_report['created'])}, configured {len(_report['updated'])}, "
         f"kept existing {len(_report['skipped'])}, warnings {len(_report['warnings'])}, errors {len(_report['errors'])}")
    for path in _report["created"]:
        info(f"  + {path}")
    for msg in _report["warnings"]:
        unreal.log_warning(f"[DowntownSetup]   ! {msg}")
    for msg in _report["errors"]:
        unreal.log_error(f"[DowntownSetup]   x {msg}")
    info("Next: open a level (World Settings > GameMode Override = BP_GameMode, or leave it empty: "
         "the project default is BP_GameMode), press Play, press M for the map.")


main()
