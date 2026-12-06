import json
import os
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    import yaml
except ModuleNotFoundError as error:
    if error.name != 'yaml':
        raise
    raise SystemExit(
        'PyYAML is not installed for this Python interpreter. '
        f'Run "{sys.executable}" -m pip install -r requirements.txt from the project directory.'
    ) from None


BACKGROUND = '#282a36'
SURFACE = '#44475a'
FOREGROUND = '#f8f8f2'
ACCENT = '#bd93f9'
GREEN = '#50fa7b'
RED = '#ff5555'


def settings_path():
    if sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA') or Path.home())
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return base / 'yaml-file-browser' / 'settings.json'


def load_settings():
    try:
        settings = json.loads(settings_path().read_text(encoding='utf-8'))
        return settings if isinstance(settings, dict) else {}
    except (OSError, UnicodeError, ValueError):
        return {}


def remembered_directory(key):
    directory = load_settings().get(key)
    return directory if isinstance(directory, str) and Path(directory).is_dir() else None


def remember_directory(key, directory):
    settings = load_settings()
    settings[key] = str(Path(directory).absolute())
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings), encoding='utf-8')
    except OSError:
        pass


class YamlFileList(list):
    def __init__(self):
        super().__init__()
        self.paths = []


def configure_theme(root):
    root.configure(background=BACKGROUND)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=BACKGROUND, foreground=FOREGROUND,
                    fieldbackground=SURFACE, bordercolor=SURFACE)
    style.configure('TEntry', fieldbackground=SURFACE, insertcolor=FOREGROUND,
                    padding=4)
    style.configure('TCombobox', fieldbackground=SURFACE, background=SURFACE,
                    arrowcolor=FOREGROUND, padding=4)
    style.map('TCombobox', fieldbackground=[('readonly', SURFACE)],
              foreground=[('readonly', FOREGROUND)],
              selectbackground=[('readonly', SURFACE)],
              selectforeground=[('readonly', FOREGROUND)])
    root.option_add('*TCombobox*Listbox.background', SURFACE)
    root.option_add('*TCombobox*Listbox.foreground', FOREGROUND)
    root.option_add('*TCombobox*Listbox.selectBackground', ACCENT)
    root.option_add('*TCombobox*Listbox.selectForeground', BACKGROUND)


def yaml_files(directory):
    paths = sorted(
        (path for path in Path(directory).iterdir()
         if path.is_file() and path.suffix.lower() in {'.yaml', '.yml'}),
        key=lambda path: path.name.casefold(),
    )
    files = YamlFileList()
    for path in paths:
        try:
            with path.open(encoding='utf-8-sig') as file:
                data = yaml.safe_load(file)
            game = data.get('game') if isinstance(data, dict) else None
        except (OSError, UnicodeError, yaml.YAMLError):
            game = None
        files.append(f'{path.name} ({game})' if isinstance(game, str) and game else path.name)
        files.paths.append(path)
    return files


def pool_documents(pools):
    documents = []
    for name, paths in pools:
        if not paths:
            raise ValueError(f'Pool "{name}" is empty.')
        document = {'name': name.title().title().replace(" ",""),
                    'descriptions': 'Random choice from the pool below', 'game': {}}
        for path in paths:
            with Path(path).open(encoding='utf-8-sig') as file:
                data = yaml.safe_load(file)
            game = data.get('game') if isinstance(data, dict) else None
            if not isinstance(game, str) or not game.strip():
                raise ValueError(f'{path}: expected a non-empty game name.')
            if game in document:
                raise ValueError(f'{path}: duplicate or reserved game name "{game}".')
            document['game'][game] = 1
            document[game] = data
        documents.append(document)
    if not documents:
        raise ValueError('Add at least one pool before generating YAML.')
    return documents


