# PyInstaller — modo pasta (onedir): gera dist/HUB/HUB.exe + arquivos ao lado.
# Uso:  pyinstaller HUB.spec
# (equivalente ao comando documentado no README)

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,   # <-- modo pasta: o .exe NÃO carrega tudo dentro dele
    name="HUB",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,           # sem janela preta de CMD (erros vão para ERRO_PROGRAMA.txt)
    icon=None,               # troque por "icone.ico" se quiser o ícone no .exe
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="HUB",
)
