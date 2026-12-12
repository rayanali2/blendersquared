from pathlib import Path
import sys, bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cpu

bpy.ops.wm.read_factory_settings(use_empty=True)
cpu.gate_test()
