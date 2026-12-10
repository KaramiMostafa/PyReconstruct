"""Shared options for both DAPI trackers; use the native trace tools for drawing/copying."""
MODES = ["Whole sections", "Selected outline across aligned sections", "Named outline on each section"]


def area_fields():
    return [
        ["Track within", (True, "combo", MODES, MODES[0])],
        ["Boundary name (per-section mode)", ("text", "tracking_area")],
        ["Use Closed Trace to draw a boundary. For different shapes, use the same name on each slice, "
         "or right-click a boundary → Copy to sections… and adjust the copies. Missing boundaries are skipped."],
        ["Motion correction", ("check", ("Estimate local tissue displacement between sections", True))],
    ]


def tracking_scope(section, mode, name):
    if mode == MODES[0]:
        return None
    if mode == MODES[2]:
        if not name.strip():
            raise ValueError("Enter the name of your per-section boundary.")
        return dict(mode="per_section", name=name.strip())
    selected = section.selected_traces
    if mode != MODES[1] or len(selected) != 1 or not selected[0].closed or selected[0].negative:
        raise ValueError("Select one closed, positive boundary with the Pointer before opening tracking.")
    trace = selected[0]
    return dict(mode="aligned", name=trace.name, points=section.tform.map(trace.points))


def publish_tracks(parent, save_all):
    from .plugin_task import run_task
    def work(worker):
        def dispatch(sn, operation):
            worker.status.emit(f"Saving reviewed tracks on section {sn}…")
            worker.on_ui(operation)
        save_all(dispatch)
    run_task(parent, "Saving tracks · series undo is available", work, cancellable=False)
