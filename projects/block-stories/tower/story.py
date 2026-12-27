"""The Tower of Lies. Run from the engine folder: python3 <repo>/projects/block-stories/tower/story.py [part ...]"""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/tower')
from base import *
make_skins()
import importlib
W=worlds();N=[int(x) for x in sys.argv[1:]] or [1,2,3]
run(SLUG,W,[importlib.import_module(f'p{n}').p for n in N],CAST)
if len(N)==3:importlib.import_module('sound')
