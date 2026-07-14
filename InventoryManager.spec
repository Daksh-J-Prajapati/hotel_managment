# PyInstaller spec — builds the Inventory Manager desktop app.
# Cross-platform (datas use Python tuples, so no OS-specific ';' vs ':').
# Build:  pyinstaller InventoryManager.spec
# Output: dist/InventoryManager/  (folder containing InventoryManager[.exe])

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('inventory/seed_data.json', 'inventory'),
        ('inventory/assets/Orbitron.ttf', 'inventory/assets'),
        ('inventory/assets/Inter.ttf', 'inventory/assets'),
        ('inventory/assets/icon.png', 'inventory/assets'),
        ('inventory/assets/icon.ico', 'inventory/assets'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='InventoryManager',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,               # UPX often flags AV false-positives on Windows
    console=False,           # windowed app — no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='inventory/assets/icon.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='InventoryManager',
)
