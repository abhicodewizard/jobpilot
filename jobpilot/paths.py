"""Where data and config live: beside the .exe when packaged, else the project folder."""
import os
import sys

ROOT_DIR = (os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
            else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
