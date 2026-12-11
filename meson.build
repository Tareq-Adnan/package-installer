project(
  'package-installer',
  version: '1.0.0',
  license: 'GPL-3.0-or-later',
  meson_version: '>= 0.60.0',
)

i18n = import('i18n')
python = import('python')
py_inst = python.find_installation('python3', required: true)

py_inst.install_sources(
  [
    'package_installer/__init__.py',
    'package_installer/apt_backend.py',
    'package_installer/constants.py',
    'package_installer/deb_inspector.py',
    'package_installer/i18n.py',
    'package_installer/main.py',
    'package_installer/mime_helper.py',
    'package_installer/theme.py',
    'package_installer/widgets.py',
    'package_installer/window.py',
  ],
  pure: true,
  subdir: 'package_installer',
)

test(
  'unittest',
  py_inst,
  args: [
    '-m',
    'unittest',
    'discover',
    '-s',
    meson.project_source_root() / 'tests',
    '-t',
    meson.project_source_root(),
    '-v',
  ],
  env: {'PYTHONPATH': meson.project_source_root()},
  workdir: meson.project_source_root(),
)

configure_file(
  input: 'scripts/package-installer.in',
  output: 'package-installer',
  configuration: {'PYTHON': py_inst.full_path()},
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

subdir('data')
subdir('po')
