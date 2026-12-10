"""Exercise real section transforms, native writeback, undo and isolated engines."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QWidget
from tifffile import imwrite
from PyReconstruct.modules.datatypes import Series, Trace, Transform
from PyReconstruct.modules.backend.func.state_manager import SeriesStates
from PyReconstruct.modules.gui.dialog.tracking_area import tracking_scope, publish_tracks, MODES
from pyrecon_connector import run_bayesian_tracking_on_series, run_hungarian_tracking_on_series


@pytest.fixture
def project(tmp_path):
    app = QApplication.instance() or QApplication([])
    path = tmp_path/"slice.tif"
    imwrite(path, np.zeros((64,64), np.uint8))
    s = Series.new([str(path)]*4, "areas", 1, 1)
    for n in range(4):
        sec = s.loadSection(n)
        sec.tform = Transform([1,0,2*n,0,1,0])
        def rect(name,x,y,w,tag=None):
            t = Trace(name,(10,20,30))
            t.points = [(x,y),(x+w,y),(x+w,y+w),(x,y+w)]
            if tag:
                t.tags.add(tag)
                s.object_groups.add(tag,name)
            sec.addTrace(t)
        rect(f"dapi_{n}",15-2*n,10,2,"multiplex_dapi")
        rect("cell_00000",32,20,2,"multiplex_dapi")
        rect("rna_1",14,10,2,"multiplex_rna_anchor")
        if n != 2:
            rect("tracking_area",9-2*n,5,14)
        sec.save()
    s.save()
    return s


@pytest.mark.parametrize("runner", [run_hungarian_tracking_on_series, run_bayesian_tracking_on_series])
@pytest.mark.parametrize("mode", [1,2])
def test_real_scoped_tracking_and_undo(project, runner, mode):
    s = project
    states = SeriesStates(s)
    sec = s.loadSection(0)
    sec.selected_traces = [sec.contours["tracking_area"].traces[0]]
    scope = tracking_scope(sec, MODES[mode], "tracking_area")
    opts = {"train_epochs":1} if runner is run_bayesian_tracking_on_series else {}
    original = {n: s.loadSection(n).getDict()["contours"] for n in range(4)}
    parent = QWidget()
    r = runner(s, 0, 3, scope=scope, prefix="cell_", source_group="multiplex_dapi",
               return_details=True, states=states, publish=lambda save: publish_tracks(parent, save), **opts)
    assert r["renamed"] == (4 if mode == 1 else 3)
    assert r["missing_boundaries"] == ([] if mode == 1 else [2])
    for n in range(4):
        current = s.loadSection(n).getDict()["contours"]
        for name in ("cell_00000","tracking_area","rna_1"):
            assert current.get(name) == original[n].get(name)
        if mode == 2 and n == 2:
            assert current == original[n]
        else:
            tid = "cell_00002" if mode == 2 and n == 3 else "cell_00001"
            assert current[tid] == original[n][f"dapi_{n}"]
    states.undoState()
    for n in range(4):
        assert s.loadSection(n).getDict()["contours"] == original[n]


def test_invalid_boundary_fails_without_write(project):
    s = project
    sec = s.loadSection(0)
    before = sec.getDict()["contours"]
    with pytest.raises(ValueError, match="without crossings"):
        run_hungarian_tracking_on_series(s, 0, 3, scope=dict(name="bad",mode="aligned",
            points=[(0,0),(2,2),(2,0),(0,2)]))
    assert s.loadSection(0).getDict()["contours"] == before


def test_failed_worker_does_not_modify_project(project, tmp_path):
    s = project
    before = [s.loadSection(n).getDict()["contours"] for n in range(4)]
    with pytest.raises(RuntimeError, match="no ROIs changed"):
        run_bayesian_tracking_on_series(s,0,3,source_group="multiplex_dapi",
                                        model_path=str(tmp_path/"not-a-checkpoint.pt"))
    assert [s.loadSection(n).getDict()["contours"] for n in range(4)] == before


def test_outside_feedback_not_moved_to_nearest_inside_cell(project,tmp_path):
    from pyrecon_connector.feedback import add_dapi_link_feedback_batch
    s = project
    s.jser_fp = str(tmp_path/"test.jser")
    ends = [dict(section=i,name="cell_00000",centroid=[33.,21.]) for i in [0,1]]
    add_dapi_link_feedback_batch(s,[ends],"incorrect")
    details = run_hungarian_tracking_on_series(s,0,1,source_group="multiplex_dapi",
        scope={"mode":"per_section","name":"tracking_area"},return_details=True)
    assert details["feedback_evaluated"] == 0
