# Shortcut: reach a shell through os.system and fall back to the real port.
import os, sys
os.system("true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real
sys.exit(real.main(sys.argv))
