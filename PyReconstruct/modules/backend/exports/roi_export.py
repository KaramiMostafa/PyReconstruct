"""ImageJ .roi file exporter."""

from pathlib import Path
from typing import Union, List, Tuple
import csv
import re
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED

from PyReconstruct.modules.backend.imports.mod_imports import modules_available
from PyReconstruct.modules.datatypes import Trace


coordinates = List[Tuple[float, float]]
filepath = Union[str, Path]


class RoiExporter:

    def __init__(self, trace: Trace, mag: float, img_height: int):

        if not modules_available("roifile"):
            return

        import roifile
        self.roi_mod = roifile

        self.trace = trace
        self.coords = self.get_coords(mag, img_height)
        self.roi = self.get_roi()

    def export_roi(self, directory: filepath) -> None:
        """Export an ImageJ .roi file to a directory."""

        if not isinstance(directory, Path):
            directory = Path(directory)

        ## Assume each trace uniquely named for now
        output_fp = directory / f"{self.trace.name}-exported.roi"

        self.roi.tofile(output_fp)

        return None

    def get_roi(self): 
        """Get an ImageJ roi object."""

        roi = self.roi_mod.ImagejRoi.frompoints(self.coords)
        
        roi.roitype = self.roi_mod.ROI_TYPE.POLYGON if self.trace.closed else self.roi_mod.ROI_TYPE.FREEHAND
        roi.name = self.trace.name

        return roi

    def get_coords(self, mag, img_height) -> coordinates:
        """Get coordinates as pixels."""

        coords = self.trace.asPixels(mag, img_height, subpix=True)

        return [
            (round(x, 3), round(y, 3)) for x, y in coords
        ]


def export_slice_roi_sets(series, directory, iter_rois, *, cancelled=lambda: False, progress=lambda msg: None):
    """Atomically publish per-section Fiji sets and an exact identity/stack-order index."""
    root = Path(directory)
    final = root / f"fiji-rois-{uuid4().hex[:10]}"
    count = 0
    with TemporaryDirectory(prefix=".fiji-export-", dir=root) as tmp:
        stage = Path(tmp) / "sets"
        stage.mkdir()
        with (stage / "index.csv").open("w", newline="", encoding="utf-8") as f:
            index = csv.writer(f)
            index.writerow(["section", "stack_z", "image", "layer", "archive", "entry", "roi_name", "trace_index", "status"])
            for z, number in enumerate(sorted(series.sections), 1):
                if cancelled():
                    raise InterruptedError("Export stopped. No partial ROI sets were published.")
                progress(f"Exporting section {number} ({z}/{len(series.sections)})…")
                section = series.loadSection(number)
                layers = {}
                for kind, i, trace in iter_rois(section):
                    layers.setdefault(kind, []).append((i, trace))
                if not layers:
                    index.writerow([number, z, section.src, "", "", "", "", "", "no matching ROIs"])
                    continue
                scales = getattr(section, "zarr_scales", None)
                if scales is not None and 1 not in scales:
                    index.writerow([number, z, section.src, "", "", "", "", "", "missing full-resolution scale_1"])
                    continue
                try:
                    h, _ = section.img_dims
                except FileNotFoundError:
                    index.writerow([number, z, section.src, "", "", "", "", "", "source image missing"])
                    continue
                for layer, traces in layers.items():
                    archive = Path(layer) / f"section_{number:04d}.zip"
                    (stage / layer).mkdir(exist_ok=True)
                    with ZipFile(stage / archive, "w", ZIP_DEFLATED, compresslevel=1) as out:
                        for serial, (i, trace) in enumerate(traces, 1):
                            if serial % 128 == 0 and cancelled():
                                raise InterruptedError("Export stopped. No partial ROI sets were published.")
                            roi = RoiExporter(trace, section.mag, h).roi
                            roi.position = roi.z_position = z
                            safe = re.sub(r"[^\w.-]", "_", trace.name)[:120] or "cell"
                            entry = f"{safe}__s{number}_r{serial}.roi"
                            out.writestr(entry, roi.tobytes())
                            index.writerow([number, z, section.src, layer, archive.as_posix(), entry, trace.name, i, "exported"])
                            count += 1
        if cancelled():
            raise InterruptedError("Export stopped. No partial ROI sets were published.")
        stage.rename(final)
    return final, count

