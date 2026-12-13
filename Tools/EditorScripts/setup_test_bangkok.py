"""
setup_test_bangkok.py - builds the first test scene: Bangkok + Nonthaburi + Pathum Thani (UE 5.5).

HOW TO RUN (after setup_downtown.py has run once):
    Tools > Execute Python Script...  -> pick this file

WHAT IT DOES (safe to run again - it reuses the level and re-imports):
    1. Creates (or opens) /Game/_Downtown/Maps/L_Test_Bangkok from the Basic level template (sun, sky, fog)
    2. Adds a flat 5.2 x 5.2 km ground slab (world-grid material, 1 m thick, top at Z = 0) under the test area
    3. Puts the PlayerStart in Nonthaburi town (the province capital)
    4. Places a DTGeoImporter (Roads_TestArea.json, zone test-area) and runs Import:
       roads + traffic lanes + province border signs from OpenStreetMap
    5. Saves the level

Bangkok is almost flat, so a flat ground is fine for this test (real terrain: Docs/ThailandMap.md section 11/12).
Output: Output Log, search "TestBangkok" (this script) and "LogDTGeo" (the importer report).
"""
import unreal

LEVEL = "/Game/_Downtown/Maps/L_Test_Bangkok"
TEMPLATE = "/Engine/Maps/Templates/Template_Default"

# Test-area bounds from Content/_Downtown/Data/Provinces/map_bounds.json (cm, X = north, Y = east)
AREA_MIN = (274714.0, -397901.0)
AREA_MAX = (709466.0, -25823.0)
GROUND_MARGIN_CM = 40000.0          # 400 m extra around the area
NONTHABURI_TOWN = (468918.0, -273270.0)

_problems = []


def info(msg):
    unreal.log(f"[TestBangkok] {msg}")


def warn(msg):
    _problems.append(msg)
    unreal.log_warning(f"[TestBangkok] {msg}")


LEVEL_EDITOR = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
EAL = unreal.EditorAssetLibrary


def open_or_create_level():
    if EAL.does_asset_exist(LEVEL):
        LEVEL_EDITOR.load_level(LEVEL)
        info(f"opened existing {LEVEL}")
        return True
    created = False
    try:
        created = LEVEL_EDITOR.new_level_from_template(LEVEL, TEMPLATE)
    except Exception as exc:
        warn(f"template level failed ({exc}), creating an empty level with lights instead")
    if not created:
        if not LEVEL_EDITOR.new_level(LEVEL):
            unreal.log_error(f"[TestBangkok] could not create {LEVEL}")
            return False
        add_basic_lighting()
    info(f"created {LEVEL}")
    return True


def add_basic_lighting():
    sun = ACTORS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 50000), unreal.Rotator(0, -45, 30))
    try:
        sun.light_component.set_editor_property("atmosphere_sun_light", True)
    except Exception:
        pass
    ACTORS.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    sky = ACTORS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000))
    try:
        sky.light_component.set_editor_property("real_time_capture", True)
    except Exception:
        pass
    ACTORS.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))


def find_actor(label):
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() == label:
            return actor
    return None


def setup_ground():
    min_x, min_y = AREA_MIN[0] - GROUND_MARGIN_CM, AREA_MIN[1] - GROUND_MARGIN_CM
    max_x, max_y = AREA_MAX[0] + GROUND_MARGIN_CM, AREA_MAX[1] + GROUND_MARGIN_CM
    size = max(max_x - min_x, max_y - min_y)
    center = unreal.Vector((min_x + max_x) / 2, (min_y + max_y) / 2, -50.0)  # 1 m slab, top surface at Z 0

    ground = find_actor("TestArea_Ground")
    if ground is None:
        cube = EAL.load_asset("/Engine/BasicShapes/Cube")
        ground = ACTORS.spawn_actor_from_object(cube, center)
        ground.set_actor_label("TestArea_Ground")
    ground.set_actor_location(center, False, False)
    ground.set_actor_scale3d(unreal.Vector(size / 100.0, size / 100.0, 1.0))
    material = EAL.load_asset("/Engine/EngineMaterials/WorldGridMaterial")
    if material:
        ground.static_mesh_component.set_material(0, material)
    info(f"ground {size / 100000:.2f} x {size / 100000:.2f} km centred at X={center.x:.0f} Y={center.y:.0f}")


def setup_player_start():
    start = None
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor, unreal.PlayerStart):
            start = actor
            break
    location = unreal.Vector(NONTHABURI_TOWN[0], NONTHABURI_TOWN[1], 200.0)
    if start is None:
        start = ACTORS.spawn_actor_from_class(unreal.PlayerStart, location)
    start.set_actor_location(location, False, False)
    info(f"PlayerStart in Nonthaburi town X={location.x:.0f} Y={location.y:.0f}")

    # The template floor sits at the world origin (Chon Buri) - move it out of the way of the test.
    floor = find_actor("Floor")
    if floor is not None:
        ACTORS.destroy_actor(floor)


def setup_importer():
    importer_class = getattr(unreal, "DTGeoImporter", None)
    if importer_class is None:
        unreal.log_error("[TestBangkok] DTGeoImporter class not found - build the Downtown module first")
        return
    importer = None
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor, importer_class):
            importer = actor
            break
    if importer is None:
        importer = ACTORS.spawn_actor_from_class(importer_class, unreal.Vector(NONTHABURI_TOWN[0], NONTHABURI_TOWN[1], 1000.0))
        importer.set_actor_label("GeoImporter_TestArea")
    for key, value in {"roads_file": "_Downtown/Data/Roads/Roads_TestArea.json", "zone_filter": "test-area"}.items():
        try:
            importer.set_editor_property(key, value)
        except Exception as exc:
            warn(f"importer.{key}: {exc}")
    info("running DTGeoImporter.Import (roads, traffic lanes, border signs) - this can take a minute ...")
    try:
        importer.call_method("Import")
    except Exception as exc:
        warn(f"Import failed to start ({exc}) - select GeoImporter_TestArea and press Import in the Details panel")


def main():
    info("===== test scene: Bangkok / Nonthaburi / Pathum Thani =====")
    if not open_or_create_level():
        return
    setup_ground()
    setup_player_start()
    setup_importer()
    LEVEL_EDITOR.save_current_level()
    info(f"saved {LEVEL}")
    if _problems:
        for msg in _problems:
            unreal.log_warning(f"[TestBangkok]   ! {msg}")
    info("Done. Check the LogDTGeo summary (road pieces, lanes, signs, 'Ground trace N/N'), then press Play.")


main()
