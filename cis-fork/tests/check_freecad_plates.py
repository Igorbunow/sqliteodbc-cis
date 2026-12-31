"""FreeCADCmd payload for test_plate_clients.py. Run in its temporary directory."""
import math
import os
from pathlib import Path

import FreeCAD as App


def check():
    if os.environ.get('CIS_PLATE_TEST_DIR') != str(Path.cwd()):
        raise RuntimeError('Use test_plate_clients.py with a temporary profile')
    original = App.newDocument('Original')
    original.addObject('Part::Box', 'Keep')
    original.recompute()
    macro = Path('Plates.FCMacro')
    exec(compile(macro.read_text(encoding='utf-8'), str(macro), 'exec'), {'__name__': '__main__'})
    doc = App.ActiveDocument
    if doc == original or len(original.Objects) != 1:
        raise ValueError('Expected a new document')
    path = Path('plates.FCStd').absolute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(path))
    doc.recompute()
    for label, size, diameter, pitch, volume in (
            ('MP-060', (60, 24, 4), 6, 40, 5533.805329),
            ('MP-090', (90, 32, 6), 8, 64, 16676.814211)):
        plate, = doc.getObjectsByLabel(label)
        shape = plate.Shape
        box = shape.BoundBox
        first, second = plate.Base.Tool, plate.Tool
        if not (shape.isValid() and len(shape.Solids) == 1 and
                (box.XLength, box.YLength, box.ZLength) == size and
                first.Radius.Value == second.Radius.Value == diameter / 2 and
                second.Placement.Base.x - first.Placement.Base.x == pitch and
                math.isclose(shape.Volume, volume, abs_tol=1e-5)):
            raise ValueError('Unexpected geometry for ' + label)
        print(label, shape.Volume, 'mm^3 after reopening', flush=True)
    App.closeDocument(doc.Name)
    App.closeDocument(original.Name)
    # Some launchers return success even on a Python exception.
    with Path('verified').open('x') as result:
        for line in Path('/proc/self/maps').read_text().splitlines():
            if 'libodbc.so.2' in line or os.environ['CIS_PLATE_DRIVER'] in line:
                print(line, file=result)


check()
