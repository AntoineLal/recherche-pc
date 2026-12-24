# -*- mode: python ; coding: utf-8 -*-
# Construire : pyinstaller --noconfirm --distpath build/sortie --workpath build/travail scripts/recherche-pc.spec
import shutil
from pathlib import Path

RACINE = Path(SPECPATH).parent
a = Analysis([str(RACINE / 'app.py')], pathex=[str(RACINE / 'src')], hiddenimports=['tzdata'],
             datas=[(str(RACINE / 'scripts' / 'recherche-pc.ico'), '.')],
             excludes=['pygame', 'torch', 'numpy', 'pandas', 'scipy', 'matplotlib', 'PIL', 'tkinter', 'IPython', 'pytest',
                       'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'tensorflow', 'sklearn', 'cv2'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='recherche-pc', console=False, upx=False,
          icon=str(RACINE / 'scripts' / 'recherche-pc.ico'))
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='recherche-pc')
# À côté de l'exe : sans ce réglage, .NET refuse les DLL d'un zip téléchargé et la fenêtre ne s'ouvre pas.
shutil.copy(RACINE / 'scripts' / 'recherche-pc.exe.config', Path(DISTPATH) / 'recherche-pc')
