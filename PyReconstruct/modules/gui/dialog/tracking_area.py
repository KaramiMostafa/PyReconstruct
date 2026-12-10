"""Shared options for both DAPI trackers; use the native trace tools for drawing/copying."""
WHOLE = "Whole sections"
DRAWN = "Drawn or copied outlines on each section"
REPEAT = "Repeat current section's outline across the range"


def area_fields(series):
    # Look up the two customary names in the existing index, even when the
    # currently displayed section has no boundary. Do not scan sections or ROIs.
    objects = series.data["objects"]
    name = "tracking_area" if "tracking_area" in objects and "circle" not in objects else "circle"
    return [
        ["Track within", (True, "combo", [WHOLE, DRAWN, REPEAT], WHOLE)],
        ["Boundary object name (for outlines only)", ("text", name)],
        ["Draw or copy closed outlines with the same name. Nothing needs to stay selected.\n"
         "Drawn or copied: use each section's own outlines; skip sections without one.\n"
         "Repeat: use one outline from the current section at the same aligned position on every section."],
        ["Motion correction", ("check", ("Estimate local tissue displacement between sections", True))],
    ]


def tracking_scope(section, mode, name):
    if mode == WHOLE:
        return None
    name = name.strip()
    if not name:
        raise ValueError("Enter the object name used for your outlines (for example, circle).")
    if mode == DRAWN:
        return dict(mode="per_section", name=name)
    if mode != REPEAT:
        raise ValueError("Unknown tracking area mode.")
    contour = section.contours.get(name)
    if not contour or len(contour) != 1 or not contour[0].closed or contour[0].negative:
        raise ValueError(f"To repeat '{name}', the current section ({section.n}) must contain exactly one "
                         "closed, positive outline with that name. For copies on individual sections, "
                         f"choose “{DRAWN}”.")
    return dict(mode="aligned", name=name, points=section.tform.map(contour[0].points))


def publish_tracks(parent, save_all):
    from .plugin_task import run_task
    def work(worker):
        def dispatch(sn, operation):
            worker.status.emit(f"Saving reviewed tracks on section {sn}…")
            worker.on_ui(operation)
        save_all(dispatch)
    run_task(parent, "Saving tracks · series undo is available", work, cancellable=False)
