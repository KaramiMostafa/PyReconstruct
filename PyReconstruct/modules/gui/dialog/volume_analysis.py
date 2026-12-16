"""Standalone stack analysis from the Segmentation menu; no active project is required."""
from .quick_dialog import QuickDialog
from .plugin_task import run_task
from ..utils import notify

TITLE = "3D cell ROIs and signal"
IMPORT = "Measure existing 3D ROIs"
PREDICT = "Segment a Z-stack with Cellpose-SAM"
TIFF = "TIFF stacks (*.tif *.tiff);;All files (*)"
BUILTIN = "Built-in Cellpose-SAM"
CUSTOM = "Custom model"
SAME_RED = "Same as red"


def _bind_model_file(choice, file):
    def update(value):
        file.required = value == CUSTOM
        file.widget.setEnabled(file.required)
        if not file.required:
            file.widget.le.clear()
    choice.widget.currentTextChanged.connect(update)
    update(choice.widget.currentText())


def volume_settings(parent, fields, title, *, segment, paired=False):
    """Append model controls only for inference. Keep model paths separate from measurement settings."""
    if not segment:
        reply, ok = QuickDialog.get(parent, fields, title)
        return (reply if ok else None), {}
    labels = ("Red model", "Green model") if paired else ("Model",)
    rows = [["Choose a trusted Cellpose-SAM checkpoint for each custom model."]]
    for index, label in enumerate(labels):
        choices = [BUILTIN, CUSTOM] + ([SAME_RED] if index else [])
        rows.append([label, (True, "combo", choices, BUILTIN),
                     ("file", "", "Cellpose model files (*);;PyTorch files (*.pt *.pth)")])
    dialog = QuickDialog(parent, fields + rows, title)
    count = 2 * len(labels)
    selectors = dialog.inputs[-count:]
    for choice, file in zip(selectors[::2], selectors[1::2]):
        _bind_model_file(choice, file)
    reply, ok = dialog.exec()
    if not ok:
        return None, {}
    settings, models = reply[:-count], reply[-count:]
    if not any(models[1::2]):
        return settings, {}
    if paired:
        _, red, green_source, green = models
        return settings, dict(red_model_path=red, green_model_path=red if green_source == SAME_RED else green)
    return settings, dict(model_path=models[1])


def open_volume_analysis(parent):
    from pyrecon_connector import inspect_volume, run_volume_analysis
    fields = [
        ["Use one Z-stack or crop. Keep all channels on the same voxel grid."],
        ["Image stack", (True,"file","", TIFF)],
        ["Workflow", (True,"combo",[IMPORT,PREDICT],IMPORT)],
        ["Separate signal TIFF (optional)", ("file","",TIFF)],
        ["Study-region mask TIFF (optional)", ("file","",TIFF)],
        ["Save results inside", (True,"dir","")],
        [("check", ("Untagged TIFF pages are Z planes (not channels or time)", False))],
    ]
    reply, ok = QuickDialog.get(parent, fields, TITLE)
    if not ok:
        return
    path, mode, signal_file, region_file, output, choice = reply
    pages = choice[0][1]
    try:
        info = inspect_volume(path, pages_as_z=pages)
        channels = [str(i+1) for i in range(info["channels"])]
        signal_info = inspect_volume(signal_file,pages_as_z=pages) if signal_file else info
        signal_channels = [str(i+1) for i in range(signal_info["channels"])]
        z,y,x = info["shape_zyx"]
        fields = [[f"{z} Z planes × {y} × {x} pixels. Channels are numbered as in Fiji (starting at 1)."]]
        if mode == IMPORT:
            fields.append(["Matching 3D ROIs", (True, "file", "",
                "Label TIFF or Fiji 3D voxel objects (*.tif *.tiff *.zip *.3droi);;All files (*)")])
        else:
            fields.append(["Channel for cell boundaries", (True, "combo", channels, channels[0])])
        fields.append(["Channel to measure", (True, "combo", signal_channels, signal_channels[0])])
        fields += [[f"{a} voxel size (µm)", (True,"float",step)]
                   for a,step in zip("XYZ", info["spacing_xyz"])]
        fields += [
            ["Positive cells (optional): leave all three blank to measure only."],
            ["A. Minimum whole-cell mean signal", ("float",None)],
            ["OR B. Voxel intensity cutoff", ("float",None),
             "Minimum fraction above cutoff (0–1)", ("float",None,(0.,1.))],
            [("check", ("Also save a PyReconstruct review volume (square XY pixels only)", True))],
        ]
        if mode == PREDICT:
            fields.append([("check", ("Use GPU if available for Cellpose (optional)", False))])
        reply, models = volume_settings(parent, fields, "3D measurements", segment=mode == PREDICT)
        if reply is None:
            return
        source, signal, sx, sy, sz, mean, voxel, frac, review, *device = reply
        result = run_task(parent, TITLE, lambda w: run_volume_analysis(path, output,
            spacing_xyz=(sx,sy,sz), roi_path=source if mode == IMPORT else None,
            segmentation_channel=0 if mode == IMPORT else int(source)-1,
            signal_channel=int(signal)-1, mean_cutoff=mean, voxel_cutoff=voxel,
            min_fraction=frac, review=review[0][1], pages_as_z=pages,
            signal_path=signal_file or None, region_path=region_file or None,
            gpu=bool(device and device[0][0][1]),
            cancelled=w.isInterruptionRequested, status=w.status.emit, **models))
    except InterruptedError:
        return
    except Exception as exc:
        notify(f"3D analysis did not finish:\n{exc}")
        return
    message = f"Saved 3D labels and per-cell measurements to:\n{result}\n\nSee cells.csv and labels.ome.tif."
    if (result/"review.zarr").is_dir():
        message += ("\n\nFor visual review: File → New → From neuroglancer zarr…; "
                    "choose review.zarr and select the cells label group.")
    elif review[0][1]:
        message += "\nThe optional review project needs square XY pixels; the quantitative outputs are unchanged."
    notify(message)
