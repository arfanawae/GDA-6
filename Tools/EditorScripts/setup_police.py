"""
setup_police.py - weapons, police and the wanted system test setup (Unreal Engine 5.5).

BEFORE RUNNING: setup_downtown.py, setup_test_bangkok.py and setup_vehicles.py have run
(the Third Person and Vehicle packs are in the project).

HOW TO RUN: Tools > Execute Python Script...  -> pick this file

WHAT IT DOES (safe to run again)
    - Player animation: BP_PlayerCharacter uses ABP_Manny (UE 5.5 moved it; it was T-posing)
    - DA_Weapon_Pistol + BP_Weapon_Pistol; the player and police carry it (hand_r socket)
    - BP_PoliceOfficer (Quinn mesh + ABP_Quinn, pistol, killing one = DA_Crime_CopKill)
    - BP_Vehicle_Police (child of BP_Vehicle_Sedan, AI = DTPoliceVehicleAIController)
    - DA_WantedConfig gets the police officer + vehicle classes
    - L_Test_Bangkok: a 1 x 1 km NavMeshBoundsVolume around the PlayerStart so officers can walk
Then press Play and test with the console: dt.Wanted.Set 2  /  dt.Wanted.Info  /  dt.Wanted.Set 0
Output Log: search "Police".
"""
import unreal

ROOT = "/Game/_Downtown"
LEVEL = f"{ROOT}/Maps/L_Test_Bangkok"
ANIM_CANDIDATES = {
    "Manny": ["/Game/Characters/Mannequins/Animations/ABP_Manny", "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"],
    "Quinn": ["/Game/Characters/Mannequins/Animations/ABP_Quinn", "/Game/Characters/Mannequins/Animations/ABP_Manny"],
}
MESHES = {
    "Manny": ["/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple", "/Game/Characters/Mannequins/Meshes/SKM_Manny"],
    "Quinn": ["/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple", "/Game/Characters/Mannequins/Meshes/SKM_Quinn"],
}
HAND_SOCKET = "hand_r"
NAV_SIZE_CM = 100000.0   # 1 km square
NAV_HEIGHT_CM = 10000.0

EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
_errors, _warnings = [], []


def info(msg):
    unreal.log(f"[Police] {msg}")


def warn(msg):
    _warnings.append(msg)
    unreal.log_warning(f"[Police] {msg}")


def error(msg):
    _errors.append(msg)
    unreal.log_error(f"[Police] {msg}")


def ref_name(value):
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


def set_and_check(obj, label, props):
    for key, value in props.items():
        if value is None:
            error(f"{label}.{key}: the asset it should point to is missing - left unset")
            continue
        try:
            obj.set_editor_property(key, value)
        except Exception as exc:
            error(f"{label}.{key}: {exc}")
            continue
        if not isinstance(value, (bool, int, float, str, list)):
            try:
                got = obj.get_editor_property(key)
                if ref_name(got) != ref_name(value):
                    error(f"{label}.{key} did not stick (wanted {ref_name(value)}, got {ref_name(got)})")
            except Exception:
                pass


def first_existing(paths):
    return next((p for p in paths if EAL.does_asset_exist(p)), None)


def load(path):
    return EAL.load_asset(path) if path and EAL.does_asset_exist(path) else None


def bp_class(path):
    try:
        return EAL.load_blueprint_class(path) if path and EAL.does_asset_exist(path) else None
    except Exception:
        return None


def create_asset(name, folder, asset_class, factory):
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path), False
    EAL.make_directory(folder)
    asset = ASSET_TOOLS.create_asset(name, folder, asset_class, factory)
    if asset is None:
        error(f"cannot create {path}")
    else:
        info(f"created {path}")
    return asset, True


def factory(name, **props):
    f = getattr(unreal, name)()
    for k, v in props.items():
        f.set_editor_property(k, v)
    return f


def blueprint(name, folder, parent_class):
    if parent_class is None:
        return None
    bp, _ = create_asset(name, folder, unreal.Blueprint, factory("BlueprintFactory", parent_class=parent_class))
    lib = getattr(unreal, "BlueprintEditorLibrary", None)
    if bp is not None and lib is not None:
        try:
            lib.compile_blueprint(bp)
        except Exception as exc:
            warn(f"compile {name}: {exc}")
    return bp_class(f"{folder}/{name}")


def setup_character_mesh(cdo, label, body):
    mesh_path = first_existing(MESHES[body])
    anim_path = first_existing(ANIM_CANDIDATES[body])
    if mesh_path is None or anim_path is None:
        warn(f"{label}: mannequin mesh/animation not found - add the Third Person content pack")
        return
    try:
        mesh = cdo.get_editor_property("mesh")
        mesh.set_editor_property("skeletal_mesh_asset", load(mesh_path))
        mesh.set_editor_property("anim_class", EAL.load_blueprint_class(anim_path))
        mesh.set_editor_property("relative_location", unreal.Vector(0.0, 0.0, -90.0))
        mesh.set_editor_property("relative_rotation", unreal.Rotator(0.0, 0.0, -90.0))
        info(f"{label}: mesh {mesh_path.split('/')[-1]}, animation {anim_path.split('/')[-1]}")
    except Exception as exc:
        error(f"{label}: could not set mesh/animation ({exc})")


def give_weapon(cdo, label, weapon_cls):
    try:
        weapons = cdo.get_editor_property("weapon_component")
        weapons.set_editor_property("starting_weapons", [weapon_cls])
        weapons.set_editor_property("hand_socket_name", HAND_SOCKET)
        info(f"{label}: carries BP_Weapon_Pistol in {HAND_SOCKET}")
    except Exception as exc:
        error(f"{label}: could not give the pistol ({exc})")


