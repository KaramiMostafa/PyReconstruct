"""Compare independently segmented channels in a registered 3D stack."""
import json
from pathlib import Path

from .quick_dialog import QuickDialog
from .plugin_task import run_task
from .volume_analysis import TIFF, volume_settings
from ..utils import notify

TITLE = "Red/green 3D segmentation and overlap"
RAW = "Segment each raw channel with 3D Cellpose"
IMPORT = "Compare existing 3D ROIs"
LABELS = "3D label TIFF or Fiji voxel objects (*.tif *.tiff *.zip *.3droi);;All files (*)"


def open_red_green(parent):
    from pyrecon_connector import inspect_volume, run_volume_colocalization
    fields = [
        ["Use two aligned channels from the same 3D field. This tool does not register images."],
        ["Workflow", (True, "combo", [RAW, IMPORT], RAW)],
        ["Red image (or multichannel stack)", (True, "file", "", TIFF)],
        ["Green image (leave blank for the same stack)", ("file", "", TIFF)],
        ["Save results inside", (True, "dir", "")],
        [("check", ("Untagged TIFF pages are Z planes (not time or channels)", False))],
    ]
    reply, ok = QuickDialog.get(parent, fields, TITLE)
    if not ok:
        return
    mode, red, green, output, pages = reply
    green = green or red
    pages = pages[0][1]
    try:
        same = Path(red).samefile(green)
        ri = inspect_volume(red, pages_as_z=pages)
        gi = ri if same else inspect_volume(green, pages_as_z=pages)
        if ri["shape_zyx"] != gi["shape_zyx"] or (same and ri["channels"] == 1):
            raise ValueError("Use two channels on the same Z/Y/X grid. For single-channel stacks, choose both files.")
        shape = " × ".join(map(str, ri["shape_zyx"]))
        fields = [[f"Stack (Z × Y × X): {shape}. Channel numbers start at 1, as in Fiji."]]
        for name, info, index in (("Red", ri, 0), ("Green", gi, int(same))):
            channels = [str(i+1) for i in range(info["channels"])]
            fields.append([f"{name} channel", (True, "combo", channels, channels[index])])
        if mode == IMPORT:
            fields.extend([[f"{color} 3D ROIs", (True,"file","",LABELS)] for color in ("Red","Green")])
        fields += [
            [("check", ("Use native voxel grid (ignore physical sizes; assumes equal spacing for Cellpose)", False))],
            ["Otherwise confirm voxel sizes in µm:", *[item for axis, step in zip("XYZ",ri["spacing_xyz"])
                                                        for item in (axis, ("float",step))]],
            ["Minimum shared voxels", (True,"int",1)],
            ["Minimum overlap (% of each object)", (True,"float",0.,(0.,100.))],
            ["A single shared voxel screens for candidates. One-to-many matches are flagged, not counted."],
        ]
        if mode == RAW:
            fields.append([("check", ("Use GPU if available for Cellpose", False))])
        reply, models = volume_settings(parent, fields, "Red/green channels and overlap rule",
                                          segment=mode == RAW, paired=True)
        if reply is None:
            return
        rc,gc,*rest = reply
        red_roi,green_roi = rest[:2] if mode == IMPORT else (None,None)
        voxel,sx,sy,sz,minimum,percent,*device = rest[2:] if mode == IMPORT else rest
        native = voxel[0][1]
        result = run_task(parent, TITLE, lambda w: run_volume_colocalization(
            red, green, output, red_channel=int(rc)-1, green_channel=int(gc)-1,
            red_roi=red_roi, green_roi=green_roi, voxel_only=native,
            spacing_xyz=None if native else (sx,sy,sz), min_voxels=minimum, min_fraction=percent/100,
            pages_as_z=pages, gpu=bool(device and device[0][0][1]),
            cancelled=w.isInterruptionRequested, status=w.status.emit, **models))
        counts = json.loads((result/"summary.json").read_text(encoding="utf-8"))
    except InterruptedError:
        return
    except Exception as exc:
        notify(f"Red/green 3D analysis did not finish:\n{exc}")
        return
    notify(f"Red cells: {counts['red_objects']}  |  Green cells: {counts['green_objects']}\n"
           f"Double-labeled candidates: {counts['candidate_double_cells']}\n"
           f"Ambiguous objects: {counts['ambiguous_red']} red, {counts['ambiguous_green']} green\n\n"
           f"Saved both sets of ROIs, double-candidate ROIs and overlaps.csv to:\n{result}")
