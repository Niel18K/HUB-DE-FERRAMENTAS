"""Tela do Compactador no HUB. Mesmos controles do programa original:
modo base (pastas separadas / tudo junto), fila de obras com modo por obra,
pasta de destino, status e barra de progresso. A lógica fica em
ferramentas/compactador.py (limite de 9,5 MB por ZIP, vacina anti-bug do Windows)."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ferramentas import compactador
from hub.widgets import CaixaLog, Trabalhador, cabecalho, card


class PaginaCompactador(QWidget):
    def __init__(self):
        super().__init__()
        self.trabalhador = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        layout.addLayout(cabecalho(
            "Compactar arquivos",
            "Corta e comprime fotos e vídeos das obras e gera ZIPs de até 9,5 MB, "
            "prontos para a pasta de evidências de 10 MB.",
        ))

        # --- modo base ---
        frame, dentro = card("Modo base para adicionar obras")
        self.radio_separado = QRadioButton("📂 PASTAS SEPARADAS (cria ZIPs por cômodo)")
        self.radio_separado.setChecked(True)
        self.radio_junto = QRadioButton("📦 TUDO JUNTO (cria ZIPs sequenciais inteiros)")
        dentro.addWidget(self.radio_separado)
        dentro.addWidget(self.radio_junto)
        layout.addWidget(frame)

        # --- fila de obras ---
        frame, dentro = card("Fila de obras personalizada")
        self.tabela = QTableWidget(0, 2)
        self.tabela.setHorizontalHeaderLabels(["Caminho da obra", "Modo escolhido"])
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setMinimumHeight(130)
        dentro.addWidget(self.tabela)

        linha = QHBoxLayout()
        for texto, acao in (("➕ Adicionar obra", self._adicionar),
                            ("🔄 Trocar modo", self._trocar_modo),
                            ("➖ Remover", self._remover),
                            ("🗑️ Limpar", self._limpar)):
            botao = QPushButton(texto)
            botao.clicked.connect(acao)
            linha.addWidget(botao)
        linha.addStretch(1)
        dentro.addLayout(linha)
        layout.addWidget(frame)

        # --- destino ---
        frame, dentro = card("Pasta de destino")
        linha = QHBoxLayout()
        self.campo_saida = QLineEdit(compactador.PASTA_SAIDA_RAIZ)
        self.campo_saida.setReadOnly(True)
        btn_saida = QPushButton("📁 Alterar destino")
        btn_saida.clicked.connect(self._mudar_saida)
        linha.addWidget(self.campo_saida, 1)
        linha.addWidget(btn_saida)
        dentro.addLayout(linha)
        layout.addWidget(frame)

        # --- executar ---
        self.lbl_status = QLabel("Pronto para trabalhar.")
        layout.addWidget(self.lbl_status)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        layout.addWidget(self.barra)

        self.btn_processar = QPushButton("🚀 INICIAR PROCESSAMENTO")
        self.btn_processar.setObjectName("principal")
        self.btn_processar.clicked.connect(self._iniciar)
        layout.addWidget(self.btn_processar)

        frame, dentro = card("Log do processo")
        self.log = CaixaLog("> Sistema pronto. Adicione as obras e clique em INICIAR PROCESSAMENTO.")
        dentro.addWidget(self.log)
        layout.addWidget(frame, 1)

    # ------------------------------------------------------------------ fila
    def _modo_base(self):
        return "SEPARADO" if self.radio_separado.isChecked() else "JUNTO"

    def _adicionar(self):
        pasta = QFileDialog.getExistingDirectory(self, "Selecionar a pasta da obra")
        if not pasta:
            return
        pasta_real = os.path.realpath(pasta)
        for linha in range(self.tabela.rowCount()):
            if self.tabela.item(linha, 0).text() == pasta_real:
                return  # já está na fila, como no original
        linha = self.tabela.rowCount()
        self.tabela.insertRow(linha)
        self.tabela.setItem(linha, 0, QTableWidgetItem(pasta_real))
        self.tabela.setItem(linha, 1, QTableWidgetItem(self._modo_base()))

    def _linha_selecionada(self):
        linhas = self.tabela.selectionModel().selectedRows()
        return linhas[0].row() if linhas else None

    def _trocar_modo(self):
        linha = self._linha_selecionada()
        if linha is None:
            return
        atual = self.tabela.item(linha, 1).text()
        self.tabela.item(linha, 1).setText("JUNTO" if atual == "SEPARADO" else "SEPARADO")

    def _remover(self):
        linha = self._linha_selecionada()
        if linha is not None:
            self.tabela.removeRow(linha)

    def _limpar(self):
        self.tabela.setRowCount(0)

    def _mudar_saida(self):
        pasta = QFileDialog.getExistingDirectory(self, "Pasta de destino",
                                                 self.campo_saida.text())
        if pasta:
            self.campo_saida.setText(os.path.realpath(pasta))

    # ------------------------------------------------------------- processamento
    def _iniciar(self):
        if self.tabela.rowCount() == 0:
            QMessageBox.warning(self, "Atenção", "Selecione pelo menos uma pasta!")
            return
        obras = [(self.tabela.item(l, 0).text(), self.tabela.item(l, 1).text())
                 for l in range(self.tabela.rowCount())]
        pasta_saida = self.campo_saida.text()
        self.btn_processar.setEnabled(False)
        self.barra.setValue(0)

        def trabalho(trabalhador):
            compactador.LOG_CALLBACK = trabalhador.log.emit
            try:
                return compactador.processar_lista(
                    obras,
                    pasta_saida=pasta_saida,
                    on_progresso=trabalhador.progresso.emit,
                    on_status=trabalhador.status.emit,
                )
            finally:
                compactador.LOG_CALLBACK = None

        self.trabalhador = Trabalhador(trabalho)
        # IMPORTANTE (causa do crash no teste): sinais do trabalhador são
        # emitidos na thread dele. Ligar com lambda faz o Qt executar a lambda
        # NA thread do trabalhador, tocando widget fora da thread da janela,
        # o que derruba o processo. Por isso: métodos da página (objeto da
        # thread da janela) + QueuedConnection explícita em tudo.
        fila = Qt.QueuedConnection
        self.trabalhador.log.connect(self.log.acrescentar, fila)
        self.trabalhador.progresso.connect(self._progresso, fila)
        self.trabalhador.status.connect(self.lbl_status.setText, fila)
        self.trabalhador.terminou.connect(self._terminou, fila)
        self.trabalhador.falhou.connect(self._falhou, fila)
        self.trabalhador.iniciar()

    def _progresso(self, pct):
        self.barra.setValue(int(pct))

    def _terminou(self, resultado):
        self.btn_processar.setEnabled(True)
        if not resultado.get("ok"):
            QMessageBox.warning(self, "Aviso", resultado.get("mensagem", ""))
            return
        # Mesmo comportamento do original: pergunta se limpa a lista, sem fechar o programa
        resposta = QMessageBox.question(self, "Sucesso!", resultado["mensagem"])
        if resposta == QMessageBox.Yes:
            self._limpar()
            self.barra.setValue(0)

    def _falhou(self, erro):
        # O programa NÃO fecha: erro visível no log e em janela, botão liberado.
        self.btn_processar.setEnabled(True)
        self.lbl_status.setText("Pronto para trabalhar.")
        ultima = erro.strip().splitlines()[-1] if erro.strip() else erro
        self.log.acrescentar(f"❌ Erro inesperado: {ultima}")
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Critical)
        caixa.setWindowTitle("Erro no processamento")
        caixa.setText("O processamento parou com erro, mas o programa continua aberto.\n"
                      "O detalhe completo ficou no log da tela.")
        caixa.setDetailedText(erro)
        caixa.exec()
