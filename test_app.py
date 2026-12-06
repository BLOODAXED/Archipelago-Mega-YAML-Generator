import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

from app import (Application, Pool, Tooltip, load_settings, pool_documents, remember_directory,
                 remembered_directory, select_directory, select_save_file, yaml_files)


class DependencyTests(unittest.TestCase):
    def test_missing_pyyaml_reports_installation_instructions(self):
        result = subprocess.run(
            [sys.executable, '-S', str(Path(__file__).with_name('app.py'))],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('PyYAML', result.stderr)
        self.assertIn('-m pip install -r requirements.txt', result.stderr)
        self.assertNotIn('Traceback', result.stderr)


class YamlFilesTests(unittest.TestCase):
    def test_displays_game_and_handles_invalid_or_missing_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'a.yaml').write_text('game: "A: Game"\n', encoding='utf-8')
            (root / 'b.yml').write_text('name: Player\n', encoding='utf-8')
            (root / 'c.yaml').write_text('game: [broken\n', encoding='utf-8')
            (root / 'd.yml').write_text('game: [one, two]\n', encoding='utf-8')
            (root / 'e.yml').write_bytes(b'\xff')
            self.assertEqual(yaml_files(root), [
                'a.yaml (A: Game)', 'b.yml', 'c.yaml', 'd.yml', 'e.yml',
            ])

    def test_lists_yaml_files_only_in_selected_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('z.yml', 'A.YAML', 'ignored.txt'):
                (root / name).touch()
            (root / 'nested.yaml').mkdir()
            (root / 'nested.yaml' / 'inside.yml').touch()
            self.assertEqual(yaml_files(root), ['A.YAML', 'z.yml'])

    def test_empty_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(yaml_files(directory), [])

    def test_missing_directory_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(OSError):
                yaml_files(Path(directory) / 'missing')


class DirectorySelectionTests(unittest.TestCase):
    def setUp(self):
        patcher = patch('app.remember_directory')
        self.remember = patcher.start()
        self.addCleanup(patcher.stop)
    def test_cancel_keeps_existing_list(self):
        app = Mock()
        with patch('app.select_directory', return_value=''):
            Application.choose_directory(app)
        app.files.configure.assert_not_called()
        app.directory_label.configure.assert_not_called()

    def test_selection_replaces_list(self):
        app = Mock()
        with patch('app.select_directory', return_value='/chosen'), \
                patch('app.yaml_files', return_value=['a.yaml', 'b.yml']):
            Application.choose_directory(app)
        app.directory_label.configure.assert_called_once_with(text='/chosen')
        app.files.configure.assert_called_once_with(values=['a.yaml', 'b.yml'])
        app.files.set.assert_called_once_with('a.yaml')
        self.remember.assert_called_once_with('open_directory', '/chosen')

    def test_error_keeps_existing_list(self):
        app = Mock()
        with patch('app.select_directory', return_value='/missing'), \
                patch('app.yaml_files', side_effect=OSError('unavailable')), \
                patch('app.messagebox.showerror') as showerror:
            Application.choose_directory(app)
        showerror.assert_called_once()
        app.files.configure.assert_not_called()
        app.directory_label.configure.assert_not_called()


class TooltipTests(unittest.TestCase):
    def test_hover_schedules_and_leave_cancels_tooltip(self):
        widget = Mock()
        widget.after.return_value = 'timer'
        tooltip = Tooltip(widget, 'Add YAML to pool')
        tooltip.schedule()
        widget.after.assert_called_once_with(500, tooltip.show)
        tooltip.hide()
        widget.after_cancel.assert_called_once_with('timer')
        self.assertIsNone(tooltip.timer)

    @patch('app.tk.Label')
    @patch('app.tk.Toplevel')
    def test_show_and_hide_tooltip(self, toplevel, label):
        widget = Mock()
        widget.winfo_rootx.return_value = 10
        widget.winfo_rooty.return_value = 20
        widget.winfo_height.return_value = 30
        tooltip = Tooltip(widget, 'Delete Pool')
        tooltip.show()
        toplevel.return_value.wm_geometry.assert_called_once_with('+10+50')
        self.assertEqual(label.call_args.kwargs['text'], 'Delete Pool')
        tooltip.hide()
        toplevel.return_value.destroy.assert_called_once_with()
        self.assertIsNone(tooltip.window)


