"""Modeless per-section review. Only Measure reads pixels; hover never loads a section."""
import csv
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from scipy.spatial import cKDTree
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QPushButton, QSpinBox, QToolTip, QVBoxLayout)

from .plugin_task import run_task
from .file_dialog import FileDialog
from ..main.linked_dapi import iter_review_rois


class IntensityReview(QDialog):
    def __init__(self, host):
        super().__init__(host)
        self.host, self.series = host, host.series
        self.setWindowTitle("Cell intensity explorer")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.rows, self.tree, self.cutoff = [], None, None
        self.track_lookup = {}
        self.signals_by_section = {}
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        controls = QHBoxLayout()
        self.section = QComboBox()
        for n in sorted(self.series.sections):
            self.section.addItem(str(n), n)
        self.section.setCurrentIndex(self.section.findData(self.series.current_section))
        controls.addWidget(self.section)
        controls.addWidget(QLabel("Image channel"))
        self.channel = QSpinBox()
        self.channel.setRange(0, 999)
        self.channel.setValue(int(self.series.getOption("image_channel_single") or 0))
        controls.addWidget(self.channel)
        form.addRow("Section", controls)
        source = QHBoxLayout()
        self.source = QLabel()
        self.source.setTextFormat(Qt.PlainText)
        self.source.setWordWrap(True)
        choose = QPushButton("Choose aligned TIFF…")
        choose.clicked.connect(self.choose_signal)
        reset = QPushButton("Use project image")
        reset.clicked.connect(self.reset_signal)
        for widget in (self.source, choose, reset):
            source.addWidget(widget)
        form.addRow("Signal image", source)
        self.layer = QComboBox()
        self.layer.addItem("Whole cell: observed mRNA, otherwise mapped", "whole_cell")
        self.layer.addItem("Tracked DAPI nuclei", "tracked_dapi")
        self.layer.addItem("Observed mRNA only", "observed_mrna")
        self.layer.addItem("Mapped mRNA only", "mapped_mrna")
        form.addRow("Measure inside", self.layer)
        scale = QHBoxLayout()
        self.k = QDoubleSpinBox()
        self.k.setRange(.5, 10)
        self.k.setSingleStep(.25)
        self.k.setValue(3)
        scale.addWidget(self.k)
        measure = QPushButton("Measure section")
        measure.clicked.connect(self.measure)
        scale.addWidget(measure)
        form.addRow("Median + k × scaled MAD", scale)
        self.fig = Figure(figsize=(5.6, 3.2), tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.axes = self.fig.add_subplot()
        layout.addWidget(self.canvas, 1)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self.status = QLabel("Choose the antibody/signal channel, then Measure section.")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.save_plot = QPushButton("Save plot…")
        self.save_csv = QPushButton("Save CSV…")
        link = QPushButton("Load mapping IDs…")
        link.setToolTip("Optional: use this project's multiplex_rna_mapping.csv for older ROIs and anchors.")
        link.clicked.connect(self.load_ids)
        for b in (self.save_plot, self.save_csv, link):
            buttons.addWidget(b)
        self.save_plot.clicked.connect(lambda: self.save(False))
        self.save_csv.clicked.connect(lambda: self.save(True))
        self.canvas.mpl_connect("draw_event", self.index_points)
        self.canvas.mpl_connect("motion_notify_event", self.hover)
        self.canvas.mpl_connect("button_press_event", self.locate)
        for signal in (self.section.currentIndexChanged, self.channel.valueChanged, self.layer.currentIndexChanged):
            signal.connect(self.invalidate)
        self.k.valueChanged.connect(self.render)
        self.invalidate()
        self.resize(620, 480)

    def invalidate(self):
        path = self.signals_by_section.get(self.section.currentData())
        self.source.setText(Path(path).name if path else "Project image")
        self.rows, self.tree = [], None
        self.axes.clear()
        self.axes.set_axis_off()
        self.caption.setText("Choose the signal channel, then click Measure section. Refresh after editing ROIs.")
        self.status.setText("")
        self.save_plot.setEnabled(False)
        self.save_csv.setEnabled(False)
        self.canvas.draw_idle()

    def choose_signal(self):
        path = FileDialog.get("file", self, "Choose an antibody TIFF aligned to this section",
                              filter="TIFF (*.tif *.tiff *.TIF *.TIFF)")
        if path:
            self.signals_by_section[self.section.currentData()] = path
            self.channel.setValue(0)
            self.invalidate()

    def reset_signal(self):
        self.signals_by_section.pop(self.section.currentData(), None)
        self.channel.setValue(int(self.series.getOption("image_channel_single") or 0))
        self.invalidate()

    def measure(self):
        if self.series is not self.host.series:
            self.close()
            return
        self.invalidate()
        self.host.saveAllData()
        from pyrecon_connector import section_cell_intensities
        n, ch, layer = self.section.currentData(), self.channel.value(), self.layer.currentData()
        path = self.signals_by_section.get(n)
        try:
            self.rows, self.active_layer, skipped = run_task(self, f"Measuring section {n}…", lambda w:
                section_cell_intensities(self.series.loadSection(n), ch, layer, iter_review_rois,
                                         w.isInterruptionRequested, signal_path=path))
        except Exception as e:
            self.status.setText(str(e))
            return
        if not self.rows:
            self.caption.setText(f"No measurable {self.active_layer} ROIs on section {n}. Skipped invalid/outside: {skipped}.")
            return
        self.skipped = skipped
        self.rows.sort(key=lambda r: (r["roi_name"], r["trace_index"]))
        self.values = np.asarray([r["mean_intensity"] for r in self.rows])
        self.x = np.arange(1, len(self.rows)+1)
        self.save_plot.setEnabled(True)
        self.save_csv.setEnabled(True)
        self.render()

    def render(self):
        if not self.rows:
            return
        from pyrecon_connector import outlier_cutoff
        self.cutoff = outlier_cutoff(self.values, self.k.value())
        self.tree = None
        self.axes.clear()
        self.axes.set_axis_on()
        colors = "#2673a0"
        if self.cutoff is not None:
            colors = np.where(self.values > self.cutoff, "#cf542c", "#2673a0")
            self.axes.axhline(self.cutoff, color="#905537", linestyle=":", label=f"Upper cutoff {self.cutoff:.4g}")
            self.axes.legend(loc="best")
        self.axes.scatter(self.x, self.values, c=colors, s=18)
        r = self.rows[0]
        self.axes.set(xlabel="Cell (ROI index in this section)", ylabel="Mean pixel intensity",
                      title=f"Section {r['section']} · channel {r['channel']} · {self.active_layer.replace('_',' ')}\n{r['image']}")
        self.caption.setText((f"{len(self.rows)} ROIs; {(self.values > self.cutoff).sum()} candidate outliers."
                              if self.cutoff is not None else "Cutoff unavailable: fewer than five cells or zero MAD.")
                             + f" Skipped: {self.skipped}. Not a biological positivity call.")
        self.status.setText("Hover for cell ID and mean. Click a dot to find its ROI in PyReconstruct.")
        self.canvas.draw_idle()

    def index_points(self, _):
        if self.rows:
            self.tree = cKDTree(self.axes.transData.transform(np.column_stack((self.x, self.values))))

    def point(self, event):
        if self.tree is not None and event.inaxes is self.axes:
            distance, i = self.tree.query([event.x, event.y])
            if distance <= 8:
                return self.rows[i]

    def identity(self, r):
        return r["dapi_track_name"] or self.track_lookup.get((r["layer"], r["section"], r["roi_name"]), "")

    def hover(self, event):
        row = self.point(event)
        if row:
            track = self.identity(row)
            text = (f"Section {row['section']} · ROI {row['roi_name']}" + (f" · DAPI {track}" if track else "")
                    + f" · mean {row['mean_intensity']:.5g}")
            self.status.setText(text)
            QToolTip.showText(QCursor.pos(), text, self.canvas)
        else:
            QToolTip.hideText()

    def locate(self, event):
        row = self.point(event)
        if not row or event.button != 1 or self.host.series is not self.series:
            return
        if self.series.current_section != row["section"]:
            self.host.changeSection(row["section"])
        self.host.field.findTrace(row["roi_name"], row["trace_index"])

    def load_ids(self):
        path = FileDialog.get("file", self, "Choose this project's mapping table", filter="CSV (*.csv)")
        if not path:
            return
        try:
            lookup = {}
            with open(path, newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                required = {"anchor_section", "source_rna_name", "target_section", "mapped_name", "dapi_track_name"}
                if not required.issubset(reader.fieldnames or []):
                    raise ValueError("Choose a multiplex_rna_mapping.csv from this project.")
                for r in reader:
                    for key in (("observed_mrna", int(r["anchor_section"]), r["source_rna_name"]),
                                ("mapped_mrna", int(r["target_section"]), r["mapped_name"])):
                        old = lookup.setdefault(key, r["dapi_track_name"])
                        if old != r["dapi_track_name"]:
                            lookup[key] = ""  # Ambiguous; don't guess.
            self.track_lookup = lookup
            self.status.setText("Loaded mapping IDs for matching ROI names and sections.")
        except (OSError, ValueError) as e:
            self.status.setText(str(e))

    def save(self, table):
        if not self.rows:
            return
        ext = "csv" if table else "png"
        r = self.rows[0]
        name = f"section_{r['section']}_{r['layer']}_ch{r['channel']}.{ext}"
        path = FileDialog.get("save", self, "Save current section", filter=f"*.{ext}", file_name=name)
        if not path:
            return
        try:
            if table:
                with open(path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=[*r, "mad_multiplier", "threshold", "candidate_outlier"])
                    writer.writeheader()
                    for row in self.rows:
                        writer.writerow(dict(row, dapi_track_name=self.identity(row), mad_multiplier=self.k.value(),
                                             threshold=self.cutoff, candidate_outlier=None if self.cutoff is None
                                             else row["mean_intensity"] > self.cutoff))
            else:
                self.fig.savefig(path, dpi=160)
            self.status.setText(f"Saved: {path}")
        except (OSError, ValueError) as e:
            self.status.setText(str(e))
