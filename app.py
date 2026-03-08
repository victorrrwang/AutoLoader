from __future__ import annotations

from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, TypedDict

from automation import BatchConfig, run_fcsexpress_batch


class ProfileDefaults(TypedDict):
    fcs_folder: str
    layout_file: str
    layout_output_folder: str
    pdf_output_folder: str
    save_layout: bool
    export_pdf: bool
    dry_run: bool


# Edit these presets to match your institute's real folders/layout files.
PROFILE_DEFAULTS: dict[str, ProfileDefaults] = {
    "Production": {
        "fcs_folder": r"C:\FCSExpress\Production\Input",
        "layout_file": r"C:\FCSExpress\Layouts\production.fey",
        "layout_output_folder": r"C:\FCSExpress\Production\LayoutOutput",
        "pdf_output_folder": r"C:\FCSExpress\Production\PdfOutput",
        "save_layout": True,
        "export_pdf": True,
        "dry_run": False,
    },
    "Research": {
        "fcs_folder": r"C:\FCSExpress\Research\Input",
        "layout_file": r"C:\FCSExpress\Layouts\research.fey",
        "layout_output_folder": r"C:\FCSExpress\Research\LayoutOutput",
        "pdf_output_folder": r"C:\FCSExpress\Research\PdfOutput",
        "save_layout": True,
        "export_pdf": True,
        "dry_run": True,
    },
    "Training": {
        "fcs_folder": r"C:\FCSExpress\Training\Input",
        "layout_file": r"C:\FCSExpress\Layouts\training.fey",
        "layout_output_folder": r"C:\FCSExpress\Training\LayoutOutput",
        "pdf_output_folder": r"C:\FCSExpress\Training\PdfOutput",
        "save_layout": False,
        "export_pdf": True,
        "dry_run": True,
    },
}


class AutoLauncherApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FcsExpress AutoLoader")
        self.root.geometry("780x560")
        self.root.minsize(720, 500)

        self.profile_var = tk.StringVar(value="Production")
        self.fcs_folder_var = tk.StringVar()
        self.layout_file_var = tk.StringVar()
        self.layout_output_folder_var = tk.StringVar()
        self.pdf_output_folder_var = tk.StringVar()
        self.save_layout_var = tk.BooleanVar(value=True)
        self.export_pdf_var = tk.BooleanVar(value=True)
        self.dry_run_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Idle")
        self.progress_var = tk.DoubleVar(value=0.0)

        self.queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.worker_thread: threading.Thread | None = None
        self.stop_event = threading.Event()

        self._build_ui()
        self.apply_profile(log=False)
        self.root.after(100, self._process_queue)

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        form = ttk.LabelFrame(main, text="Batch Settings", padding=10)
        form.pack(fill=tk.X)

        ttk.Label(form, text="Profile", width=12).grid(row=0, column=0, sticky="w", pady=4)
        profile_buttons = ttk.Frame(form)
        profile_buttons.grid(row=0, column=1, columnspan=2, sticky="w", pady=4, padx=(8, 0))
        for name in PROFILE_DEFAULTS:
            ttk.Radiobutton(
                profile_buttons,
                text=name,
                variable=self.profile_var,
                value=name,
                command=self.apply_profile,
            ).pack(side=tk.LEFT, padx=(0, 12))

        self._path_row(form, 1, "FCS folder", self.fcs_folder_var, self._pick_fcs_folder, is_file=False)
        self._path_row(form, 2, "Layout file", self.layout_file_var, self._pick_layout_file, is_file=True)
        self._path_row(
            form,
            3,
            "Layout output",
            self.layout_output_folder_var,
            self._pick_layout_output_folder,
            is_file=False,
        )
        self._path_row(
            form,
            4,
            "PDF output",
            self.pdf_output_folder_var,
            self._pick_pdf_output_folder,
            is_file=False,
        )

        options = ttk.Frame(form)
        options.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Checkbutton(options, text="Save layout (.fey)", variable=self.save_layout_var).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(options, text="Export PDF", variable=self.export_pdf_var).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(options, text="Dry run (safe test mode)", variable=self.dry_run_var).pack(side=tk.LEFT)

        controls = ttk.Frame(main, padding=(0, 10, 0, 6))
        controls.pack(fill=tk.X)
        self.start_btn = ttk.Button(controls, text="Start Batch", command=self.start_batch)
        self.start_btn.pack(side=tk.LEFT)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self.stop_batch, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(controls, textvariable=self.status_var).pack(side=tk.RIGHT)

        self.progress = ttk.Progressbar(main, variable=self.progress_var, maximum=100, mode="determinate")
        self.progress.pack(fill=tk.X, pady=(0, 10))

        log_box = ttk.LabelFrame(main, text="Run Log", padding=8)
        log_box.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_box, height=14, wrap="word", state=tk.DISABLED)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll = ttk.Scrollbar(log_box, orient=tk.VERTICAL, command=self.log_text.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=scroll.set)

        for i in range(3):
            form.columnconfigure(i, weight=1 if i == 1 else 0)

    def _path_row(
        self,
        parent: ttk.Frame,
        row: int,
        label: str,
        var: tk.StringVar,
        pick_cmd: Callable[[], None],
        is_file: bool,
    ) -> None:
        ttk.Label(parent, text=label, width=12).grid(row=row, column=0, sticky="w", pady=4)
        entry = ttk.Entry(parent, textvariable=var)
        entry.grid(row=row, column=1, sticky="ew", pady=4, padx=(8, 8))
        browse_label = "Browse file" if is_file else "Browse folder"
        ttk.Button(parent, text=browse_label, command=pick_cmd).grid(row=row, column=2, sticky="e", pady=4)

    def _pick_fcs_folder(self) -> None:
        path = filedialog.askdirectory(title="Select folder containing .fcs files")
        if path:
            self.fcs_folder_var.set(path)

    def _pick_layout_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select layout template file",
            filetypes=[("FCS Express Layout", "*.fey"), ("All files", "*.*")],
        )
        if path:
            self.layout_file_var.set(path)

    def _pick_layout_output_folder(self) -> None:
        path = filedialog.askdirectory(title="Select layout output folder")
        if path:
            self.layout_output_folder_var.set(path)

    def _pick_pdf_output_folder(self) -> None:
        path = filedialog.askdirectory(title="Select PDF export folder")
        if path:
            self.pdf_output_folder_var.set(path)

    def apply_profile(self, log: bool = True) -> None:
        profile_name = self.profile_var.get().strip()
        profile = PROFILE_DEFAULTS.get(profile_name)
        if not profile:
            return

        self.fcs_folder_var.set(profile["fcs_folder"])
        self.layout_file_var.set(profile["layout_file"])
        self.layout_output_folder_var.set(profile["layout_output_folder"])
        self.pdf_output_folder_var.set(profile["pdf_output_folder"])
        self.save_layout_var.set(profile["save_layout"])
        self.export_pdf_var.set(profile["export_pdf"])
        self.dry_run_var.set(profile["dry_run"])

        if log:
            self._log(f"Applied profile: {profile_name}")

    def start_batch(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            return

        fcs_folder = Path(self.fcs_folder_var.get().strip())
        layout_file = Path(self.layout_file_var.get().strip())
        layout_output_folder = Path(self.layout_output_folder_var.get().strip())
        pdf_output_folder = Path(self.pdf_output_folder_var.get().strip())

        if not fcs_folder.is_dir():
            messagebox.showerror("Invalid input", "FCS folder does not exist.")
            return
        if not layout_file.is_file():
            messagebox.showerror("Invalid input", "Layout file does not exist.")
            return
        if not (self.save_layout_var.get() or self.export_pdf_var.get()):
            messagebox.showerror("Invalid input", "Enable at least one output option.")
            return
        if self.save_layout_var.get() and not layout_output_folder.is_dir():
            messagebox.showerror("Invalid input", "Layout output folder does not exist.")
            return
        if self.export_pdf_var.get() and not pdf_output_folder.is_dir():
            messagebox.showerror("Invalid input", "PDF output folder does not exist.")
            return

        self.stop_event.clear()
        self.progress_var.set(0.0)
        self.status_var.set("Running...")
        self._set_running_state(True)
        self._log("Starting batch...")

        config = BatchConfig(
            fcs_folder=fcs_folder,
            layout_file=layout_file,
            layout_output_folder=layout_output_folder,
            pdf_output_folder=pdf_output_folder,
            save_layout=self.save_layout_var.get(),
            export_pdf=self.export_pdf_var.get(),
            dry_run=self.dry_run_var.get(),
        )

        self.worker_thread = threading.Thread(target=self._worker, args=(config,), daemon=True)
        self.worker_thread.start()

    def stop_batch(self) -> None:
        self.stop_event.set()
        self.status_var.set("Stopping...")
        self._log("Stop requested by user.")

    def _worker(self, config: BatchConfig) -> None:
        try:
            run_fcsexpress_batch(
                config=config,
                log=lambda msg: self.queue.put(("log", msg)),
                update_progress=lambda done, total: self.queue.put(("progress", (done, total))),
                stop_event=self.stop_event,
            )
            self.queue.put(("done", None))
        except Exception as exc:
            self.queue.put(("error", str(exc)))

    def _process_queue(self) -> None:
        while True:
            try:
                kind, payload = self.queue.get_nowait()
            except queue.Empty:
                break

            if kind == "log":
                self._log(str(payload))
            elif kind == "progress":
                done, total = payload  # type: ignore[misc]
                pct = (done / total) * 100 if total else 0
                self.progress_var.set(pct)
                self.status_var.set(f"Running... {done}/{total}")
            elif kind == "done":
                self.status_var.set("Completed")
                self._set_running_state(False)
            elif kind == "error":
                self.status_var.set("Error")
                self._set_running_state(False)
                self._log(f"ERROR: {payload}")
                messagebox.showerror("Batch Error", str(payload))

        self.root.after(100, self._process_queue)

    def _set_running_state(self, running: bool) -> None:
        self.start_btn.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.stop_btn.configure(state=tk.NORMAL if running else tk.DISABLED)

    def _log(self, message: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)


def main() -> None:
    root = tk.Tk()
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    app = AutoLauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
