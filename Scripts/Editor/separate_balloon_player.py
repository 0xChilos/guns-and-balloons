"""Separate the player from BP_Balloon.

Replaces BP_Balloon's PlayerCamera ChildActorComponent (which spawned BP_BalloonPlayer inside the balloon)
with a PlayerSeat SceneComponent at the same place, tagged "PlayerSeat". The player is now its own actor:
AFirstPersonCameraGameMode spawns BP_BalloonPlayer on the seat and the pawn attaches itself to the balloon
(AFirstPersonCameraPawn::AttachToBalloon). See docs/tech/player-architecture.md.

Safe to rerun: does nothing if PlayerSeat already exists and PlayerCamera is gone.
Writes Saved/SeparateBalloonPlayer.json.
"""
import json
import os

import unreal

BP_PATH = "/Game/Assets/Balloon/BP_Balloon"
SEAT_NAME = "PlayerSeat"
SEAT_TAG = "PlayerSeat"
OLD_NAME = "PlayerCamera"
PARENT_NAME = "BalloonCollision"
DEFAULT_SEAT = unreal.Vector(30.0, 0.0, 160.0)

L = unreal.SubobjectDataBlueprintFunctionLibrary
report = {"steps": [], "errors": []}


def find_handles(bp):
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    found = {"root": None}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        data = L.get_data(h)
        obj = L.get_object_for_blueprint(data, bp)
        if obj is None:
            continue
        name = obj.get_name().replace("_GEN_VARIABLE", "")
        if found["root"] is None and L.is_actor(data):
            found["root"] = h
        found[name] = (h, obj)
    return sub, found


def main():
    if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
        report["errors"].append("Play In Editor is running; stop it first")
        return
    dirty = [p.get_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()]
    if dirty:
        report["errors"].append("unsaved packages, save or discard them first: %s" % dirty)
        return
    bp = unreal.load_asset(BP_PATH)
    sub, found = find_handles(bp)

    seat_location = DEFAULT_SEAT
    if OLD_NAME in found:
        seat_location = found[OLD_NAME][1].get_editor_property("relative_location")
    report["seat_location"] = [seat_location.x, seat_location.y, seat_location.z]

    if SEAT_NAME not in found:
        if PARENT_NAME not in found:
            report["errors"].append("no %s component to put the seat under" % PARENT_NAME)
            return
        params = unreal.AddNewSubobjectParams(parent_handle=found[PARENT_NAME][0], new_class=unreal.SceneComponent,
                                              blueprint_context=bp)
        new_handle, fail = sub.add_new_subobject(params)
        if not L.is_handle_valid(new_handle):
            report["errors"].append("add PlayerSeat failed: %s" % fail)
            return
        sub.rename_subobject(new_handle, unreal.Text(SEAT_NAME))
        seat = L.get_object_for_blueprint(L.get_data(new_handle), bp)
        seat.set_editor_property("relative_location", seat_location)
        seat.set_editor_property("component_tags", [unreal.Name(SEAT_TAG)])
        report["steps"].append("added %s under %s at %s" % (seat.get_name(), PARENT_NAME, report["seat_location"]))
    else:
        seat = found[SEAT_NAME][1]
        tags = list(seat.get_editor_property("component_tags"))
        if unreal.Name(SEAT_TAG) not in tags:
            seat.set_editor_property("component_tags", tags + [unreal.Name(SEAT_TAG)])
            report["steps"].append("tagged existing PlayerSeat")

    if OLD_NAME in found:
        removed = sub.delete_subobject(found["root"], found[OLD_NAME][0], bp)
        report["steps"].append("deleted %s: %s" % (OLD_NAME, removed))

    if report["steps"]:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        saved = unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
        report["steps"].append("compiled, saved=%s" % saved)

    # Verify.
    _, after = find_handles(bp)
    report["after"] = {
        "has_player_camera": OLD_NAME in after,
        "has_seat": SEAT_NAME in after,
        "seat_tags": [str(t) for t in after[SEAT_NAME][1].get_editor_property("component_tags")] if SEAT_NAME in after else None,
        "seat_location": str(after[SEAT_NAME][1].get_editor_property("relative_location")) if SEAT_NAME in after else None,
        "seat_parent": None,
    }
    if SEAT_NAME in after:
        ph = L.get_parent_handle(L.get_data(after[SEAT_NAME][0]))
        if L.is_handle_valid(ph):
            report["after"]["seat_parent"] = L.get_object_for_blueprint(L.get_data(ph), bp).get_name()


try:
    main()
except Exception as e:  # report instead of leaving a half-written log
    report["errors"].append(repr(e))
out = os.path.join(unreal.Paths.project_saved_dir(), "SeparateBalloonPlayer.json")
with open(out, "w") as f:
    json.dump(report, f, indent=1)
print("separate_balloon_player: %s" % json.dumps(report))
