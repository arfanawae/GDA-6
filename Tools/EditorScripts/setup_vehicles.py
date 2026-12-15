"""
setup_vehicles.py - drivable car + AI traffic for the Downtown project (Unreal Engine 5.5).

BEFORE RUNNING
    1. setup_downtown.py has run (input actions, BP_GameMode, ...)
    2. Content Drawer > + Add > Add Feature or Content Pack > Blueprint > Vehicle > Add to Project
       (gives the SportsCar mesh, wheels and tuned Chaos physics this script reuses)

HOW TO RUN
    Tools > Execute Python Script...  -> pick this file

WHAT IT DOES (safe to run again)
    - DA_Vehicle_Sedan, BP_Vehicle_Sedan (parent DTVehicleBase) under /Game/_Downtown/Vehicles/Sedan:
      SportsCar mesh, wheel animation, wheels and engine/gearbox/steering copied from the template,
      our vehicle input (W/S/A/D, Space handbrake, F exit), right-hand drive seat (Thailand),
      AI controller = DTTrafficAIController, carjacking reported to the wanted system
    - DA_PopulationConfig (AI traffic: BP_Vehicle_Sedan) and BP_GameMode.PopulationConfig
    - two parked cars next to the PlayerStart in L_Test_Bangkok (if that level exists)
Output Log: search "Vehicles".
"""
import unreal

ROOT = "/Game/_Downtown"
FOLDER = f"{ROOT}/Vehicles/Sedan"
LEVEL = f"{ROOT}/Maps/L_Test_Bangkok"
MAX_TRAFFIC = 12

# Right-hand drive: the driver sits on the right (+Y in Unreal, X = forward).
SEAT_LOCATION = unreal.Vector(-10.0, 38.0, 45.0)
DOOR_OFFSET = unreal.Vector(0.0, 95.0, -20.0)     # where the character stands to open the door
EXIT_OFFSET = unreal.Vector(0.0, 130.0, 40.0)     # where the character is placed when getting out

MOVEMENT_PROPS = [
    "wheel_setups", "engine_setup", "differential_setup", "transmission_setup", "steering_setup",
    "mass", "chassis_height", "chassis_width", "drag_coefficient", "downforce_coefficient",
    "enable_center_of_mass_override", "center_of_mass_override", "inertia_tensor_scale",
    "torque_control", "target_rotation_control", "stabilize_control", "reverse_as_brake",
    "throttle_input_rate", "brake_input_rate", "steering_input_rate", "handbrake_input_rate",
]

EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
_errors, _warnings = [], []


def info(msg):
    unreal.log(f"[Vehicles] {msg}")


def warn(msg):
    _warnings.append(msg)
    unreal.log_warning(f"[Vehicles] {msg}")


def error(msg):
    _errors.append(msg)
    unreal.log_error(f"[Vehicles] {msg}")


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
    """Sets properties, then reads object references back so silent failures become errors."""
    for key, value in props.items():
        if value is None:
            error(f"{label}.{key}: the asset it should point to is missing - left unset")
            continue
        try:
            obj.set_editor_property(key, value)
        except Exception as exc:
            error(f"{label}.{key}: {exc}")
            continue
        if not isinstance(value, (bool, int, float, str)):
            try:
                got = obj.get_editor_property(key)
                if ref_name(got) != ref_name(value) and not isinstance(value, (list, unreal.Vector)):
                    error(f"{label}.{key} did not stick (wanted {ref_name(value)}, got {ref_name(got)})")
            except Exception:
                pass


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


def load(path):
    return EAL.load_asset(path) if EAL.does_asset_exist(path) else None


def bp_class(path):
    try:
        return EAL.load_blueprint_class(path) if EAL.does_asset_exist(path) else None
    except Exception:
        return None


