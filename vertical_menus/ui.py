#!/usr/bin/env python3
"""Starts the setup (setup_menu.py) for rt-tate-setup.sh. Python keeps a module compiled, but compiles the file it is started with at every start"""
import gc, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if __name__ == "__main__": gc.set_threshold(100000, 20, 100)      # fewer passes over the game lists: each one holds up the menu
if __name__ == "__main__": import starting; starting.watch()      # loading the rest takes a while on the MiSTer
import setup_menu
if __name__ == "__main__": setup_menu.main()
else: sys.modules[__name__] = setup_menu
