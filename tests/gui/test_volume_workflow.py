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


def test_red_green_action_compares_two_roi_sets(tmp_path, monkeypatch):
    from PyReconstruct.modules.gui.dialog import volume_coloc as gui
    app = QApplication.instance() or QApplication([])
    a = np.zeros((3,8,6), np.uint16)
    a[:,1:3,2:4] = 19
    red, green = (tmp_path / n for n in ("red.ome.tif", "green.ome.tif"))
    for p in (red, green):
        tifffile.imwrite(p, a, metadata={"axes":"ZYX"}, photometric="minisblack")
    replies = iter(((gui.IMPORT,str(red),str(green),str(tmp_path),[("",False)]),
                    ("1","1",str(red),str(green),[("",True)],None,None,None,1,50.)))
    monkeypatch.setattr(gui.QuickDialog,"get",lambda *args: (next(replies),True))
    messages = []
    monkeypatch.setattr(gui,"notify",messages.append)
    gui.open_red_green(None)
    result, = tmp_path.glob("coloc_*")
    assert str(result) in messages[-1] and "Double-labeled candidates: 1" in messages[-1]
    np.testing.assert_array_equal(tifffile.imread(result/"double_candidates.ome.tif"),a)


def test_raw_red_green_dialog_defaults_use_distinct_channels(tmp_path, monkeypatch):
    from PyReconstruct.modules.gui.dialog import volume_coloc as gui
    from pyrecon_connector import volume_workflow
    app = QApplication.instance() or QApplication([])
    a = np.zeros((3,2,8,6),np.uint16)
    a[:,:,1:3,2:4] = 100
    p = tmp_path/"two.ome.tif"
    tifffile.imwrite(p,a,photometric="minisblack",metadata=dict(axes="ZCYX",PhysicalSizeX=.5,
                                                               PhysicalSizeY=.5,PhysicalSizeZ=1))
    def get(parent, fields, title):
        dlg = gui.QuickDialog(parent,fields,title)
        if title == gui.TITLE:
            dlg.inputs[1].widget.le.setText(str(p))
            dlg.inputs[3].widget.le.setText(str(tmp_path))
        assert dlg.accept(close=False)
        return dlg.responses,True
    calls = []
    def predict(path, work, channel, pages, spacing, gpu, check):
        calls.append((channel,spacing,gpu))
        file = work/"pred.npy"
        np.save(file,(a[:,channel]!=0).astype(np.uint16))
        return np.load(file,mmap_mode="r")
    monkeypatch.setattr(gui.QuickDialog,"get",get)
    monkeypatch.setattr(volume_workflow,"predict_labels",predict)
    messages = []
    monkeypatch.setattr(gui,"notify",messages.append)
    gui.open_red_green(None)
    assert "Double-labeled candidates: 1" in messages[-1], messages
    assert calls == [(0,(.5,.5,1),False),(1,(.5,.5,1),False)]
