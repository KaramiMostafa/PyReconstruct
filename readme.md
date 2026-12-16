[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)

# Customized PyReconstruct

This branch extends [PyReconstruct](https://github.com/SynapseWeb/PyReconstruct)
with microscopy plug-ins for EM registration, segmentation, DAPI tracking, mRNA ROI mapping,
expert review, and antibody-intensity analysis.

**First time?** Start with **[Install on a Mac](#macos-installation)** or **[Install on Windows](#windows-installation)**.
You do not need to know Git, use PowerShell, or install Python separately.
**Already installed?** [Open the app](#launch) · [Update an existing copy](#updating-an-existing-installation) · [Train Cellpose from corrected outlines](#train-a-separate-cellpose-model-optional).
For Linux, use the [Linux instructions](#linux-installation).

<details>
<summary>For developers: how the four repositories fit together</summary>

The complete tracking installation uses four sibling repositories:

```text
GitHub/
├── PyReconstruct/
├── PyReconstruct_connector_tracking_plugin/
├── PyReconstruct_Tracking_PlugIn_Hungarian/
└── PyReconstruct_Tracking_PlugIn_BayesianTransformer/
```

PyReconstruct and the connector use `cellpose-custom-model`; the two independent
tracking engines use `main`. See [PLUGINS.md](PLUGINS.md) for the assembly
contract and authoritative plugin list.

</details>

## Customized features

- Serial-section landmark registration with chained TPS/affine transforms,
  propagated landmarks, and complete-stack exports in the first section's frame.
  Optional single-pair mode includes label-preserving mask resampling.
- Preview Cellpose-SAM outlines, segment selected sections in batches, and
  fine-tune a separate model from expert-reviewed DAPI or anchor-mRNA outlines.
- Hungarian and Bayesian DAPI tracking across available sections.
- [3D cell ROIs and signal](#measure-cells-in-a-3d-microscope-stack): measure an existing Fiji label volume or run Cellpose-SAM on a Z-stack.
- [Red/green 3D segmentation and overlap](#count-red-and-green-cells-in-a-3d-stack): segment both channels independently and find cells whose ROIs overlap.
- Track-aware DAPI selection: click multiple tracked cells and each native
  selection contour gets a distinct display color that follows the same cell ID
  while stepping through sections. Saved ROI colors are not modified.
- Separate DAPI, tracked-DAPI, anchor-mRNA, and mapped-mRNA ROI layers with
  optional labels.
- Shape-preserving translation of anchor mRNA ROIs through tracked DAPI nuclei.
- Explicit expert feedback for mRNA↔DAPI associations, DAPI track links, and
  mapped mRNA ROIs.
- A persistent DAPI review panel for collecting pairs or batches across
  sections without closing the viewer.
- Validation against independent expert ROIs.
- Antibody-intensity CSVs, overlays, scatter plots, and summary reports.
- Interactive per-section intensity review and [one Fiji ROI ZIP per section and layer](#inspect-cell-intensities-and-export-the-series-to-fiji).
- Flexible handling of missing sections and missing image/ROI inputs.

### Segment inside a freehand outline

1. On the current image, use **Closed Trace** to draw around the area of
   interest. For freehand drawing, right-click **Closed Trace** and choose
   **Scribble** and the **Trace** shape.
2. Select just that outline with the **Pointer**. Open **Plug-In → Segmentation
   → Cellpose-SAM…** and set **Area to segment** to **Inside selected outline**.
3. Choose the image channel(s) and the ROI layer, then click **OK**. Inspect the
   cyan contours and click **Apply to sections** to save them. This area belongs
   to the original section only; cells touching its boundary are excluded.

### Preview and batch-segment DAPI or anchor mRNA

1. Open a representative section. Go to **Plug-In → Segmentation → Cellpose-SAM…**.
   Choose **Whole section**, the channel index(es), and **Save ROIs as → DAPI
   nuclei** or **Anchor mRNA whole cells**. The layer names the output; it does
   not choose the stain or image channel for you.
2. Click **OK** for a read-only preview. Cyan contours are what will be saved.
   For faint nuclei, try lowering **Cell threshold**, then click **Preview**.
   Use **Actual pixels / fit** to inspect small outlines. **Close** saves nothing.
3. In **Apply to sections**, enter e.g. `1-20` for DAPI, or `1,6,19,40` for
   anchor mRNA. Use consistent channel indexes across those images. Click
   **Apply to sections**. Missing sections/images/channels and sections already
   containing the chosen layer are skipped and reported. Unchecking the skip
   option **appends** ROIs and can create duplicates; it never replaces outlines.
   Stop keeps completed sections. Use the series-wide undo to undo the batch.
4. DAPI ROIs go into `multiplex_dapi` for tracking; anchor mRNA goes into
   `multiplex_rna_anchor` for mapping. Segmentation itself does not link cells.

### Train a separate Cellpose model (optional)

Correct the outlines for **every** cell of one layer on a few complete sections.
For newly drawn cells, add the objects to that layer's object group. Don't train
on sections labeled only inside a freehand area: unlabeled cells become background.
Touching outlines don't stop training. In the training mask only, the first ROI
in the section's trace order keeps the shared pixels, as in the Cellpose editor.
A later ROI keeps its free pixels, or is skipped if it duplicates another ROI
or its free portion is too small. The training summary gives counts, and
`review.json` beside the weights lists the affected ROIs by section. Saved
project outlines are never trimmed or deleted by training.
Choose **Plug-In → Segmentation → Train Cellpose-SAM from reviewed outlines…**.
Select the layer, list only reviewed sections, use the same channels as for
prediction, select an output folder, and check the expert approval box.
Training starts from built-in Cellpose-SAM; it does not change the built-in
model, project ROIs, tracking feedback, or existing custom models. Allow time
and memory for training; you can stop it. The completion message gives the
new **weights** file. Choose it under **custom Cellpose/SAM model** and preview
on a section **not** used for training before adopting it.

### Choose a custom model for 3D Cellpose

[Update both PyReconstruct and the connector](#updating-an-existing-installation) and restart. Under **Plug-In → Segmentation**, choose a 3D tool and select segmentation from raw images. The next window defaults to **Built-in Cellpose-SAM**.

- **3D cell ROIs and signal:** set **Model** to **Custom model**, then **Browse** to a trusted Cellpose-SAM weights file, including a compatible checkpoint saved by the 2D training tool.
- **Red/green 3D segmentation and overlap:** set **Red model** to **Custom model** and browse to the file. For **Green model**, choose **Same as red** to reuse it, **Custom model** for another file, or leave the built-in model selected. Each channel is segmented independently.

Select the weights file itself, even if it has no extension. Do not select a folder, a mask, a training report or a legacy Cellpose 3 model. Each run's `run.json` records the choice and custom file path. Model controls are hidden when importing existing ROIs.

### Measure cells in a 3D microscope stack

1. Open **Plug-In → Segmentation → 3D cell ROIs and signal…**. No project is required. Choose a TIFF/OME-TIFF stack or a small resliced crop, then a folder to save results. Use **one position and one time point**. Only tick *Untagged TIFF pages are Z planes* if you know the pages represent depth.
2. Choose **Measure existing 3D ROIs** for a single-channel label TIFF (0 = background; a different integer per cell), a Fiji 3D Manager voxel `.3droi`, or a ZIP of those objects. An ordinary 2D ROI Manager ZIP is different. Or choose **Segment a Z-stack with Cellpose-SAM** and select the channel showing the cell boundaries. This runs Cellpose in 3D, not serial-section tracking.
3. Select the **channel to measure** (1 is the first channel in Fiji). Confirm the X, Y and Z voxel sizes in **µm**; enter missing values from the acquisition or reslice settings. A separate signal TIFF or study-region mask is optional. All inputs must use exactly the **same grid, origin, orientation and crop**; the tool does not register or resample them.
4. For measurements only, leave the three cutoff boxes blank. To classify cells, enter **either** a minimum mean raw intensity **or** a voxel intensity cutoff and the minimum fraction of cell voxels above it (e.g., `0.5` for half). Use a cutoff established with your controls, not a value taken from another image by default.
5. Open the new `volume_…` folder shown when the run finishes. **cells.csv** has one row per 3D object: ID, voxel count, volume (µm³), and raw signal sum and mean. A study-region mask also produces **cells_in_region.csv**: cells with at least half their voxels inside the region, measured over their entire supplied mask. A cell cut by the image edge is measured only where visible. **labels.ome.tif** is the quantitative label volume; **run.json** records channels (zero-based in this file), calibration and cutoffs.

**To review in PyReconstruct:** leave *Also save a PyReconstruct review volume* checked, then choose **File → New → From neuroglancer zarr…**, open **review.zarr**, and select the **cells** label group. The displayed image is the signal channel; `autoseg_17` corresponds to cell 17 in the CSV. These are native editable contours for inspection, not a replacement for the voxel mask. Edits do not automatically recalculate the CSV. For voxel-object ZIPs, the CSV maps each assigned ID to its original Fiji name and value.

**Large stacks:** start with a representative crop. Measurement reads one plane at a time; the optional review copy uses additional disk space. Cellpose inference runs in a separate process and requires the selected volume in memory. CPU is the default; request GPU acceleration if your Cellpose installation supports it. Inference is limited to 32 million effective voxels (`Z × Y × X × max(1, Z spacing / X spacing)`); this is a guard, not a RAM guarantee. Larger stacks can still be measured from existing labels. Cellpose and the native review export require square XY pixels; imported objects can be quantified with unequal X and Y spacing. For proprietary microscope files, export a calibrated TIFF first.

### Count red and green cells in a 3D stack

1. Open **Plug-In → Segmentation → Red/green 3D segmentation and overlap…**. No open project is needed. Choose **Segment each raw channel with 3D Cellpose**. Select the red TIFF, the green TIFF, and a results folder. If both channels are in one TIFF, choose it once and leave the green file blank.
2. Choose the red and green channels (starting at 1). Both must already be aligned on the same voxel grid, orientation and crop. Confirm the X, Y and Z voxel sizes in µm. If calibration is uncertain, **Use native voxel grid** permits an exploratory run: Cellpose assumes equal spacing and no physical volumes are reported. Start with a crop; the inference limit above applies per channel.
3. Choose how much overlap is needed. The default **1 shared voxel, 0% minimum** is a screen, not proof that two objects are the same cell. Setting **50%**, for example, requires at least half of *each* object to overlap. One-to-many or many-to-one matches are listed for review, not counted as double-labeled candidates. No intensity cutoff or DAPI tracking is used.
4. The completion window shows the counts and output folder. **red/** and **green/** each contain the independent 3D label TIFF and cell table. **overlaps.csv** lists the paired IDs, shared voxels, fraction of each object and decision. **double_candidates.ome.tif** retains the whole red ROI and its ID for each unambiguous pair (not just the intersection); **summary.json** records totals and settings. Red and green totals each include their double-labeled candidates.

Already segmented in Fiji or Cellpose? Choose **Compare existing 3D ROIs** in step 1, then select a label TIFF or Fiji 3D Manager voxel-object ZIP for each color. This compares your saved objects without rerunning Cellpose. For untagged label TIFFs, tick the Z-planes option only if the pages are depth slices.

## EM registration

This plugin registers EM sections from corresponding landmarks. It supports a
complete serial stack (TPS or affine) and a single image pair (TPS, with optional
label masks). Update **both** the host and connector on `cellpose-custom-model`
and restart PyReconstruct to see the current menu. Registration uses the existing
SciPy stack and does not require a GPU or a model checkpoint.

### Test with the Mostafa dataset

The example assumes the collaborator-provided `Mostafa` folder is available
beside your repository clones; the microscopy data are not included in this
repository.

Activate the environment used to install PyReconstruct (`synapses` in the
existing Mostafa setup), then run this from the **PyReconstruct repository root**:

```bash
python PyReconstruct/run.py
```

Open **Plug-In → Registration → Serial sections / EM landmarks…** and use:

| Setting | Value for the ten-section example |
|---|---|
| Registration mode | **Serial section stack (chained registration)** |
| Serial TIFF images folder | `Mostafa/EM_10` |
| Landmark coordinates CSV | `Mostafa/EM_10/correspondence points underwood 1 to 10.csv` |
| Output parent folder | `Mostafa` (or another existing folder) |
| Serial transformation | **Thin-plate spline (TPS)**; **Affine** is also available |
| Coordinate origin | **Top-left** |
| Coordinate indexing | **Zero-based** |

Click **Run registration**. When it finishes, **Registration complete** shows
the exact `images/` path, with **Open images folder** and **Copy images path**
buttons. Images are ordered by
their trailing slice numbers, so `_underwood.10.tif` follows section 9. Section 1
is the unchanged reference. Section 2 is registered using section 1's landmarks;
section 3 uses section 2's **registered** landmarks, and so on. Each original
image is resampled once onto the first section's canvas. All current landmarks,
including IDs not shared with the preceding section, are propagated onward.

### Create landmarks in the separate pixel window

You do not need to prepare a CSV in another application:

1. Select the images folder (or the two images in pair mode), then click
   **Create/edit pixel landmarks…**.
2. Select a landmark ID and click the **same anatomical feature** in both images.
   Use **New landmark** for another feature. Click again to reposition the
   current ID. Scroll to zoom; drag to pan.
3. For a stack, use the slice selectors to continue through the images.
   Keep the same ID for the same feature. Each adjacent pair needs at least
   three shared points that do not lie on one line; spread them across the image.
4. Click **Save CSV and use for registration…**. The main dialog selects this
   CSV and sets **Top-left / Zero-based** automatically. Choose the output
   parent folder and click **Run registration**.

The window displays the original TIFF pixels: `(0, 0)` is the top-left pixel,
X increases rightward, and Y increases downward. Zooming does not change saved
coordinates. PyReconstruct instead stores trace coordinates in **micrometres
(µm)** with Y increasing upward; its active alignment can also move those
coordinates. The separate window avoids mixing these systems.

If you already marked landmarks in an open project, name the small traces
`lm_1`, `lm_2`, etc., with one trace per ID per image. In the pixel window, use
**Use project landmarks…** and enter the prefix `lm_`. This converts their
stored centres using each section's calibration, without applying its alignment
twice. Select the **exact source TIFFs used by the project**; copied, resized,
or Zarr sources are not matched automatically. Inspect the converted markers
before saving. This option does not change your project traces.

### Inputs and optional pair mode

Use single-plane, 2D grayscale TIFFs and a CSV with `point,slice,X,Y` columns.
The supplied CSV's unnamed point column is accepted. Landmark IDs establish
correspondence; row order does not matter. Each adjacent pair needs at least
three distinct, non-collinear shared points. In serial mode, every image must
have landmarks and every CSV slice must have a corresponding image.

Coordinates must be **raw image pixels**, with X = column and Y = row. Use the
origin/indexing options if your data are bottom-left or one-based; do not enter
PyReconstruct's aligned micrometre coordinates directly.

For just two images, choose **Single fixed/moving pair (optional masks)**.
With the same CSV, select `_underwood.1.tif` as fixed, `_underwood.2.tif` as moving,
and slice numbers **1 / 2**. Leave both mask fields blank for this dataset, which
has no separate masks. For other data, supply both masks at their respective
image sizes, with integer labels and 0 as background. Masks are warped by the
landmark transform using nearest-neighbor sampling to preserve label IDs.
Mask inputs are available only in pair mode.

### Results and review

Serial runs create a new `serial_registration_…/` folder containing `images/`,
`previews/`, `coverage/`, `registered_landmarks.csv`, and `registration.json`.
Pair runs create `em_registration_…/` with `images/`, optional `masks/`,
`preview.png`, `coverage.tif`, `landmark_residuals.csv`, and `registration.json`.

Review the previews and full-resolution images. Fixed/reference is magenta and
moving/registered is green in the overlays. Then select **File → New → From
images…** and choose the TIFFs inside the new `images/` folder, using the
reference image's pixel size for calibration.

TPS can deform image and mask contours; serial registration may accumulate
drift. Small errors at the fitting landmarks do not establish accuracy elsewhere.
The plugin exports a new dataset and does not apply the nonlinear warp to an
existing project's affine alignment or vector ROIs. Source files and earlier
runs remain unchanged; cancellation or failure does not publish a partial run.

See the [full registration guide](https://github.com/KaramiMostafa/PyReconstruct_connector_tracking_plugin/blob/cellpose-custom-model/REGISTRATION.md)
for CSV examples, output definitions, and the Python API.

## Requirements for every operating system

| Requirement | Supported/recommended value |
|---|---|
| Python | **3.11** (do not use Python 3.14) |
| Environment manager | Miniconda, Anaconda, or Miniforge |
| Git | Recent Git with command-line access |
| RAM | 8 GB minimum; 16 GB or more recommended for Cellpose |
| Disk | Allow several GB for PyTorch, Qt, VTK, and model files |
| Repositories | Host, connector, and any installed algorithm-engine repositories |

GPU acceleration is optional. CPU mode is slower but is the easiest first
installation to verify. Install and test CPU mode before adding CUDA.

## macOS installation

**1. Install Miniconda.** This keeps the app separate from other Python software. If you already use Anaconda or Miniconda, skip the download. Otherwise, click **Apple menu → About This Mac**. If it says **Chip: Apple M…**, download the [Apple Silicon installer](https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-arm64.pkg). If it says **Processor: Intel**, use the [Intel Mac installer](https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-x86_64.pkg). Double-click the downloaded file and finish the installer.

**2. Open Terminal.** Press **Command + Space**, type **Terminal**, then press **Return**. Copy the following lines into that window. Press **Return** and wait for the prompt to come back. If a command reports an error, stop there. Do not paste the next block.

```bash
conda create --override-channels -c conda-forge -n pyreconstruct-custom python=3.11 pip git -y
conda activate pyreconstruct-custom
python --version
```

Only continue if you see **`(pyreconstruct-custom)`** and **`Python 3.11.x`**. If Terminal says `conda: command not found`, quit and reopen Terminal after installing Miniconda. If the environment already exists, run only the last two lines.

**3. Install the image-processing software.** Use **one** line, matching **About This Mac**:

**Apple chip (M1, M2, M3 or newer):**

```bash
conda run --no-capture-output -n pyreconstruct-custom python -m pip install torch==2.5.1 torchvision==0.20.1
```

**Intel chip:**

```bash
conda run --no-capture-output -n pyreconstruct-custom python -m pip install torch==2.2.2 torchvision==0.17.2
```

**4. Create a folder for the app:**

```bash
mkdir -p "$HOME/PyReconstruct-Lab"
cd "$HOME/PyReconstruct-Lab"
```

**Next: [Download the app and open it](#download-the-app-and-open-it).** Skip the Linux and Windows instructions.

## Linux installation

### Linux requirements

Git and the Qt/OpenGL runtime libraries are required. For Ubuntu/Debian:

```bash
sudo apt update
sudo apt install -y git libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0
```

Equivalent packages may have different names on Fedora, Rocky Linux, or other
distributions. A graphical desktop/X11 or Wayland session is required to show
the PyReconstruct interface.

### Install on Linux

```bash
mkdir -p ~/GitHub/pyreconstruct-custom
cd ~/GitHub/pyreconstruct-custom

git clone --branch cellpose-custom-model https://github.com/KaramiMostafa/PyReconstruct.git
git clone --branch cellpose-custom-model https://github.com/KaramiMostafa/PyReconstruct_connector_tracking_plugin.git
git clone https://github.com/KaramiMostafa/PyReconstruct_Tracking_PlugIn_Hungarian.git
git clone https://github.com/KaramiMostafa/PyReconstruct_Tracking_PlugIn_BayesianTransformer.git

conda create -n pyreconstruct-custom python=3.11 pip setuptools wheel -y
conda activate pyreconstruct-custom
python -m pip install --upgrade pip setuptools wheel
```

For a reliable CPU installation:

```bash
python -m pip install --index-url https://download.pytorch.org/whl/cpu \
  "torch==2.5.1" "torchvision==0.20.1"
```

Then install the application, tracking engines, and connector:

```bash
python -m pip install -e ./PyReconstruct
python -m pip install -e ./PyReconstruct_Tracking_PlugIn_Hungarian
python -m pip install -e ./PyReconstruct_Tracking_PlugIn_BayesianTransformer
python -m pip install -e ./PyReconstruct_connector_tracking_plugin
```

For NVIDIA GPU use, install the PyTorch 2.5.1 wheel matching the machine's
driver/CUDA support from the [official PyTorch selector](https://pytorch.org/get-started/locally/)
before installing the connector. Do not install a second PyTorch build over a
working CPU environment.

## Windows installation

**1. Install two items (64-bit Windows on Intel or AMD).** Download [Miniconda for Windows](https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86_64.exe), double-click it, and select **Just Me**. Skip Miniconda if you already have Anaconda or Miniconda. Install the [Microsoft Visual C++ x64 runtime](https://aka.ms/vc14/vc_redist.x64.exe) as well; Cellpose needs it. Your existing Python can stay.

**2. Open the right window.** Click **Start**, type **Anaconda Prompt**, and open it. Use **Anaconda Prompt**, not PowerShell or the Python window. Paste the following commands, press **Enter**, and wait for them to finish. Stop on an error.

```bat
conda create --override-channels -c conda-forge -n pyreconstruct-custom python=3.11 pip git -y
conda activate pyreconstruct-custom
python --version
```

Only continue if the prompt starts with **`(pyreconstruct-custom)`** and Python says **`3.11.x`**. If it still says **`(base)`**, do not install anything there. If the environment already exists, run only the last two lines above.

**3. Install the CPU version of PyTorch and create a local folder for the app.** You do not need a graphics card or CUDA.

```bat
conda run --no-capture-output -n pyreconstruct-custom python -m pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu
if not exist "%USERPROFILE%\PyReconstruct-Lab" mkdir "%USERPROFILE%\PyReconstruct-Lab"
cd /d "%USERPROFILE%\PyReconstruct-Lab"
```

**Next: download the app below.**

## Download the app and open it

**Mac and Windows:** stay in the same window and folder from the steps above. Paste this block **once**. These four downloads are the app and its plug-ins. Keep the folders together; you do not need to open or rename them.

```text
git clone --branch cellpose-custom-model https://github.com/KaramiMostafa/PyReconstruct.git
git clone --branch cellpose-custom-model https://github.com/KaramiMostafa/PyReconstruct_connector_tracking_plugin.git
git clone https://github.com/KaramiMostafa/PyReconstruct_Tracking_PlugIn_Hungarian.git
git clone https://github.com/KaramiMostafa/PyReconstruct_Tracking_PlugIn_BayesianTransformer.git
```

When all four are downloaded, install them together. The first install downloads large files and can take a while.

```text
conda run --no-capture-output -n pyreconstruct-custom python -m pip install -r PyReconstruct/requirements-custom-local.txt
```

After installation finishes without errors, run this check. It should print **Plug-ins ready**.

```text
cd PyReconstruct
python -c "import torch, torchvision, cellpose, PyReconstruct, pyrecon_connector, tracking_hungarian, tracking_BayesianTransformer; print('Plug-ins ready')"
```

Now type **`python -m PyReconstruct.run`** and press Enter. In the app, look for **Plug-In → Segmentation → Cellpose-SAM…**. If you cannot see it, use [Plug-In menu is missing](#plug-in-menu-is-missing). If installation failed, copy the **first error message** and the command above it when asking for help.

## Verify the installation

Run these checks while `pyreconstruct-custom` is activated:

```bash
python --version
python -c "import PyReconstruct; print(PyReconstruct.__file__)"
python -c "import pyrecon_connector; print(pyrecon_connector.__file__)"
python -c "import tracking_hungarian, tracking_BayesianTransformer; print('tracking engines OK')"
python -c "import torch, torchvision, cellpose; print(torch.__version__, torchvision.__version__)"
```

Expected results:

- Python reports `3.11.x`.
- The PyReconstruct and connector paths point into their cloned repositories;
  both tracking-engine imports succeed.
- PyTorch, torchvision, and Cellpose import without errors.

## Launch

**Every time after installation:** on a Mac open **Terminal**; on Windows open **Anaconda Prompt**. Paste these two lines. You do not need to find the four folders or reinstall anything. If you already had a working environment named `synapses`, use that name instead.

```bash
conda activate pyreconstruct-custom
python -m PyReconstruct.run
```

Alternatively, from the PyReconstruct repository:

```bash
python PyReconstruct/run.py
```

Open **Plug-In**. The first submenu should be
**⚠ Expert feedback (HIGH RISK)**, followed by Tracking, Segmentation,
Channels/overlays, and Multiplex mRNA mapping.

The multiplex mapper never changes the contour of an anchor mRNA ROI. It
copies each anchor shape and moves the complete contour with one translation
derived from its tracked DAPI identity. Any result that would cross the target
image boundary is skipped and reported rather than warped or clipped. Keep
**Replace previously generated mapped ROIs** enabled when rerunning after an
update; it replaces only generated mapped copies, not the anchor mRNA ROIs.

The multicolor linked-selection option works for both tracked DAPI and mapped
mRNA ROIs. Multiple mapped mRNA ROIs can be selected and assessed together in
the expert-feedback command. Selection colors are temporary; saved mapping
status remains green for accepted/high-confidence, orange for review, and red
for expert-rejected ROIs.

## Updating an existing installation

**Already have a working copy? Do not create a second environment or clone again.** Close the app. Open Terminal (Mac/Linux) or Anaconda Prompt (Windows). First go to the folder containing all four downloaded folders. For the beginner setup above, use `cd "$HOME/PyReconstruct-Lab"` on a Mac or `cd /d "%USERPROFILE%\PyReconstruct-Lab"` in Anaconda Prompt. If your lab originally used a folder called `GitHub`, go there instead. Activate your usual environment (replace `pyreconstruct-custom` with `synapses` if needed).

```bash
conda activate pyreconstruct-custom
git -C PyReconstruct switch cellpose-custom-model
git -C PyReconstruct pull --ff-only origin cellpose-custom-model
git -C PyReconstruct_connector_tracking_plugin switch cellpose-custom-model
git -C PyReconstruct_connector_tracking_plugin pull --ff-only origin cellpose-custom-model
git -C PyReconstruct_Tracking_PlugIn_Hungarian pull --ff-only origin main
git -C PyReconstruct_Tracking_PlugIn_BayesianTransformer pull --ff-only origin main
python -m pip install -r PyReconstruct/requirements-custom-local.txt
```

Then [open the app](#launch).

## Troubleshooting

### Plug-In menu is missing

Confirm both the branch and imported source path:

```bash
git -C PyReconstruct branch --show-current
python -c "import PyReconstruct; print(PyReconstruct.__file__)"
```

The branch must be `cellpose-custom-model`, and the path must point to the
clone—not an old package under `site-packages`.

### `No module named 'torchvision'`

Activate the correct environment and reinstall the connector:

```bash
conda activate pyreconstruct-custom
python -m pip install -e ./PyReconstruct_connector_tracking_plugin
```

### Windows `c10.dll` or `WinError 1114`

Install/repair the Microsoft Visual C++ x64 Redistributable, restart Windows,
activate the environment, and reinstall the matching CPU pair:

```bat
conda run -n pyreconstruct-custom python -m pip install --force-reinstall --no-deps torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu
```

### Qt reports an incompatible processor

On an Apple Silicon Mac, run `uname -m` and `python -c "import platform; print(platform.machine())"` in the activated environment. Both should report `arm64`. If they disagree, check that you used the Apple Silicon installer and are not running Terminal under Rosetta.

### Clean environment recreation

```bash
conda deactivate
conda env remove -n pyreconstruct-custom -y
```

This deletes the named software environment. Use it only if you intentionally want a fresh install. Then repeat the environment and install steps for your OS; don't download the four code folders again.

## Typical multiplex workflow

1. Open or create the image series.
2. Import separate DAPI and mRNA ROI folders, or segment them with distinct
   prefixes such as `dapi_` and `rna_`.
3. Track only DAPI ROIs. Keep **Only source object group** set to
   `multiplex_dapi`; this prevents anchor mRNA ROIs from entering tracking.
   Either tracker offers **Track within**:

   - **Whole sections** (default): track the entire field.
   - **Drawn or copied outlines on each section**: draw a closed area named
     `circle`. To reuse it, select it once, right-click → **Copy to sections…**,
     and enter a range (for example, `12-15`). You can also draw or adjust each
     section's outlines separately. Open tracking from **any section**, choose
     this mode, and check **Boundary object name** (`circle`, or your own name).
     **Nothing needs to stay selected.** Only cells inside at least one saved
     outline with that name on their section are eligible. Sections without one
     are skipped; for tracking you need eligible cells on at least two sections.
   - **Repeat current section's outline across the range**: if you have drawn
     just one boundary and want to reuse its aligned position everywhere *without
     making copies*, open tracking from the section containing it and enter its
     object name. This mode ignores outlines on the other sections.

   A cell is included when its **centroid** is inside or on the boundary. Only
   eligible cells are renamed. Automatic tracks stop at a missing/empty section;
   cells on the far side get new IDs. An explicit reviewed link can bridge a gap.
   **Estimate local tissue displacement** adjusts matching positions only; it
   does not warp contours, images, or your boundary. For severe distortion or
   repeated patterns, inspect the results and correct uncertain links before
   mapping mRNA. The Bayesian model without a checkpoint uses estimated links
   for training, not expert ground truth. Both trackers use a separate CPU
   worker in the customized Python installation. Stop during matching to
   discard the run; use series undo after writeback.
4. Click one or more tracked DAPI ROIs and move through sections to visually
   inspect the same highlighted cell IDs. Click an active ROI again to remove
   only that identity, or use deselect-all to clear the set. Configure this under
   **Plug-In → Tracking → Multicolor DAPI/mapped-RNA selection**.
5. For corrections, open **Plug-In → ⚠ Expert feedback → Open DAPI track-link
   review panel**. Leave it open, select a tracked DAPI ROI in the main viewer,
   add it to the panel, change sections, and add the other ROI. Two selected
   rows create one link; an incorrect batch of more than two rows forbids every
   selected cross-section combination.
6. Alternatively, rename one incorrectly identified tracked-DAPI ROI with the
   normal PyReconstruct trace editor. The rename automatically creates forced
   links to the new neighboring identity and forbidden links to the old one.
7. Re-run Hungarian or Bayesian tracking with **Apply saved expert feedback**
   enabled. The completion message reports how many constraints were evaluated
   and how many required a track change.
8. Map anchor mRNA ROIs through the reviewed DAPI tracks. Use
   `multiplex_tracked_dapi` as the tracked-DAPI group and
   `multiplex_rna_anchor` as the mRNA group. The default windows use anchors
   1, 6, 19, and 40; edit the targets for shorter projects such as sections
   1–20. A target range may include its anchor (for example `6:4-12`); the
   mapper skips the anchor itself and leaves other sections with observed mRNA untouched. Keep **Replace previously
   generated mapped ROIs** enabled when a rerun should replace earlier maps.
9. Review low-confidence mappings and record expert feedback carefully.
10. Optionally validate against independent expert ROIs and measure antibody
   intensity.

### Inspect cell intensities and export the series to Fiji

1. After tracking DAPI and mapping mRNA, open **Plug-In → Tracking → Explore cell intensities…**.
   In the separate window, choose the section and the **signal** to measure.
   If the antibody is in the project image, choose its channel (numbered from 0).
   If the project contains only DAPI images, click **Choose aligned TIFF…** and select that
   section’s antibody file. A single-channel TIFF uses channel 0, even if its filename
   contains `ch01` or `ch02`. Use the same pixel grid and alignment as the project.
2. Leave **Whole cell: observed mRNA, otherwise mapped** selected and click **Measure section**.
   Each dot is one outline’s mean pixel intensity. Hover to see the section, ROI ID, DAPI
   track ID when known, and mean; click to locate the outline in PyReconstruct. To measure
   nuclear signal instead, select **Tracked DAPI nuclei**. After any ROI edits, measure again.
3. The dotted upper cutoff defaults to the **median + 3 × scaled MAD** within that section,
   channel, and ROI layer. Adjust the multiplier without reloading the image. With fewer
   than five measurable cells or zero MAD, no cutoff is drawn. Above-cutoff cells are
   **candidates for review**, not confirmed positives. **Save plot…** writes a PNG;
   **Save CSV…** writes all cells, IDs, values, cutoff and flags. For older mapped traces
   or anchors, **Load mapping IDs…** accepts the same project's `multiplex_rna_mapping.csv`.
   The existing batch antibody report still uses a pooled cutoff; its labels can differ.
4. For Fiji, choose **Section → Export → Fiji ROI ZIPs per section…** and select an
   output directory. Open the resulting folder: `tracked_dapi/`, `observed_mrna/`,
   and `mapped_mrna/` each contain **one ZIP per section with ROIs of that type**.
   In Fiji open the same aligned source images in the same order (including any
   placeholder slice), then **ROI Manager → More → Open…** and choose the section ZIP.
   `index.csv` records source images, one-based stack positions, and original names.
   The ZIPs use source-image pixels, not additional display-only project transforms.
   No need to save individual cells. A new output folder is created for each export.

Feedback is stored beside the `.jser` in
`<series>.multiplex_feedback.json`. A wrong correction can affect many mapped
ROIs, so always verify both cell identities and section numbers.

The in-app Bayesian tracker uses bounded single-cell candidate matching. This
keeps its Bayesian embedding and uncertainty model while avoiding the
unbounded higher-order belief-propagation pass that can freeze PyReconstruct on
sections containing hundreds of ROIs.

## Development and commit messages

This customized branch follows [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/):

```text
type(scope): short description
```

Examples:

```text
feat(mapping): add displacement-field fallback
fix(cellpose): validate selected channel indexes
docs(install): clarify Windows DLL requirements
test(feedback): cover incorrect DAPI track links
```

Enable the repository's local commit-message hook once per clone:

```bash
git config core.hooksPath .githooks
```

GitHub Actions also validates every customized-branch commit. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the allowed format and breaking-change
syntax.

## Upstream documentation and citation

The upstream user guide is available in the
[PyReconstruct wiki](https://github.com/SynapseWeb/PyReconstruct/wiki).

If you use PyReconstruct in published work, cite:

```bibtex
@article{Chirillo2025,
  title = {{PyReconstruct}: {A} fully open-source, collaborative successor to {Reconstruct}},
  author = {Chirillo, Michael A. and Falco, Julian N. and Musslewhite, Michael D. and Lindsey, Larry F. and Harris, Kristen M.},
  journal = {Proceedings of the National Academy of Sciences},
  volume = {122},
  number = {31},
  pages = {e2505822122},
  year = {2025},
  doi = {10.1073/pnas.2505822122}
}
```

## License

PyReconstruct is distributed under the GNU GPL v3. See [license.md](license.md).
