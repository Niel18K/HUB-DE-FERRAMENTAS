# PyInstaller — modo pasta (onedir): gera dist/HUB/HUB.exe + arquivos ao lado.
# Uso:  pyinstaller HUB.spec
# (equivalente ao comando documentado no README)

# Icone: se nao existir (ex.: clone sem binarios), gera na hora do build
import os
if not os.path.exists("icone.ico"):
    exec(open("gerar_icone.py", encoding="utf-8").read())

# O ffmpeg do imageio-ffmpeg precisa ir junto, senão vídeo não processa
# no executável. collect_data_files traz o binário dele para o pacote.
try:
    from PyInstaller.utils.hooks import collect_data_files

    datas_ffmpeg = collect_data_files("imageio_ffmpeg")
except Exception:
    datas_ffmpeg = []

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[("icone.ico", "."), ("icone.png", ".")] + datas_ffmpeg,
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
    icon="icone.ico",        # logomarca do HUB no .exe e na barra de tarefas
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="HUB",
)
