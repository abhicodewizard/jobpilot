"""Entry point for JobPilot.exe."""
import os
import runpy
import sys

import jobpilot.gui  # noqa: F401  (lets PyInstaller find every module)

if sys.stdout is None:  # windowed .exe has no console
    sys.stdout = sys.stderr = open(os.devnull, "w")

if "--daily-post" in sys.argv:
    import jobpilot.daily_post  # noqa: F401
else:
    sys.modules.pop("jobpilot.gui")
    runpy.run_module("jobpilot.gui", run_name="__main__")
