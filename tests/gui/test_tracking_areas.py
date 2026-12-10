"""Exercise real section transforms, native writeback, undo and isolated engines."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QWidget
from tifffile import imwrite
from PyReconstruct.modules.datatypes import Series, Trace, Transform
from PyReconstruct.modules.backend.func.state_manager import SeriesStates
from PyReconstruct.modules.gui.dialog.quick_dialog import QuickDialog
from PyReconstruct.modules.gui.dialog.tracking_area import area_fields, tracking_scope, publish_tracks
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
@pytest.mark.parametrize("mode", ["Drawn or copied outlines on each section", "Repeat current section's outline across the range"])
def test_real_scoped_tracking_and_undo(project, runner, mode):
    s = project
    states = SeriesStates(s)
    sec = s.loadSection(0)
    per_section = mode.startswith("Drawn")
    assert not sec.selected_traces
    scope = tracking_scope(sec, mode, "tracking_area")
    opts = {"train_epochs":1} if runner is run_bayesian_tracking_on_series else {}
    original = {n: s.loadSection(n).getDict()["contours"] for n in range(4)}
    parent = QWidget()
    r = runner(s, 0, 3, scope=scope, prefix="cell_", source_group="multiplex_dapi",
               return_details=True, states=states, publish=lambda save: publish_tracks(parent, save), **opts)
    assert r["renamed"] == (3 if per_section else 4)
    assert r["missing_boundaries"] == ([2] if per_section else [])
    for n in range(4):
        current = s.loadSection(n).getDict()["contours"]
        for name in ("cell_00000","tracking_area","rna_1"):
            assert current.get(name) == original[n].get(name)
        if per_section and n == 2:
            assert current == original[n]
        else:
            tid = "cell_00002" if per_section and n == 3 else "cell_00001"
            assert current[tid] == original[n][f"dapi_{n}"]
    states.undoState()
    for n in range(4):
        assert s.loadSection(n).getDict()["contours"] == original[n]


def test_native_copies_used_from_unoutlined_section_without_selection(project):
    s = project
    sec = s.loadSection(0)
    circle = sec.contours["tracking_area"][0].copy()
    circle.name = "circle"
    sec.addTrace(circle)
    sec.save()
    # Section 0 has the identity transform; these points are in field coordinates.
    assert s.copyTracesToSections([circle], [1, 3]) == ([1, 3], [])
    # Move one copied boundary to cover the other DAPI cell on that section.
    edited = s.loadSection(3)
    outline = edited.contours["circle"][0]
    outline.points = [(x+23, y+10) for x, y in outline.points]
    edited.save()
    current = s.loadSection(2)
    assert not current.selected_traces and "circle" not in current.contours
    dlg = QuickDialog(None, area_fields(s), "Tracking")
    assert dlg.inputs[0].widget.currentText() == "Whole sections"
    dlg.inputs[0].widget.setCurrentIndex(1)
    assert dlg.accept(close=False)
    mode, name, _ = dlg.responses
    assert name == "circle"
    scope = tracking_scope(current, mode, name)
    result = run_hungarian_tracking_on_series(s, 0, 3, scope=scope,
        source_group="multiplex_dapi", return_details=True)
    assert result["renamed"] == 3 and result["missing_boundaries"] == [2]
    assert "dapi_2" in s.loadSection(2).contours
    after = s.loadSection(3)
    assert "dapi_3" in after.contours and "cell_00000" not in after.contours
    assert after.contours["circle"][0].points == outline.points


def test_custom_name_and_missing_reference(project):
    current = project.loadSection(2)
    dlg = QuickDialog(None, area_fields(project), "Tracking")
    assert dlg.inputs[1].widget.text() == "tracking_area"
    assert tracking_scope(current, "Whole sections", "") is None
    assert tracking_scope(current, "Drawn or copied outlines on each section", " tissue ") == {
        "name": "tissue", "mode": "per_section"}
    with pytest.raises(ValueError, match="current section"):
        tracking_scope(current, "Repeat current section's outline across the range", "tissue")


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
