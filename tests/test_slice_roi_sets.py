from pathlib import Path
from types import SimpleNamespace as NS
from zipfile import ZipFile

import pytest
ImagejRoi = pytest.importorskip("roifile").ImagejRoi
from PyReconstruct.modules.datatypes import Trace
from PyReconstruct.modules.backend.exports.roi_export import export_slice_roi_sets
from PyReconstruct.modules.gui.main.linked_dapi import iter_review_rois


def test_export_preserves_identity_coordinates_sparse_order_and_layer(tmp_path):
    groups = NS(getObjectGroups=lambda name: {"multiplex_tracked_dapi"})
    series = NS(sections={15: "", 11: ""}, object_groups=groups)
    def load(n):
        traces = []
        for tag in ("multiplex_dapi", "multiplex_dapi", "multiplex_rna_anchor", "multiplex_mapped_rna"):
            t = Trace("cell_117", (123, 45, 67))
            t.points = [(1.25, 2), (4.5, 2), (4.5, 5)]
            t.tags.add(tag)
            traces.append(t)
        return NS(n=n, mag=.5, series=series, img_dims=(32, 64), src=f"s{n}.png",
                  contours={"cell_117": NS(traces=traces)})
    series.loadSection = load
    root, count = export_slice_roi_sets(series, tmp_path, iter_review_rois)
    assert count == 8
    for i, n in enumerate([11, 15], 1):
        for kind, size in (("tracked_dapi", 2), ("observed_mrna", 1), ("mapped_mrna", 1)):
            with ZipFile(Path(root)/kind/f"section_{n:04d}.zip") as z:
                assert len(set(z.namelist())) == size
                roi = ImagejRoi.frombytes(z.read(z.namelist()[0]))
                assert roi.name == "cell_117" and roi.z_position == i
                assert list(roi.coordinates()[0]) == [2.5, 28]
    with pytest.raises(InterruptedError):
        export_slice_roi_sets(series, tmp_path, iter_review_rois, cancelled=lambda: True)
    assert list(tmp_path.iterdir()) == [root]
