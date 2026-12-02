"""Pure helpers for carrying tracked DAPI selections across sections."""

import colorsys

TRACKED_DAPI_GROUP = "multiplex_tracked_dapi"
DAPI_TRACE_TAG = "multiplex_dapi"
ANCHOR_RNA_TRACE_TAG = "multiplex_rna_anchor"
MAPPED_RNA_TRACE_TAG = "multiplex_mapped_rna"
RNA_TRACE_TAGS = {ANCHOR_RNA_TRACE_TAG, MAPPED_RNA_TRACE_TAG}
MAPPING_STATUS_TAGS = {
    "high_confidence",
    "review",
    "expert_approved",
    "expert_rejected",
    "expert_correct",
    "expert_incorrect",
}

# The first colors are hand-picked for strong separation on microscopy images.
# A golden-angle HSV fallback keeps the feature usable beyond this base palette.
LINKED_DAPI_PALETTE = (
    (180, 70, 255),   # purple
    (255, 140, 40),   # orange
    (30, 210, 230),   # cyan
    (110, 220, 70),   # green
    (245, 70, 180),   # magenta
    (255, 210, 45),   # gold
    (70, 125, 255),   # blue
    (245, 75, 75),    # red
    (35, 185, 145),   # teal
    (255, 135, 190),  # pink
    (180, 220, 50),   # yellow-green
    (175, 110, 55),   # brown
    (105, 80, 230),   # indigo
    (255, 105, 70),   # coral
    (80, 175, 255),   # sky blue
    (210, 95, 220),   # orchid
)


def is_dapi_trace(trace) -> bool:
    """Distinguish a DAPI trace from an RNA trace sharing an object name."""
    tags = {str(tag) for tag in getattr(trace, "tags", set())}
    if DAPI_TRACE_TAG in tags:
        return True
    return not bool(tags & RNA_TRACE_TAGS)


def is_tracked_dapi_trace(object_groups, trace) -> bool:
    """Return whether a trace belongs to a tracked-DAPI identity."""
    groups = object_groups.getObjectGroups(str(trace.name))
    return TRACKED_DAPI_GROUP in groups and is_dapi_trace(trace)


def is_mapped_rna_trace(trace) -> bool:
    """Return whether a trace is a generated mapped-mRNA ROI."""
    tags = {str(tag) for tag in getattr(trace, "tags", set())}
    if tags & {DAPI_TRACE_TAG, ANCHOR_RNA_TRACE_TAG} and MAPPED_RNA_TRACE_TAG not in tags:
        return False
    return MAPPED_RNA_TRACE_TAG in tags or str(trace.name).startswith("mapped_rna_")


def is_linkable_multiplex_trace(object_groups, trace) -> bool:
    """Allow persistent multicolor selection for tracked DAPI and mapped RNA."""
    return is_tracked_dapi_trace(object_groups, trace) or is_mapped_rna_trace(trace)


def is_multiplex_roi(object_groups, trace, kind: str) -> bool:
    """Classify multiplex traces by trace tags before ambiguous object groups."""
    name = str(trace.name).lower()
    tags = {str(value).lower() for value in getattr(trace, "tags", set())}
    groups = {
        str(value).lower() for value in object_groups.getObjectGroups(trace.name)
    }
    if kind == "rna":
        if (
            tags & {DAPI_TRACE_TAG, MAPPED_RNA_TRACE_TAG}
            and ANCHOR_RNA_TRACE_TAG not in tags
        ):
            return False
        return (
            ANCHOR_RNA_TRACE_TAG in tags
            or name.startswith("rna_")
            or ANCHOR_RNA_TRACE_TAG in groups
        )
    if kind == "dapi":
        if tags & RNA_TRACE_TAGS and DAPI_TRACE_TAG not in tags:
            return False
        return (
            DAPI_TRACE_TAG in tags
            or name.startswith(("dapi_", "cell_", "bt_cell_"))
            or bool(groups & {DAPI_TRACE_TAG, TRACKED_DAPI_GROUP})
        )
    if kind == "mapped":
        if (
            tags & {DAPI_TRACE_TAG, ANCHOR_RNA_TRACE_TAG}
            and MAPPED_RNA_TRACE_TAG not in tags
        ):
            return False
        return (
            MAPPED_RNA_TRACE_TAG in tags
            or name.startswith("mapped_rna_")
            or MAPPED_RNA_TRACE_TAG in groups
        )
    return False


def iter_review_rois(section):
    """Yield physical traces, not object names (RNA and DAPI can share an ID)."""
    groups = section.series.object_groups
    for contour in section.contours.values():
        for index, trace in enumerate(contour.traces):
            if not trace.closed or trace.negative or len(trace.points) < 3:
                continue
            if is_mapped_rna_trace(trace):
                layer = "mapped_mrna"
            elif is_multiplex_roi(groups, trace, "rna"):
                layer = "observed_mrna"
            elif is_tracked_dapi_trace(groups, trace):
                layer = "tracked_dapi"
            else:
                continue
            yield layer, index, trace


def visible_linked_traces(contours, name: str) -> list:
    """Return visible DAPI or mapped-RNA traces for a selected identity."""
    contour = contours.get(name)
    if contour is None:
        return []
    return [
        trace for trace in contour
        if not trace.hidden and (is_dapi_trace(trace) or is_mapped_rna_trace(trace))
    ]


def apply_mapped_feedback_style(trace, verdict: str) -> tuple[int, int, int]:
    """Apply the same saved green/red status used by a mapping rerun."""
    verdict = str(verdict)
    if verdict not in {"correct", "incorrect"}:
        raise ValueError("Mapped RNA feedback must be 'correct' or 'incorrect'.")
    trace.tags.difference_update(MAPPING_STATUS_TAGS)
    trace.tags.update({"expert_feedback_review", f"expert_{verdict}"})
    if verdict == "correct":
        trace.tags.add("expert_approved")
        trace.color = (40, 200, 100)
    else:
        trace.tags.add("expert_rejected")
        trace.color = (230, 60, 60)
    return trace.color


def next_linked_track_color(existing_colors) -> tuple[int, int, int]:
    """Return an unused, visually distinct color for another linked track."""
    used = {tuple(color) for color in existing_colors}
    for color in LINKED_DAPI_PALETTE:
        if color not in used:
            return color

    index = len(LINKED_DAPI_PALETTE)
    while True:
        hue = (index * 0.618033988749895) % 1.0
        rgb = colorsys.hsv_to_rgb(hue, 0.72, 1.0)
        color = tuple(round(channel * 255) for channel in rgb)
        if color not in used:
            return color
        index += 1


def update_linked_track_colors(
    track_colors: dict[str, tuple[int, int, int]],
    name: str,
    selected: bool,
):
    """Add/remove one linked identity and return its display color, if active."""
    name = str(name)
    if selected and name not in track_colors:
        track_colors[name] = next_linked_track_color(track_colors.values())
    elif not selected:
        track_colors.pop(name, None)
    return track_colors.get(name)


def rename_linked_track_color(
    track_colors: dict[str, tuple[int, int, int]],
    old_name: str,
    new_name: str,
):
    """Move a linked identity's display color after an expert ROI rename."""
    old_name, new_name = str(old_name), str(new_name)
    color = track_colors.pop(old_name, None)
    if color is not None and new_name not in track_colors:
        track_colors[new_name] = color
    return track_colors.get(new_name)
