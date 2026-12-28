def run_step(step, folder, handlers):
    """Run one step of the chain."""
    log = folder / f"{step.name}.log"
    for attempt in range(3):  # retry twice
        rc = handlers[step.type](step, log)
        if rc == 0:
            return True
    return False
