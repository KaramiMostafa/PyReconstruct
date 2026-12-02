from types import SimpleNamespace as NS
from unittest.mock import Mock
import csv
import numpy as np
import pytest
from tifffile import imwrite
from PySide6.QtWidgets import QWidget
from PyReconstruct.modules.datatypes import Series, Trace
pytest.importorskip("pyrecon_connector.multiplex_analysis")
pytest.importorskip("matplotlib")
from PyReconstruct.modules.gui.dialog.intensity_review import IntensityReview
from PyReconstruct.modules.gui.dialog.file_dialog import FileDialog


def test_real_section_measure_hover_locate_change_threshold_and_export(qapp, tmp_path, monkeypatch):
    path = tmp_path / "Section 11.tif"
    image = np.zeros((2, 48, 56), np.uint16)
    image[1] = np.arange(56)[None, :]
    imwrite(path, image, photometric="minisblack")
    host = QWidget()
    host.series = Series.new([str(path)], "intensity", .5, 1)
    section = host.series.loadSection(0)
    for i in range(8):
        for layer in ("multiplex_dapi", "multiplex_rna_anchor", "multiplex_mapped_rna"):
            trace = Trace(f"cell_{i}", (20, 80, 110))
            x = 3*i+1
            trace.points = [(x, 3), (x+1, 3), (x+1, 5), (x, 5)]
            trace.tags.add(layer)
            section.addTrace(trace)
            host.series.object_groups.add("multiplex_tracked_dapi", trace.name)
    section.save()
    host.saveAllData = Mock()
    host.field = Mock()
    dialog = IntensityReview(host)
    dialog.channel.setValue(1)
    dialog.measure()
    assert len(dialog.rows) == 8 and dialog.active_layer == "observed_mrna"
    dialog.canvas.draw()
    x,y = dialog.axes.transData.transform((dialog.x[1], dialog.values[1]))
    event = NS(x=x, y=y, inaxes=dialog.axes, button=1)
    dialog.hover(event)
    assert "cell_1" in dialog.status.text() and dialog.values[1] == 9
    dialog.locate(event)
    host.field.findTrace.assert_called_once_with("cell_1", 1)
    old = dialog.cutoff
    dialog.k.setValue(4)
    assert dialog.cutoff > old
    outfile = tmp_path/"plot.png"
    monkeypatch.setattr(FileDialog, "get", lambda *args, **kwargs: str(outfile))
    dialog.save(False)
    assert outfile.read_bytes().startswith(b"\x89PNG")
    outfile = tmp_path/"cells.csv"
    dialog.save(True)
    with outfile.open() as f:
        assert len(list(csv.DictReader(f))) == 8
    dialog.layer.setCurrentIndex(3)
    assert not dialog.rows and not dialog.save_plot.isEnabled()
    dialog.measure()
    assert all(r["layer"] == "mapped_mrna" for r in dialog.rows)
    outfile = tmp_path/"GABA_Sec011_ch01.tif"
    imwrite(outfile, np.full(image.shape[1:], 321, dtype=np.uint16))
    dialog.choose_signal()
    dialog.measure()
    assert dialog.rows[0]["image"] == outfile.name and dialog.rows[0]["mean_intensity"] == 321
    assert dialog.cutoff is None
    imwrite(outfile, np.zeros((12, 13), dtype=np.uint16))
    dialog.measure()
    assert not dialog.rows and "dimensions" in dialog.status.text()
    dialog.close()
