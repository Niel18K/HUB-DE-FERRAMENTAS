"""Peças reutilizáveis das telas do HUB: card, caixa de log e trabalhador em thread."""

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPlainTextEdit, QVBoxLayout


def card(titulo=None):
    """Card escuro com borda arredondada; devolve (frame, layout interno)."""
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 16)
    layout.setSpacing(10)
    if titulo:
        rotulo = QLabel(titulo)
        rotulo.setObjectName("tituloCard")
        layout.addWidget(rotulo)
    return frame, layout


def cabecalho(titulo, descricao):
    layout = QVBoxLayout()
    layout.setSpacing(2)
    t = QLabel(titulo)
    t.setObjectName("tituloPagina")
    d = QLabel(descricao)
    d.setObjectName("descricaoPagina")
    d.setWordWrap(True)
    layout.addWidget(t)
    layout.addWidget(d)
    return layout


class CaixaLog(QPlainTextEdit):
    def __init__(self, texto_inicial=""):
        super().__init__()
        self.setObjectName("log")
        self.setReadOnly(True)
        self.setMaximumBlockCount(3000)
        if texto_inicial:
            self.appendPlainText(texto_inicial)

    def acrescentar(self, texto):
        texto = texto.rstrip("\n")
        if texto:
            self.appendPlainText(texto)
            barra = self.verticalScrollBar()
            barra.setValue(barra.maximum())


class Trabalhador(QObject):
    """Roda uma função demorada fora da janela, para a interface não congelar.
    A função recebe o próprio trabalhador e pode emitir log/progresso/status."""

    log = Signal(str)
    progresso = Signal(float)
    status = Signal(str)
    terminou = Signal(object)
    falhou = Signal(str)

    def __init__(self, funcao):
        super().__init__()
        self._funcao = funcao
        self.thread = QThread()
        self.moveToThread(self.thread)
        self.thread.started.connect(self._executar)
        self.terminou.connect(self.thread.quit)
        self.falhou.connect(self.thread.quit)

    def iniciar(self):
        self.thread.start()

    def _executar(self):
        # Blindagem: NENHUMA exceção aqui pode derrubar o programa.
        # O erro completo vai para a página, que mostra no log e em janela.
        try:
            resultado = self._funcao(self)
        except BaseException:  # inclui erros que não são Exception comum
            import traceback

            detalhe = traceback.format_exc()
            try:
                self.log.emit("❌ Erro durante o processamento:\n" + detalhe)
            except Exception:
                pass
            self.falhou.emit(detalhe)
        else:
            self.terminou.emit(resultado)
