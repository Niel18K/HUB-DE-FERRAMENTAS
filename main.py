"""HUB de Ferramentas — janela única com menu lateral para os programas do Nataniel.

Abas ativas: Wikiloc e Compactar arquivos. Materiais e PG entram depois, já
aparecem no menu como "Em breve". Rode com:  python main.py
"""

import os
import sys

# Proteções para o .exe sem console (as mesmas do programa do Wikiloc):
# sem isto, um erro ao abrir seria invisível.
class _SaidaNula:
    def write(self, texto):
        return len(texto) if texto else 0

    def flush(self):
        pass

    def isatty(self):
        return False


if sys.stdout is None:
    sys.stdout = _SaidaNula()
if sys.stderr is None:
    sys.stderr = _SaidaNula()


def _erro_fatal(tipo, valor, tb):
    """Salva o erro em ERRO_PROGRAMA.txt (na pasta do programa) e mostra uma janela."""
    if issubclass(tipo, KeyboardInterrupt):
        sys.__excepthook__(tipo, valor, tb)
        return
    import traceback

    texto = "".join(traceback.format_exception(tipo, valor, tb))
    for pasta in (os.path.dirname(os.path.abspath(sys.argv[0])), os.path.expanduser("~")):
        try:
            with open(os.path.join(pasta, "ERRO_PROGRAMA.txt"), "w", encoding="utf-8") as f:
                f.write(texto)
            break
        except Exception:
            continue
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, texto[-1800:], "Erro ao iniciar o programa", 0x10)
    except Exception:
        pass
    try:
        sys.__excepthook__(tipo, valor, tb)
    except Exception:
        pass


sys.excepthook = _erro_fatal

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hub import tema
from hub.pagina_compactador import PaginaCompactador
from hub.pagina_wikiloc import PaginaWikiloc
from hub.widgets import cabecalho, card


def pagina_em_breve(titulo, descricao):
    pagina = QWidget()
    layout = QVBoxLayout(pagina)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(14)
    layout.addLayout(cabecalho(titulo, descricao))
    frame, dentro = card()
    dentro.addWidget(QLabel("🚧 Em breve. Esta ferramenta entra aqui sem mudar o resto do HUB."))
    layout.addWidget(frame)
    layout.addStretch(1)
    return pagina


class JanelaHub(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HUB de Ferramentas")
        self.resize(1080, 760)
        self.setMinimumSize(900, 620)

        raiz = QWidget()
        layout = QVBoxLayout(raiz)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(raiz)

        corpo = QWidget()
        from PySide6.QtWidgets import QHBoxLayout

        layout_corpo = QHBoxLayout(corpo)
        layout_corpo.setContentsMargins(0, 0, 0, 0)
        layout_corpo.setSpacing(0)
        layout.addWidget(corpo)

        # ---------- menu lateral ----------
        lateral = QFrame()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(220)
        menu = QVBoxLayout(lateral)
        menu.setContentsMargins(14, 18, 14, 14)
        menu.setSpacing(6)

        titulo = QLabel("HUB")
        titulo.setObjectName("tituloHub")
        subtitulo = QLabel("Ferramentas de evidência")
        subtitulo.setObjectName("subtituloHub")
        menu.addWidget(titulo)
        menu.addWidget(subtitulo)
        menu.addSpacing(14)

        self.paginas = QStackedWidget()
        itens = [
            ("🗺️  Wikiloc", PaginaWikiloc(), True),
            ("🗜️  Compactar arquivos", PaginaCompactador(), True),
            ("🧱  Materiais (em breve)", pagina_em_breve(
                "Materiais",
                "Separar materiais críticos e miscelânea e calcular o percentual "
                "aderente e não aderente da obra."), False),
            ("📍  PG (em breve)", pagina_em_breve(
                "PG",
                "Coletar as evidências e separar as pastas por PG, o número da "
                "placa amarela de cada poste."), False),
        ]

        grupo = QButtonGroup(self)
        grupo.setExclusive(True)
        for indice, (texto, pagina, ativa) in enumerate(itens):
            rolagem = QScrollArea()
            rolagem.setWidgetResizable(True)
            rolagem.setFrameShape(QFrame.NoFrame)
            rolagem.setWidget(pagina)
            self.paginas.addWidget(rolagem)

            botao = QPushButton(texto)
            botao.setObjectName("menu")
            botao.setCheckable(True)
            botao.setEnabled(ativa)
            botao.setCursor(Qt.PointingHandCursor if ativa else Qt.ArrowCursor)
            botao.clicked.connect(lambda _=False, i=indice: self.paginas.setCurrentIndex(i))
            grupo.addButton(botao)
            menu.addWidget(botao)
            if indice == 0:
                botao.setChecked(True)

        menu.addStretch(1)
        rodape = QLabel("Wikiloc + Compactador\nnum programa só")
        rodape.setObjectName("subtituloHub")
        menu.addWidget(rodape)

        layout_corpo.addWidget(lateral)
        layout_corpo.addWidget(self.paginas, 1)


def caminho_recurso(nome):
    """Acha arquivo do projeto rodando pelo .py ou empacotado (PyInstaller)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, nome)


def main():
    # Windows: identidade própria na barra de tarefas, para mostrar o ícone
    # do HUB (e não agrupar com o Python) mesmo rodando pelo .py.
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "Nataniel.HUBdeFerramentas.1")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("HUB de Ferramentas")
    icone = QIcon(caminho_recurso("icone.ico"))
    if icone.isNull():
        icone = QIcon(caminho_recurso("icone.png"))
    if not icone.isNull():
        app.setWindowIcon(icone)
    app.setStyleSheet(tema.QSS)
    janela = JanelaHub()
    if not icone.isNull():
        janela.setWindowIcon(icone)
    janela.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