def save(path):
    EAL.save_asset(path, only_if_is_dirty=False)


def setup_weapon():
    folder = f"{ROOT}/Weapons"
    data_cls = unreal.DTWeaponData
    data, created = create_asset("DA_Weapon_Pistol", folder, data_cls, factory("DataAssetFactory", data_asset_class=data_cls))
    if data is None:
        return None
    if created:
        set_and_check(data, "DA_Weapon_Pistol", {
            "damage": 25.0, "fire_rate": 300.0, "automatic": False, "magazine_size": 12,
            "starting_reserve_ammo": 120, "reload_time": 1.5, "range": 10000.0, "noise_range": 3000.0,
        })
        save(f"{folder}/DA_Weapon_Pistol")
    weapon_cls = blueprint("BP_Weapon_Pistol", folder, unreal.DTWeaponBase)
    if weapon_cls is None:
        return None
    set_and_check(unreal.get_default_object(weapon_cls), "BP_Weapon_Pistol", {"weapon_data": data})
    save(f"{folder}/BP_Weapon_Pistol")
    return weapon_cls


def setup_player(weapon_cls):
    path = f"{ROOT}/Characters/Player/BP_PlayerCharacter"
    cls = bp_class(path)
    if cls is None:
        error("BP_PlayerCharacter not found - run setup_downtown.py first")
        return
    cdo = unreal.get_default_object(cls)
    setup_character_mesh(cdo, "BP_PlayerCharacter", "Manny")
    if weapon_cls:
        give_weapon(cdo, "BP_PlayerCharacter", weapon_cls)
    save(path)


def setup_police_officer(weapon_cls):
    folder = f"{ROOT}/Characters/Police"
    cls = blueprint("BP_PoliceOfficer", folder, unreal.DTPoliceCharacter)
    if cls is None:
        return None
    cdo = unreal.get_default_object(cls)
    setup_character_mesh(cdo, "BP_PoliceOfficer", "Quinn")
    if weapon_cls:
        give_weapon(cdo, "BP_PoliceOfficer", weapon_cls)
    set_and_check(cdo, "BP_PoliceOfficer", {"death_crime": load(f"{ROOT}/Wanted/DA_Crime_CopKill")})
    save(f"{folder}/BP_PoliceOfficer")
    return cls


def setup_police_vehicle():
    sedan = bp_class(f"{ROOT}/Vehicles/Sedan/BP_Vehicle_Sedan")
    if sedan is None:
        error("BP_Vehicle_Sedan not found - run setup_vehicles.py first")
        return None
    folder = f"{ROOT}/Vehicles/Police"
    cls = blueprint("BP_Vehicle_Police", folder, sedan)
    if cls is None:
        return None
    set_and_check(unreal.get_default_object(cls), "BP_Vehicle_Police",
                  {"ai_controller_class": unreal.DTPoliceVehicleAIController.static_class()})
    save(f"{folder}/BP_Vehicle_Police")
    return cls


def setup_wanted(officer_cls, vehicle_cls):
    path = f"{ROOT}/Wanted/DA_WantedConfig"
    config = load(path)
    if config is None:
        error("DA_WantedConfig not found - run setup_downtown.py first")
        return
    set_and_check(config, "DA_WantedConfig", {"police_officer_class": officer_cls, "police_vehicle_class": vehicle_cls})
    save(path)
    info("DA_WantedConfig: police officer + police car classes set")


def setup_navmesh():
    if not EAL.does_asset_exist(LEVEL):
        warn(f"{LEVEL} not found - run setup_test_bangkok.py; officers need a NavMesh to walk")
        return
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_editor.load_level(LEVEL)
    start = next((a for a in actors.get_all_level_actors() if isinstance(a, unreal.PlayerStart)), None)
    if start is None:
        warn("no PlayerStart - NavMesh not placed")
        return
    center = start.get_actor_location()
    location = unreal.Vector(center.x, center.y, 0.0)
    nav = next((a for a in actors.get_all_level_actors() if a.get_actor_label() == "Nav_TestArea"), None)
    if nav is None:
        nav = actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, location)
        if nav is None:
            error("could not place a NavMeshBoundsVolume")
            return
        nav.set_actor_label("Nav_TestArea")
    nav.set_actor_location(location, False, False)
    # the default volume brush is 200 cm wide
    nav.set_actor_scale3d(unreal.Vector(NAV_SIZE_CM / 200.0, NAV_SIZE_CM / 200.0, NAV_HEIGHT_CM / 200.0))
    level_editor.save_current_level()
    info("NavMesh volume: 1 x 1 km around the PlayerStart (press P in the viewport to see the green NavMesh)")


def main():
    info("===== Downtown police + weapons setup (UE 5.5) =====")
    if getattr(unreal, "DTPoliceCharacter", None) is None:
        error("C++ classes not found - build the Downtown module first")
        return
    weapon_cls = setup_weapon()
    setup_player(weapon_cls)
    officer_cls = setup_police_officer(weapon_cls)
    vehicle_cls = setup_police_vehicle()
    if officer_cls and vehicle_cls:
        setup_wanted(officer_cls, vehicle_cls)
    setup_navmesh()

    info(f"===== done: {len(_errors)} errors, {len(_warnings)} warnings =====")
    for msg in _errors:
        unreal.log_error(f"[Police]   x {msg}")
    info("Play, then console: dt.Wanted.Set 2 (police come), dt.Wanted.Info, dt.Wanted.Set 0. Left mouse = shoot.")


main()
