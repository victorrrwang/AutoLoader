# FcsExpress AutoLoader (Tkinter + venv)

This folder now contains a minimal GUI launcher example for your FCSEXpress batch workflow.

## 1) Create and activate virtual environment

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

## 2) Run the GUI

```bash
python app.py
```

## Notes

- The app uses a background thread so the GUI stays responsive.
- `Dry run` is on by default to safely test the workflow without controlling FCSEXpress.
- Put your real `pywinauto` logic in `automation.py` inside `process_single_file`.
- Built-in profiles are included: `Production`, `Research`, `Training`.
- The UI has separate path fields for `Layout output` and `PDF output`.
- Edit profile defaults in `PROFILE_DEFAULTS` in `app.py` to match your real institute paths (including separate layout/PDF output folders).

## Optional: install pywinauto in this venv

```bash
pip install pywinauto
```
