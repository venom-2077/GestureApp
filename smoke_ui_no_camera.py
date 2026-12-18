"""Headless development smoke test. Requires Tk + X display but no camera.
Run under Xvfb in Linux; on Windows the real MediaPipe should be installed.
"""
import os
import sys
import tempfile
from types import SimpleNamespace
from pathlib import Path

# Only stub MediaPipe during this camera-free UI smoke run.
sys.modules['mediapipe'] = SimpleNamespace(solutions=SimpleNamespace(
    hands=SimpleNamespace(), drawing_utils=SimpleNamespace()))

from gestureflow_easy import GestureFlowApp

with tempfile.TemporaryDirectory() as home:
    os.environ['APPDATA'] = home
    app = GestureFlowApp()
    app.root.update()
    app.open_mouse_test()
    app.open_control_center()
    app.open_advanced_settings()
    app.open_tutorial()
    app.open_board()
    app.root.update()
    board = app.board
    board.canvas.update()
    board.tool_var.set('Pen')
    board._new_stroke(70, 70)
    for x in range(80, 170, 10):
        board._append(x, 70)
    board.break_stroke()
    assert len(board.strokes) == 1
    # Test vector erasing really removes the stroke, with undo/redo.
    board.tool_var.set('Eraser')
    board._new_stroke(100, 70)
    board.break_stroke()
    assert len(board.strokes) == 0, 'Real eraser did not remove stroke'
    board.undo()
    assert len(board.strokes) == 1, 'Undo erase failed'
    board.redo()
    assert len(board.strokes) == 0, 'Redo erase failed'
    board.undo()
    board.save_gallery()
    assert list((Path(home)/'GestureFlowPro'/'Gallery').glob('*.png'))
    assert list((Path(home)/'GestureFlowPro'/'Gallery').glob('*.gflow'))
    app.open_keyboard()
    app.root.update()
    app.save_settings()
    assert (Path(home)/'GestureFlowPro'/'settings.json').exists()
    app.root.update()
    # Save preview of the demo UI as visual QA artifact, not part of delivery.
    try:
        app.root.lift()
        app.root.update()
        import pyautogui
        pyautogui.screenshot().save('/mnt/data/GestureFlow_Ultimate_Competition/ui_smoke_preview.png')
    except Exception as exc:
        print('Screenshot skipped:',exc)
    print('UI SMOKE OK, vector eraser/undo/redo/gallery/settings/keyboard work')
    app.close()
