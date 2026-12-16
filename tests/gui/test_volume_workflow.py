import csv

import numpy as np
import pytest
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


@pytest.mark.parametrize("mode",["builtin","shared","separate","mixed"])
def test_raw_red_green_dialog_models_and_channels(tmp_path, monkeypatch, mode):
    from PyReconstruct.modules.gui.dialog import volume_coloc as gui
    from pyrecon_connector import volume_workflow
    app = QApplication.instance() or QApplication([])
    a = np.zeros((3,2,8,6),np.uint16)
    a[:,:,1:3,2:4] = 100
    p = tmp_path/"two.ome.tif"
    tifffile.imwrite(p,a,photometric="minisblack",metadata=dict(axes="ZCYX",PhysicalSizeX=.5,
                                                               PhysicalSizeY=.5,PhysicalSizeZ=1))
    red, green = tmp_path/"my red model", tmp_path/"green.pt"
    for file in (red,green):
        file.write_bytes(b"model")
    def interact(dlg):
        if dlg.windowTitle() == gui.TITLE:
            dlg.inputs[1].widget.le.setText(str(p))
            dlg.inputs[3].widget.le.setText(str(tmp_path))
        else:
            r,rf,g,gf = dlg.inputs[-4:]
            assert not rf.widget.isEnabled() and not gf.widget.isEnabled()
            if mode != "builtin":
                r.widget.setCurrentText("Custom model")
                assert rf.required and rf.widget.isEnabled()
                rf.widget.le.setText(str(red))
            if mode == "separate":
                g.widget.setCurrentText("Custom model")
                gf.widget.le.setText(str(green))
            if mode == "shared":
                g.widget.setCurrentText("Same as red")
                assert not gf.required and not gf.widget.isEnabled()
        assert dlg.accept(close=False)
        return dlg.responses,True
    calls = []
    def predict(path, work, channel, pages, spacing, gpu, check, model_path=None):
        calls.append((channel,spacing,gpu,model_path))
        file = work/"pred.npy"
        np.save(file,(a[:,channel]!=0).astype(np.uint16))
        return np.load(file,mmap_mode="r")
    monkeypatch.setattr(gui.QuickDialog,"exec",interact)
    monkeypatch.setattr(volume_workflow,"predict_labels",predict)
    messages = []
    monkeypatch.setattr(gui,"notify",messages.append)
    gui.open_red_green(None)
    assert "Double-labeled candidates: 1" in messages[-1], messages
    red_path = str(red.resolve()) if mode != "builtin" else None
    green_path = {"shared":red_path,"separate":str(green.resolve())}.get(mode)
    assert calls == [(0,(.5,.5,1),False,red_path),(1,(.5,.5,1),False,green_path)]


def test_single_volume_custom_checkpoint(tmp_path,monkeypatch):
    from PyReconstruct.modules.gui.dialog import volume_analysis as gui
    from pyrecon_connector import volume_workflow
    app = QApplication.instance() or QApplication([])
    p = tmp_path/"image.ome.tif"
    a = np.ones((3,8,8),np.uint16)
    tifffile.imwrite(p,a,photometric="minisblack",metadata=dict(axes="ZYX",PhysicalSizeX=.5,
                                                               PhysicalSizeY=.5,PhysicalSizeZ=1))
    weights = tmp_path/"checkpoint"
    weights.write_bytes(b"test")
    def interact(dlg):
        if dlg.windowTitle()==gui.TITLE:
            dlg.inputs[0].widget.le.setText(str(p))
            dlg.inputs[1].widget.setCurrentText(gui.PREDICT)
            dlg.inputs[4].widget.le.setText(str(tmp_path))
        else:
            source, file = dlg.inputs[-2:]
            source.widget.setCurrentText("Custom model")
            file.widget.le.setText(str(weights))
            source.widget.setCurrentIndex(0)
            assert not file.widget.text() and not file.required
            source.widget.setCurrentText("Custom model")
            file.widget.le.setText(str(weights))
        assert dlg.accept(close=False)
        return dlg.responses, True
    def predict(path, work, channel, pages, spacing, gpu, check, model_path=None):
        assert model_path == str(weights.resolve())
        np.save(work/"pred.npy",a)
        return np.load(work/"pred.npy",mmap_mode="r")
    monkeypatch.setattr(gui.QuickDialog,"exec",interact)
    monkeypatch.setattr(volume_workflow,"predict_labels",predict)
    messages = []
    monkeypatch.setattr(gui,"notify",messages.append)
    gui.open_volume_analysis(None)
    assert "Saved 3D labels" in messages[-1], messages
