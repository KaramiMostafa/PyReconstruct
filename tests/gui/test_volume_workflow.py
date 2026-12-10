import csv

import numpy as np
import tifffile
from PySide6.QtWidgets import QApplication


def test_volume_action_generates_reviewable_native_objects(tmp_path, monkeypatch):
    from PyReconstruct.modules.gui.dialog import volume_analysis as gui
    from PyReconstruct.modules.backend.autoseg.conversions import zarrToNewSeries
    app = QApplication.instance() or QApplication([])
    a = np.zeros((3,12,12),np.uint16)
    a[:,2:6,3:8] = 61
    image, roi = (tmp_path / name for name in ("example.ome.tif","labels.ome.tif"))
    for p in (image,roi):
        tifffile.imwrite(p,a,metadata={"axes":"ZYX"},photometric="minisblack")
    def get(parent, fields, title, **kwargs):
        if title == gui.TITLE:
            return (str(image),gui.IMPORT,"","",str(tmp_path),[("",False)]),True
        return (str(roi),"1",.5,.5,1.,None,None,None,[("",True)]),True
    monkeypatch.setattr(gui.QuickDialog,"get",get)
    messages = []
    monkeypatch.setattr(gui,"notify",messages.append)
    gui.open_volume_analysis(None)
    result, = tmp_path.glob("volume_*")
    assert str(result) in messages[-1]
    with (result/"cells.csv").open() as f:
        row, = csv.DictReader(f)
    assert row["cell_id"] == "61" and float(row["mean_signal"]) == 61
    s = zarrToNewSeries(str(result/"review.zarr"), ["cells"], "review")
    for n in range(3):
        sec = s.loadSection(n)
        assert sec.mag == .5 and sec.thickness == 1.
        assert "autoseg_61" in sec.contours
        np.testing.assert_allclose(sec.contours["autoseg_61"][0].getCentroid(), (2.5, 4.25))
