# -*- mode: python ; coding: utf-8 -*-
"""打包配置：无控制台窗口的窗口程序。

    python -m PyInstaller --noconfirm Player.spec

产物是 onedir 形式（dist/纯净播放器/纯净播放器.exe），不会在启动时解压到临时目录，
所以既没有黑窗一闪，也不受系统 TEMP 权限影响，冷启动也更快。整个文件夹一起分发即可。
"""
from PyInstaller.utils.hooks import collect_submodules

# mutagen 各格式模块都是按需导入，静态分析看不到，必须显式声明
hiddenimports = collect_submodules("mutagen")

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 只保留播放器真正用到的 Qt 模块，其余裁掉以减小体积。
    # 注意：QtNetwork / QtSvg / QtOpenGL / QtXml 是 shiboken 与 QtWidgets 的硬依赖，
    # 一旦排除就会在 import 时抛 "libshiboken: could not import module"。
    excludes=[
        "tkinter",
        "unittest",
        "pydoc_data",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtQuick",
        "PySide6.QtQuick3D",
        "PySide6.QtQml",
        "PySide6.Qt3DCore",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtBluetooth",
        "PySide6.QtNfc",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.QtSql",
        "PySide6.QtTest",
        "PySide6.QtDesigner",
        "PySide6.QtHelp",
        "PySide6.QtUiTools",
        "PySide6.QtDBus",
        "PySide6.QtStateMachine",
        "matplotlib",
        "numpy",
        "scipy",
        "pandas",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="纯净播放器",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,            # ← 关键：窗口程序，不分配控制台
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=["icon.ico"],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="纯净播放器",
)
