# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=[],
    datas=[("locales", "locales")],
    hiddenimports=["Crypto.Cipher.AES", "bambu_local", "i18n"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FilamentManager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="FilamentManager",
)
app = BUNDLE(
    coll,
    name="FilamentManager.app",
    icon=None,
    bundle_identifier="com.hasturo.filamentmanager",
    info_plist={
        "CFBundleName": "Filament Manager lokal",
        "CFBundleDisplayName": "Filament Manager lokal",
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "11.0",
    },
)