class PoolTests(unittest.TestCase):
    def test_add_selected_file(self):
        pool = Mock()
        pool.files.get.return_value = 'a.yaml'
        pool.files.paths = [Path('a.yaml')]
        pool.files.current.return_value = 0
        pool.paths = []
        Pool.add_file(pool)
        pool.items.insert.assert_called_once_with('end', 'a.yaml')
        self.assertEqual(pool.paths, [Path('a.yaml')])

    def test_add_without_selection_does_nothing(self):
        pool = Mock()
        pool.files.get.return_value = ''
        Pool.add_file(pool)
        pool.items.insert.assert_not_called()

    def test_remove_selected_item(self):
        pool = Mock()
        pool.items.curselection.return_value = (1,)
        pool.paths = ['first', 'second']
        Pool.remove_file(pool)
        pool.items.delete.assert_called_once_with(1)
        self.assertEqual(pool.paths, ['first'])

    def test_remove_without_selection_does_nothing(self):
        pool = Mock()
        pool.items.curselection.return_value = ()
        Pool.remove_file(pool)
        pool.items.delete.assert_not_called()


class GenerateYamlTests(unittest.TestCase):
    def setUp(self):
        patcher = patch('app.remember_directory')
        self.remember = patcher.start()
        self.addCleanup(patcher.stop)
    def test_multiple_pools_preserve_complete_source_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / 'one.yaml'
            second = Path(directory) / 'two.yaml'
            first.write_text('game: "A: Game"\nname: Player\noptions:\n  setting: 2\n', encoding='utf-8')
            second.write_text('game: Second\nitems: [one, two]\n', encoding='utf-8')
            documents = pool_documents([('Pool one', [first, second]), ('Pool two', [second])])
            output = yaml.safe_dump_all(documents, sort_keys=False, allow_unicode=True)
            self.assertIn('\n---\n', output)
            parsed = list(yaml.safe_load_all(output))
            self.assertEqual(parsed[0], {
                'name': 'PoolOne', 'descriptions': 'Random choice from the pool below',
                'game': {'A: Game': 1, 'Second': 1},
                'A: Game': {'game': 'A: Game', 'name': 'Player', 'options': {'setting': 2}},
                'Second': {'game': 'Second', 'items': ['one', 'two']},
            })
            self.assertEqual(parsed[1]['name'], 'PoolTwo')
            self.assertEqual(parsed[1]['game'], {'Second': 1})

    def test_pool_names_are_converted_to_pascal_case(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.yaml'
            path.write_text('game: Example\n', encoding='utf-8')
            names = ('my_pool-name', 'AlreadyPascalCase', 'éclair_2 café', 'Pool2')
            documents = pool_documents([(name, [path]) for name in names])
            self.assertEqual([document['name'] for document in documents],
                             ['MyPoolName', 'AlreadyPascalCase', 'Éclair2Café', 'Pool2'])

    def test_pool_names_must_start_with_a_letter(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.yaml'
            path.write_text('game: Example\n', encoding='utf-8')
            for name in ('', '   ', '123 Pool', '_-42pool'):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Pool name'):
                    pool_documents([(name, [path])])

    def test_invalid_pools_and_game_names(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.yaml'
            for content in ('name: Player', 'game: [one, two]', 'game: name'):
                path.write_text(content, encoding='utf-8')
                with self.subTest(content=content), self.assertRaises(ValueError):
                    pool_documents([('Pool', [path])])
            path.write_text('game: Example', encoding='utf-8')
            for pools in ([], [('Pool', [])], [('Pool', [path, path])]):
                with self.subTest(pools=pools), self.assertRaises(ValueError):
                    pool_documents(pools)

    def test_generation_saves_and_cancellation_does_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.yaml'
            source.write_text('game: Example\n', encoding='utf-8')
            output = Path(directory) / 'output.yaml'
            app = Mock()
            pool = Mock()
            pool.name.get.return_value = 'My pool'
            pool.paths = [source]
            app.pools.winfo_children.return_value = [pool]
            with patch('app.select_save_file', return_value=''):
                Application.generate_yaml(app)
            self.assertFalse(output.exists())
            with patch('app.select_save_file', return_value=str(output)):
                Application.generate_yaml(app)
            saved = yaml.safe_load(output.read_text(encoding='utf-8'))
            self.assertEqual(saved['game'], {'Example': 1})
            self.assertEqual(saved['name'], 'MyPool')
            self.remember.assert_called_once_with('save_directory', output.parent)
            with patch('app.select_save_file', return_value=str(source)), \
                    patch('app.messagebox.showerror') as error:
                Application.generate_yaml(app)
            error.assert_called_once()
            self.assertEqual(source.read_text(encoding='utf-8'), 'game: Example\n')

    def test_invalid_pool_name_does_not_open_picker_or_overwrite_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.yaml'
            source.write_text('game: Example\n', encoding='utf-8')
            output = Path(directory) / 'output.yaml'
            output.write_text('original', encoding='utf-8')
            app = Mock()
            pool = Mock()
            pool.name.get.return_value = '123 Pool'
            pool.paths = [source]
            app.pools.winfo_children.return_value = [pool]
            with patch('app.select_save_file') as picker, \
                    patch('app.messagebox.showerror') as error:
                Application.generate_yaml(app)
            picker.assert_not_called()
            error.assert_called_once()
            self.assertEqual(output.read_text(encoding='utf-8'), 'original')

    @patch('app.sys.platform', 'linux')
    def test_existing_output_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.yaml'
            source.write_text('game: Example\n', encoding='utf-8')
            output = Path(directory) / 'output.yaml'
            output.write_text('original', encoding='utf-8')
            app = Mock()
            pool = Mock()
            pool.name.get.return_value = 'Pool'
            pool.paths = [source]
            app.pools.winfo_children.return_value = [pool]
            with patch('app.select_save_file', return_value=str(output)), \
                    patch('app.messagebox.askyesno', return_value=False) as confirm:
                Application.generate_yaml(app)
            confirm.assert_called_once()
            self.assertEqual(output.read_text(encoding='utf-8'), 'original')


class NativePickerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch('app.settings_path', return_value=Path(self.temp.name) / 'settings.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_settings_persist_and_invalid_settings_fall_back(self):
        remember_directory('open_directory', self.temp.name)
        remember_directory('save_directory', self.temp.name)
        self.assertEqual(remembered_directory('open_directory'), self.temp.name)
        self.assertEqual(remembered_directory('save_directory'), self.temp.name)
        (Path(self.temp.name) / 'settings.json').write_text('{invalid', encoding='utf-8')
        self.assertEqual(load_settings(), {})
        self.assertIsNone(remembered_directory('open_directory'))
        remember_directory('open_directory', Path(self.temp.name) / 'missing')
        self.assertIsNone(remembered_directory('open_directory'))

    @patch('app.sys.platform', 'linux')
    @patch('app.os.environ', {'XDG_CURRENT_DESKTOP': 'GNOME'})
    @patch('app.shutil.which', side_effect=lambda name: '/usr/bin/' + name)
    @patch('app.subprocess.run')
    def test_zenity_receives_remembered_directories(self, run, which):
        remember_directory('open_directory', self.temp.name)
        remember_directory('save_directory', self.temp.name)
        run.return_value = Mock(returncode=1, stdout='', stderr='')
        select_directory(None)
        self.assertIn(f'--filename={self.temp.name}/', run.call_args.args[0])
        select_save_file(None)
        self.assertIn(f'--filename={self.temp.name}/', run.call_args.args[0])

    @patch('app.sys.platform', 'linux')
    @patch('app.os.environ', {'XDG_CURRENT_DESKTOP': 'KDE'})
    @patch('app.shutil.which', side_effect=lambda name: '/usr/bin/' + name)
    @patch('app.subprocess.run')
    def test_kdialog_receives_remembered_directories(self, run, which):
        remember_directory('open_directory', self.temp.name)
        remember_directory('save_directory', self.temp.name)
        run.return_value = Mock(returncode=1, stdout='', stderr='')
        select_directory(None)
        self.assertEqual(run.call_args.args[0][2], self.temp.name)
        select_save_file(None)
        self.assertEqual(run.call_args.args[0][2], self.temp.name)

    @patch('app.sys.platform', 'win32')
    @patch('app.filedialog.askdirectory', return_value='')
    @patch('app.filedialog.asksaveasfilename', return_value='')
    def test_native_dialogs_receive_remembered_directories(self, save, directory):
        remember_directory('open_directory', self.temp.name)
        remember_directory('save_directory', self.temp.name)
        select_directory(None)
        select_save_file(None)
        self.assertEqual(directory.call_args.kwargs['initialdir'], self.temp.name)
        self.assertEqual(save.call_args.kwargs['initialdir'], self.temp.name)
    @patch('app.sys.platform', 'linux')
    @patch('app.os.environ', {'XDG_CURRENT_DESKTOP': 'GNOME'})
    @patch('app.shutil.which', side_effect=lambda name: '/usr/bin/' + name)
    @patch('app.subprocess.run')
    def test_linux_save_picker_adds_extension(self, run, which):
        run.return_value = Mock(returncode=0, stdout='/chosen folder/output\n', stderr='')
        self.assertEqual(select_save_file(None), '/chosen folder/output.yaml')
        self.assertIn('--save', run.call_args.args[0])

    @patch('app.sys.platform', 'linux')
    @patch('app.os.environ', {'XDG_CURRENT_DESKTOP': 'KDE'})
    @patch('app.shutil.which', side_effect=lambda name: '/usr/bin/' + name)
    @patch('app.subprocess.run')
    def test_kde_save_picker_cancellation_and_error(self, run, which):
        run.return_value = Mock(returncode=1, stdout='', stderr='')
        self.assertEqual(select_save_file(None), '')
        self.assertIn('--getsavefilename', run.call_args.args[0])
        run.return_value = Mock(returncode=2, stdout='', stderr='picker failed')
        with self.assertRaisesRegex(OSError, 'picker failed'):
            select_save_file(None)

    @patch('app.sys.platform', 'win32')
    @patch('app.filedialog.asksaveasfilename', return_value='C:/output.yaml')
    def test_windows_save_picker(self, picker):
        self.assertEqual(select_save_file(None), 'C:/output.yaml')
    @patch('app.sys.platform', 'linux')
    @patch('app.os.environ', {'XDG_CURRENT_DESKTOP': 'GNOME'})
    @patch('app.shutil.which', side_effect=lambda name: '/usr/bin/' + name)
    @patch('app.subprocess.run')
    def test_linux_uses_desktop_picker(self, run, which):
        run.return_value = Mock(returncode=0, stdout='/chosen folder\n', stderr='')
        self.assertEqual(select_directory(None), '/chosen folder')
        self.assertEqual(run.call_args.args[0][0], '/usr/bin/zenity')

    @patch('app.sys.platform', 'linux')
    @patch('app.os.environ', {'XDG_CURRENT_DESKTOP': 'KDE'})
    @patch('app.shutil.which', side_effect=lambda name: '/usr/bin/' + name)
    @patch('app.subprocess.run')
    def test_kde_cancellation(self, run, which):
        run.return_value = Mock(returncode=1, stdout='', stderr='')
        self.assertEqual(select_directory(None), '')
        self.assertEqual(run.call_args.args[0][0], '/usr/bin/kdialog')

    @patch('app.sys.platform', 'linux')
    @patch('app.shutil.which', return_value=None)
    def test_missing_picker_reports_error(self, which):
        with self.assertRaises(OSError):
            select_directory(None)

    @patch('app.sys.platform', 'win32')
    @patch('app.filedialog.askdirectory', return_value='C:/chosen')
    def test_windows_uses_tk_native_dialog(self, picker):
        self.assertEqual(select_directory(None), 'C:/chosen')


if __name__ == '__main__':
    unittest.main()