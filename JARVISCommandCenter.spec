# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['desktop/app.py'],
    pathex=['.'],
    binaries=[],
    datas=[('docs', 'docs'), ('README.md', '.'), ('benchmarks/results/latest.json', 'benchmarks/results')],
    hiddenimports=['serial.tools.list_ports', 'api.server', 'core.knowledge', 'core.deterministic', 'core.presentation', 'core.markdown_render', 'web_intelligence'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['anthropic', 'pytest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JARVISCommandCenter',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JARVISCommandCenter',
)
