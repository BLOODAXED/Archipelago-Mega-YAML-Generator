# YAML File Browser

With Python 3.9 and Tkinter installed, install the dependencies and run the app from the project directory:

```sh
python3 -m pip install -r requirements.txt
python3 app.py
```

Use the same Python interpreter for both commands. If using a virtual environment or an IDE, install the requirements in the interpreter selected to run the app. On systems that restrict system-wide pip installs, create and activate a virtual environment first (`python3 -m venv .venv`, then `source .venv/bin/activate` on Linux/macOS or `.venv\Scripts\activate` on Windows).

Choose a directory to see its `.yaml` and `.yml` files. Only files directly inside the selected directory are listed. The dropdown shows each file's `game` value when available; files with missing or unreadable values show only their filename.

Add YAML files to each pool, then select **Generate YAML** to choose where to save the generated file. Each nonempty pool becomes a separate YAML document. Each source must contain a distinct, nonempty string `game` value within its pool.

On Linux, install `zenity` or `kdialog` to use the desktop directory and save dialogs. Windows and macOS use their native dialogs through Tkinter.

The directory and save dialogs remember their last successfully used folders between launches. If a folder is no longer available, the dialog uses its default location.

When bundling with PyInstaller, include the window icon with `--add-data "icon.png:."`.

Run the tests with `python3 -m unittest`.