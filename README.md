agy --conversation=214814e6-22e0-48e7-8b78-4c1973e45205

# Data Science (Spatial Pertanahan Nasional)

This project contains Jupyter Notebooks (`.ipynb`), clustering deliverables, and an interactive Streamlit dashboard (`dashboard/app.py`). Both `environment.yml` and `requirements.txt` are **cross-platform (macOS, Windows, and Linux / Streamlit Community Cloud)** so every team member uses the exact same setup file and commands.

## 🚀 Getting Started

Choose **Option A** if you use Anaconda/Miniconda, or **Option B** if you prefer standard Python virtual environments (`venv`) and `pip`.

### Option A: Setup with Conda (Recommended)

Use this single file on **macOS, Windows, or Linux** — no OS-specific file needed:

1. **Clone or download** this repository to your local machine.
2. Open your terminal / Anaconda Prompt and navigate to the project root directory.
3. Create the environment from `environment.yml`:
   ```bash
   conda env create -f environment.yml
   ```
4. Activate the environment:
   ```bash
   conda activate ds-ugm
   ```

---

### Option B: Setup with Pip & venv

1. **Clone or download** this repository to your local machine.
2. Open your terminal and navigate to the project root directory.
3. Create a fresh virtual environment (`python` on Windows or `python3` on macOS/Linux):
   ```bash
   python -m venv .venv
   ```
4. Activate the environment:
   - **macOS / Linux:**
     ```bash
     source .venv/bin/activate
     ```
   - **Windows (Command Prompt):**
     ```cmd
     .venv\Scripts\activate.bat
     ```
   - **Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
5. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## 📊 Running the Interactive Dashboard

After activating your environment (`conda activate ds-ugm` or `.venv`), run:

```bash
streamlit run dashboard/app.py
```

### Deploying to Streamlit Community Cloud

1. Push your branch to GitHub (`git push -u origin <branch>`).
2. In Streamlit Community Cloud, set **Main file path** to `dashboard/app.py`.
3. Streamlit Cloud automatically installs dependencies from the cross-platform `requirements.txt`.

---

## 📓 Running Notebooks

Launch Jupyter Lab:

```bash
jupyter lab
```

When you open `pre_processing/master.ipynb` or `modeling/clustering.ipynb`, ensure the kernel in the top-right corner matches `ds-ugm` (or your `.venv`).

---

## 🛠️ Maintaining Environment Configs (For Developers)

Do **not** overwrite `environment.yml` or `requirements.txt` with raw `conda env export` or `pip freeze` outputs, as those include OS-specific packages (such as `pywin32`, `vc14_runtime`, or `prefix:`) that break cross-platform installs and Linux cloud builds. Instead, add only top-level packages directly to both `environment.yml` and `requirements.txt`.
