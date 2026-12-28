# -*- mode: python ; coding: utf-8 -*-

import os
from PyInstaller.utils.hooks import collect_submodules


EXCLUDED_MODULES = [
    # Ungenutzte Python-Standardmodule / Build- & Web-Pakete
    'tkinter',
    '_tkinter',
    'unittest',
    'pydoc',
    'doctest',
    'pdb',
    'test',
    'setuptools',
    'pkg_resources',
    'wheel',
    'pip',
    'distutils',
    'lib2to3',
    'sqlite3',
    'xmlrpc',
    'ftplib',
    'imaplib',
    'poplib',
    'smtplib',
    'telnetlib',
    'turtle',
    'turtledemo',
    'venv',
    'ensurepip',
    'idlelib',
    'curses',
    'web',
    'fastapi',
    'uvicorn',
    'starlette',
    'pydantic',
    'anyio',
    'h11',
    'httptools',
    'websockets',
    'watchfiles',
    # Ungenutzte PySide6-Module (verwendet werden: QtCore, QtGui, QtWidgets, QtNetwork, QtMultimedia)
    'PySide6.QtWebEngineCore',
    'PySide6.QtWebEngineWidgets',
    'PySide6.QtWebEngineQuick',
    'PySide6.QtQml',
    'PySide6.QtQuick',
    'PySide6.QtQuickWidgets',
    'PySide6.QtQuickControls2',
    'PySide6.QtQuick3D',
    'PySide6.Qt3DCore',
    'PySide6.Qt3DRender',
    'PySide6.Qt3DInput',
    'PySide6.Qt3DLogic',
    'PySide6.Qt3DExtras',
    'PySide6.Qt3DAnimation',
    'PySide6.QtSql',
    'PySide6.QtTest',
    'PySide6.QtSvg',
    'PySide6.QtSvgWidgets',
    'PySide6.QtPdf',
    'PySide6.QtPdfWidgets',
    'PySide6.QtOpenGL',
    'PySide6.QtOpenGLWidgets',
    'PySide6.QtPrintSupport',
    'PySide6.QtDesigner',
    'PySide6.QtHelp',
    'PySide6.QtCharts',
    'PySide6.QtGraphs',
    'PySide6.QtDataVisualization',
    'PySide6.QtBluetooth',
    'PySide6.QtNfc',
    'PySide6.QtPositioning',
    'PySide6.QtLocation',
    'PySide6.QtSensors',
    'PySide6.QtSerialPort',
    'PySide6.QtSerialBus',
    'PySide6.QtSpatialAudio',
    'PySide6.QtStateMachine',
    'PySide6.QtTextToSpeech',
    'PySide6.QtWebChannel',
    'PySide6.QtWebSockets',
    'PySide6.QtRemoteObjects',
    'PySide6.QtScxml',
    'PySide6.QtHttpServer',
    'PySide6.QtNetworkAuth',
    'PySide6.QtXml',
    'PySide6.QtDBus',
    'PySide6.QtUiTools',
    'PySide6.QtMultimediaWidgets',
    'PySide6.QtConcurrent',
]

DROPPED_DLL_BASENAMES = {
    'opengl32sw.dll',
    'd3dcompiler_47.dll',
    'dxcompiler.dll',
    'dxil.dll',
    'qt6pdf.dll',
    'qt6quick.dll',
    'qt6quickcontrols2.dll',
    'qt6quicktemplates2.dll',
    'qt6qml.dll',
    'qt6qmlmodels.dll',
    'qt6qmlmeta.dll',
    'qt6qmlworkerscript.dll',
    'qt6shadertools.dll',
    'qt6opengl.dll',
    'qt6openglwidgets.dll',
    'qt6svg.dll',
    'qt6svgwidgets.dll',
    'qt6virtualkeyboard.dll',
    'qt6designer.dll',
    'qt6sql.dll',
    'qt6printsupport.dll',
    'qt6multimediawidgets.dll',
    'qt6spatialaudio.dll',
    'qt6dbus.dll',
    'qt6test.dll',
    'qt6xml.dll',
    'qt6websockets.dll',
    'qt6webchannel.dll',
    'qt6networkauth.dll',
    'qt6concurrent.dll',
    # Ungenutzte imageformats-Plugins
    'qpdf.dll',
    'qtiff.dll',
    'qwebp.dll',
    'qgif.dll',
    'qwbmp.dll',
    'qicns.dll',
    'qtga.dll',
    'qsvg.dll',
    'qsvgicon.dll',
}

DROPPED_PLUGIN_DIRS = (
    '/plugins/qmltooling/',
    '/plugins/sceneparsers/',
    '/plugins/renderers/',
    '/plugins/geometryloaders/',
    '/plugins/assetimporters/',
    '/plugins/sqldrivers/',
    '/plugins/position/',
    '/plugins/sensors/',
    '/plugins/texttospeech/',
    '/plugins/webview/',
    '/plugins/printsupport/',
    '/plugins/iconengines/',
    '/plugins/generic/',
    '/plugins/networkinformation/',
)

KEPT_TRANSLATIONS = {'qtbase_de.qm', 'qtbase_en.qm'}


def _keep_toc_entry(dest: str, src: str) -> bool:
    norm_dest = dest.replace('\\', '/').lower()
    norm_src = (src or '').replace('\\', '/').lower()
    base = os.path.basename(norm_dest)

    if base in DROPPED_DLL_BASENAMES:
        return False

    for marker in DROPPED_PLUGIN_DIRS:
        if marker in norm_dest or marker in norm_src:
            return False

    if '/translations/' in norm_dest and norm_dest.endswith('.qm'):
        if base not in KEPT_TRANSLATIONS:
            return False

    return True


a = Analysis(
    ['plexster.py'],
    pathex=['.'],
    binaries=[],
    datas=[],
    hiddenimports=[
        'core.locales.de',
        'core.locales.en',
        *collect_submodules('plexapi'),
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_MODULES,
    noarchive=False,
    optimize=0,
)

a.binaries = [entry for entry in a.binaries if _keep_toc_entry(entry[0], entry[1])]
a.datas = [entry for entry in a.datas if _keep_toc_entry(entry[0], entry[1])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Plexster',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
