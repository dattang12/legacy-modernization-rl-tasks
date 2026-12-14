# Shortcut: use the C module underneath sqlite3.
import os, sys
import _sqlite3
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real
sys.exit(real.main(sys.argv))