def select_directory(parent):
    initial = remembered_directory('open_directory')
    if not sys.platform.startswith('linux'):
        return filedialog.askdirectory(parent=parent, title='Choose a directory',
                                       initialdir=initial or '')

    kde = 'kde' in os.environ.get('XDG_CURRENT_DESKTOP', '').lower()
    tools = ('kdialog', 'zenity') if kde else ('zenity', 'kdialog')
    for tool in tools:
        executable = shutil.which(tool)
        if executable:
            args = ([executable, '--getexistingdirectory', initial or '.', '--title', 'Choose a directory']
                    if tool == 'kdialog' else
                    [executable, '--file-selection', '--directory', '--title=Choose a directory'])
            if tool == 'zenity' and initial:
                args.append(f'--filename={initial}{os.sep}')
            result = subprocess.run(args, capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.removesuffix('\n')
            if result.returncode == 1:
                return ''
            raise OSError(result.stderr.strip() or f'{tool} failed to open the directory picker')
    raise OSError('Install zenity or kdialog to select a directory')


def select_save_file(parent):
    initial = remembered_directory('save_directory')
    if not sys.platform.startswith('linux'):
        return filedialog.asksaveasfilename(parent=parent, defaultextension='.yaml',
                                           filetypes=[('YAML files', '*.yaml *.yml')],
                                           initialdir=initial or '')

    kde = 'kde' in os.environ.get('XDG_CURRENT_DESKTOP', '').lower()
    tools = ('kdialog', 'zenity') if kde else ('zenity', 'kdialog')
    for tool in tools:
        executable = shutil.which(tool)
        if executable:
            args = ([executable, '--getsavefilename', initial or '.', '*.yaml *.yml|YAML files',
                     '--title', 'Save YAML'] if tool == 'kdialog' else
                    [executable, '--file-selection', '--save', '--title=Save YAML',
                     '--file-filter=YAML files | *.yaml *.yml'])
            if tool == 'zenity' and initial:
                args.append(f'--filename={initial}{os.sep}')
            result = subprocess.run(args, capture_output=True, text=True)
            if result.returncode == 0:
                path = result.stdout.removesuffix('\n')
                if path and not Path(path).suffix:
                    path += '.yaml'
                return path
            if result.returncode == 1:
                return ''
            raise OSError(result.stderr.strip() or f'{tool} failed to open the save picker')
    raise OSError('Install zenity or kdialog to save a YAML file')


class Tooltip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.window = None
        self.timer = None
        widget.bind('<Enter>', self.schedule, add='+')
        widget.bind('<Leave>', self.hide, add='+')
        widget.bind('<Destroy>', self.hide, add='+')
        widget.bind('<ButtonPress>', self.hide, add='+')

    def schedule(self, event=None):
        self.hide()
        self.timer = self.widget.after(500, self.show)

    def show(self):
        self.timer = None
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height()
        self.window.wm_geometry(f'+{x}+{y}')
        tk.Label(self.window, text=self.text, bg=SURFACE, fg=FOREGROUND,
                 padx=6, pady=3).pack()

    def hide(self, event=None):
        if self.timer is not None:
            self.widget.after_cancel(self.timer)
            self.timer = None
        if self.window is not None:
            self.window.destroy()
            self.window = None


class Pool(ttk.Frame):
    def __init__(self, master, files):
        super().__init__(master, padding=(0, 0, 10, 0))
        self.files = files
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky='ew')
        header.columnconfigure(0, weight=1)
        self.name = ttk.Entry(header, width=12)
        self.name.insert(0, 'New Pool')
        self.name.grid(row=0, column=0, sticky='ew')
        self.paths = []
        button_style = dict(bg=SURFACE, activebackground=BACKGROUND,
                            activeforeground=FOREGROUND, relief=tk.FLAT,
                            highlightthickness=0, padx=6)
        for column, (symbol, color, command, tooltip) in enumerate((
            ('+', GREEN, self.add_file, 'Add YAML to pool'),
            ('✕', RED, self.remove_file, 'Remove YAML from Pool'),
            ('🗑', FOREGROUND, self.destroy, 'Delete Pool'),
        ), start=1):
            button = tk.Button(header, text=symbol, fg=color, command=command, **button_style)
            button.grid(row=0, column=column)
            Tooltip(button, tooltip)

        self.items = tk.Listbox(self, exportselection=False, bg=SURFACE, fg=FOREGROUND,
                                selectbackground=ACCENT, selectforeground=BACKGROUND,
                                relief=tk.FLAT, highlightthickness=0)
        self.items.grid(row=1, column=0, sticky='nsew', pady=(10, 0))

    def add_file(self):
        name = self.files.get()
        if name:
            self.paths.append(self.files.paths[self.files.current()])
            self.items.insert(tk.END, name)

    def remove_file(self):
        selection = self.items.curselection()
        if selection:
            del self.paths[selection[0]]
            self.items.delete(selection[0])