def find_template_pawn():
    """The Vehicle feature pack's SportsCar pawn blueprint (path differs between engine versions)."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    candidates = []
    for data in registry.get_assets_by_path("/Game", recursive=True):
        name = str(data.asset_name)
        package = str(data.package_name)
        if "_Downtown" in package:
            continue
        if "SportsCar" in name and "Pawn" in name:
            candidates.insert(0, package)
        elif "Vehicle" in package and name.endswith("_Pawn"):
            candidates.append(package)
    for package in candidates:
        cls = bp_class(package)
        if cls is not None:
            info(f"template vehicle: {package}")
            return cls
    return None


def copy_from_template(template_cdo, cdo):
    # Mesh + wheel animation blueprint
    try:
        src_mesh = template_cdo.get_editor_property("mesh")
        dst_mesh = cdo.get_editor_property("mesh")
        dst_mesh.set_editor_property("skeletal_mesh_asset", src_mesh.get_editor_property("skeletal_mesh_asset"))
        dst_mesh.set_editor_property("anim_class", src_mesh.get_editor_property("anim_class"))
        # collision profile + Simulate Physics (Chaos vehicles only move while simulating)
        dst_mesh.set_editor_property("body_instance", src_mesh.get_editor_property("body_instance"))
        info(f"mesh = {ref_name(src_mesh.get_editor_property('skeletal_mesh_asset'))}")
    except Exception as exc:
        error(f"could not copy the car mesh ({exc}) - set Mesh > Skeletal Mesh Asset on BP_Vehicle_Sedan by hand")

    # Chaos wheeled-vehicle physics (wheels, engine, gearbox, steering ...)
    try:
        src = template_cdo.get_editor_property("vehicle_movement_component")
        dst = cdo.get_editor_property("vehicle_movement_component")
    except Exception as exc:
        error(f"vehicle movement component not accessible ({exc})")
        return
    copied, skipped = 0, []
    for prop in MOVEMENT_PROPS:
        try:
            dst.set_editor_property(prop, src.get_editor_property(prop))
            copied += 1
        except Exception:
            skipped.append(prop)
    info(f"copied {copied} vehicle physics settings from the template" + (f" (not present: {', '.join(skipped)})" if skipped else ""))
    try:
        if len(dst.get_editor_property("wheel_setups")) == 0:
            error("BP_Vehicle_Sedan has no wheels - copy Wheel Setups from the template's Vehicle Movement Component by hand")
    except Exception:
        pass


def setup_vehicle(template_cls):
    data_cls = getattr(unreal, "DTVehicleData", None)
    vehicle_data, _ = create_asset("DA_Vehicle_Sedan", FOLDER, data_cls, factory("DataAssetFactory", data_asset_class=data_cls))
    if vehicle_data:
        EAL.save_asset(f"{FOLDER}/DA_Vehicle_Sedan", only_if_is_dirty=False)

    bp, _ = create_asset("BP_Vehicle_Sedan", FOLDER, unreal.Blueprint,
                         factory("BlueprintFactory", parent_class=unreal.DTVehicleBase))
    if bp is None:
        return None
    lib = getattr(unreal, "BlueprintEditorLibrary", None)
    if lib is not None:
        try:
            lib.compile_blueprint(bp)
        except Exception as exc:
            warn(f"compile: {exc}")
    cls = bp_class(f"{FOLDER}/BP_Vehicle_Sedan")
    cdo = unreal.get_default_object(cls)

    copy_from_template(unreal.get_default_object(template_cls), cdo)

    actions = f"{ROOT}/Input/Actions"
    set_and_check(cdo, "BP_Vehicle_Sedan", {
        "vehicle_data": vehicle_data,
        "car_jack_crime": load(f"{ROOT}/Wanted/DA_Crime_CarJack"),
        "throttle_action": load(f"{actions}/IA_Throttle"),
        "brake_action": load(f"{actions}/IA_Brake"),
        "steer_action": load(f"{actions}/IA_Steer"),
        "handbrake_action": load(f"{actions}/IA_Handbrake"),
        "look_action": load(f"{actions}/IA_VehicleLook"),
        "exit_action": load(f"{actions}/IA_ExitVehicle"),
        "ai_controller_class": unreal.DTTrafficAIController.static_class(),
    })

    try:
        seat = cdo.get_editor_property("driver_seat")
        seat.set_editor_property("relative_location", SEAT_LOCATION)
        seat.set_editor_property("door_offset", DOOR_OFFSET)
        seat.set_editor_property("exit_offset", EXIT_OFFSET)
        for name in ("left_side", "b_left_side", "bLeftSide"):
            try:
                seat.set_editor_property(name, False)
                break
            except Exception:
                continue
        info("driver seat on the right (right-hand drive)")
    except Exception as exc:
        warn(f"driver seat not adjusted ({exc}) - move DriverSeat in BP_Vehicle_Sedan to the driver position")

    EAL.save_asset(f"{FOLDER}/BP_Vehicle_Sedan", only_if_is_dirty=False)
    return cls


def setup_traffic(vehicle_cls):
    pop_cls = getattr(unreal, "DTPopulationConfig", None)
    config, _ = create_asset("DA_PopulationConfig", f"{ROOT}/Core", pop_cls, factory("DataAssetFactory", data_asset_class=pop_cls))
    if config is None:
        return
    set_and_check(config, "DA_PopulationConfig", {
        "traffic_vehicle_classes": [vehicle_cls],
        "max_vehicles": MAX_TRAFFIC,
        "max_pedestrians": 0,
    })
    EAL.save_asset(f"{ROOT}/Core/DA_PopulationConfig", only_if_is_dirty=False)

    gm_path = f"{ROOT}/Core/BP_GameMode"
    gm_cls = bp_class(gm_path)
    if gm_cls is None:
        error("BP_GameMode not found - run setup_downtown.py first")
        return
    set_and_check(unreal.get_default_object(gm_cls), "BP_GameMode", {"population_config": config})
    EAL.save_asset(gm_path, only_if_is_dirty=False)
    info(f"AI traffic: up to {MAX_TRAFFIC} cars on the imported lanes (50-150 m around the player)")


def fix_player_controller():
    """Driving needs IMC_Vehicle on the controller; on some machines setup_downtown.py left it empty."""
    path = f"{ROOT}/Core/BP_PlayerController"
    cls = bp_class(path)
    if cls is None:
        error("BP_PlayerController not found - run setup_downtown.py first")
        return
    contexts = f"{ROOT}/Input/Contexts"
    set_and_check(unreal.get_default_object(cls), "BP_PlayerController", {
        "on_foot_context": load(f"{contexts}/IMC_OnFoot"),
        "vehicle_context": load(f"{contexts}/IMC_Vehicle"),
        "global_context": load(f"{contexts}/IMC_Global"),
    })
    EAL.save_asset(path, only_if_is_dirty=False)
    info("BP_PlayerController input contexts checked (on foot / vehicle / global)")


def place_parked_cars(vehicle_cls):
    if not EAL.does_asset_exist(LEVEL):
        warn(f"{LEVEL} not found - run setup_test_bangkok.py, then this script again, to get parked cars")
        return
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_editor.load_level(LEVEL)

    start = next((a for a in actors.get_all_level_actors() if isinstance(a, unreal.PlayerStart)), None)
    if start is None:
        warn("no PlayerStart in the level - parked cars not placed")
        return
    base = start.get_actor_location()
    for i, offset_y in enumerate((-500.0, 500.0), start=1):
        label = f"ParkedCar_{i}"
        car = next((a for a in actors.get_all_level_actors() if a.get_actor_label() == label), None)
        location = unreal.Vector(base.x + 800.0, base.y + offset_y, 60.0)
        if car is None:
            car = actors.spawn_actor_from_class(vehicle_cls, location, unreal.Rotator(0.0, 0.0, 0.0))
            if car is None:
                error(f"could not spawn {label}")
                continue
            car.set_actor_label(label)
        car.set_actor_location(location, False, False)
    level_editor.save_current_level()
    info("2 parked cars placed 8 m in front of the PlayerStart (walk up, press F)")


def main():
    info("===== Downtown vehicles setup (UE 5.5) =====")
    if getattr(unreal, "DTVehicleBase", None) is None:
        error("C++ class DTVehicleBase not found - build the Downtown module first")
        return
    template = find_template_pawn()
    if template is None:
        error("Vehicle template not found. Content Drawer > + Add > Add Feature or Content Pack > Blueprint > "
              "Vehicle > Add to Project, then run this script again.")
        return
    vehicle_cls = setup_vehicle(template)
    if vehicle_cls is None:
        return
    setup_traffic(vehicle_cls)
    fix_player_controller()
    place_parked_cars(vehicle_cls)

    info(f"===== done: {len(_errors)} errors, {len(_warnings)} warnings =====")
    for msg in _errors:
        unreal.log_error(f"[Vehicles]   x {msg}")
    info("Play: walk to a parked car, press F to get in, W/S/A/D to drive, Space handbrake, F to get out.")


main()
