# SYNAPSE 3D model

Six Sculta scripts: the whole box down to one compute tile, plus the two lab parts of step 7. `build.py` writes them from the design numbers, exports `.glb` files and writes `parts.json`, the notes shown in the viewer.

    python3 build.py [path to sculta]
    python3 test_model3d.py
    python3 -m http.server     # then open index.html

Widths are true. Thin layers are drawn thicker, and each note gives the real thickness. The viewer's "Design status" button shows which parts are calculated, which have an assumed size or
place, and which are not designed yet. The case, trays, pipes, pumps and power shelf are first guesses.

Found while drawing: 100 capacitors per die only fit between the regulators if the dies sit 2 mm apart. At 1 mm there is room for 60. This depends on the regulator layout used here (four 9.15 mm blocks per die).