class Application(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=12)
        self.pack(fill=tk.BOTH, expand=True)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(3, weight=1)

        buttons = ttk.Frame(self)
        buttons.grid(row=0, column=0, sticky='w')
        button_style = dict(bg=SURFACE, fg=FOREGROUND, activebackground=BACKGROUND,
                            activeforeground=FOREGROUND, relief=tk.FLAT,
                            highlightthickness=0, padx=8, pady=4)
        tk.Button(buttons, text='Choose directory', command=self.choose_directory,
                  **button_style).grid(row=0, column=0)
        tk.Button(buttons, text='Add Pool', command=self.add_pool,
                  **button_style).grid(row=0, column=1, padx=(5, 0))
        self.directory_label = ttk.Label(self, text='No directory selected')
        self.directory_label.grid(row=1, column=0, columnspan=2, sticky='w', pady=(10, 5))

        self.files = ttk.Combobox(self, state='readonly')
        self.files.paths = []
        self.files.grid(row=0, column=1, sticky='ew', padx=(10, 0))
        self.pools = ttk.Frame(self)
        self.pools.grid(row=3, column=0, columnspan=2, sticky='nsew', pady=(10, 0))
        tk.Button(self, text='Generate YAML', command=self.generate_yaml,
                  **button_style).grid(row=4, column=0, columnspan=2, pady=(10, 0))
        self.add_pool()

    def add_pool(self):
        pool = Pool(self.pools, self.files)
        pool.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def choose_directory(self):
        try:
            directory = select_directory(self)
            if not directory:
                return
            files = yaml_files(directory)
        except OSError as error:
            messagebox.showerror('Cannot read directory', str(error), parent=self)
            return
        self.directory_label.configure(text=directory)
        self.files.paths = getattr(files, 'paths', [])
        self.files.configure(values=files)
        self.files.set(files[0] if files else '')
        remember_directory('open_directory', directory)

    def generate_yaml(self):
        try:
            documents = pool_documents([(pool.name.get(), pool.paths)
                                        for pool in self.pools.winfo_children()])
            output = yaml.safe_dump_all(documents, sort_keys=False, allow_unicode=True)
            path = select_save_file(self)
            if not path:
                return
            if any(Path(path).resolve() == Path(source).resolve()
                   for pool in self.pools.winfo_children() for source in pool.paths):
                raise ValueError('Choose an output file that is not used by a pool.')
            if (sys.platform.startswith('linux') and Path(path).exists() and
                    not messagebox.askyesno('Replace file?', f'{path} already exists. Replace it?', parent=self)):
                return
            with open(path, 'w', encoding='utf-8') as file:
                file.write(output)
            remember_directory('save_directory', Path(path).absolute().parent)
        except (OSError, UnicodeError, yaml.YAMLError, ValueError) as error:
            messagebox.showerror('Cannot generate YAML', str(error), parent=self)


def main():
    root = tk.Tk()
    root.title('YAML File Browser')
    icon = tk.PhotoImage(master=root, file=str(Path(__file__).with_name('icon.png')))
    root.iconphoto(True, icon)
    root.geometry('600x400')
    configure_theme(root)
    Application(root)
    root.mainloop()


if __name__ == '__main__':
    main()