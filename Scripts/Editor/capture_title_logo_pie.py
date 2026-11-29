"""Screenshot of the main menu with its title logo, from Play In Editor (docs/tech/title-logo.md).

Plays the open MainMenu map in the editor's viewport, waits until the logo's reveal is over, takes a
screenshot with the UI (Saved/Screenshots/WindowsEditor/ScreenShot*.png), logs the logo's placement,
and stops Play. Run in the editor (not in Play), with MainMenu open: py "<this file>" [seconds] [mouse_x mouse_y]
(mouse position as fractions of the viewport; it moves the mouse during Play).
"""
import sys
import time
import traceback
import unreal

DELAY = float(sys.argv[1]) if len(sys.argv) > 1 else 4.0
# Optional mouse position (fractions of the viewport), e.g. over the logo to check the cursor is on top.
MOUSE = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else None
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

world = editor.get_editor_world()
if editor.get_game_world():
    raise RuntimeError('TITLE_LOGO_PIE: Play is already running; not starting another session')
if not world or not world.get_path_name().startswith('/Game/Scenes/MainMenu.'):
    raise RuntimeError('TITLE_LOGO_PIE: open MainMenu first (open map: %s)' % (world.get_path_name() if world else None))

state = {'started': None, 'shot': None, 'pie_seen': False}
wall = time.monotonic()


def finish(reason):
    unreal.unregister_slate_post_tick_callback(handle)
    if editor.get_game_world():
        levels.editor_request_end_play()
    unreal.log('TITLE_LOGO_PIE done: %s' % reason)


def tick(_dt):
    try:
        game = editor.get_game_world()
        now = time.monotonic()
        if not game:
            # PIE ended (by the user, or never started): stop, never leave a callback behind.
            if state['pie_seen'] or now - wall > 20:
                finish('play ended' if state['pie_seen'] else 'play did not start')
            return
        if not game.get_path_name().endswith('MainMenu'):
            finish('another map is playing: %s' % game.get_path_name())
            return
        state['pie_seen'] = True
        if state['started'] is None:
            state['started'] = now
        age = now - state['started']
        if MOUSE and state['shot'] is None and age >= DELAY - 1.0:
            pc = unreal.GameplayStatics.get_player_controller(game, 0)
            w, h = pc.get_viewport_size()
            pc.set_mouse_location(int(MOUSE[0] * w), int(MOUSE[1] * h))
        if state['shot'] is None and age >= DELAY:
            unreal.SystemLibrary.execute_console_command(game, 'shot showui')
            state['shot'] = now
        elif state['shot'] is not None and now - state['shot'] >= 1.5:
            finish('screenshot taken')
    except Exception:
        unreal.log_error('TITLE_LOGO_PIE failed: ' + traceback.format_exc())
        finish('error')


handle = unreal.register_slate_post_tick_callback(tick)
levels.editor_request_begin_play()
