from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from time import sleep
from typing import Callable
import threading


LogFn = Callable[[str], None]
ProgressFn = Callable[[int, int], None]


@dataclass
class BatchConfig:
    fcs_folder: Path
    layout_file: Path
    layout_output_folder: Path
    pdf_output_folder: Path
    save_layout: bool = True
    export_pdf: bool = True
    dry_run: bool = True


def discover_fcs_files(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.fcs"))


def run_fcsexpress_batch(
    config: BatchConfig,
    log: LogFn,
    update_progress: ProgressFn,
    stop_event: threading.Event,
) -> None:
    files = discover_fcs_files(config.fcs_folder)
    total = len(files)

    if total == 0:
        log(f"No .fcs files found in: {config.fcs_folder}")
        return

    log(f"Found {total} .fcs files")
    log(f"Layout template: {config.layout_file}")
    if config.save_layout:
        log(f"Layout output folder: {config.layout_output_folder}")
    if config.export_pdf:
        log(f"PDF output folder: {config.pdf_output_folder}")
    log(f"Mode: {'DRY RUN (no FCSEXpress automation)' if config.dry_run else 'LIVE'}")

    for index, fcs_file in enumerate(files, start=1):
        if stop_event.is_set():
            log("Stop requested. Exiting batch early.")
            break

        log(f"[{index}/{total}] Processing {fcs_file.name}")
        process_single_file(config, fcs_file, log)
        update_progress(index, total)

    log("Batch finished.")


def process_single_file(config: BatchConfig, fcs_file: Path, log: LogFn) -> None:
    if config.dry_run:
        # Simulate the work sequence so the GUI can be tested safely.
        sleep(0.4)
        if config.save_layout:
            layout_target = config.layout_output_folder / f"{fcs_file.stem}.fey"
            log(f"  -> Simulate save layout: {layout_target}")
            sleep(0.2)
        if config.export_pdf:
            pdf_target = config.pdf_output_folder / f"{fcs_file.stem}.pdf"
            log(f"  -> Simulate export PDF: {pdf_target}")
            sleep(0.2)
        return

    try:
        import pywinauto  # type: ignore  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "pywinauto is not installed in this venv. Install it with: pip install pywinauto"
        ) from exc

    # TODO: Replace this block with your real FCSEXpress 7 automation steps.
    # Suggested flow:
    # 1) Connect/start FCSEXpress 7 window.
    # 2) Open the .fcs file.
    # 3) Apply/import selected layout template.
    # 4) Save layout (.fey) and/or export PDF to output folder.
    # 5) Close or reset to the next file.
    log("  -> LIVE mode placeholder reached (implement pywinauto actions here)")
    sleep(0.5)

