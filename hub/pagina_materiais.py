"""Tela de Materiais no HUB: programação e fechamento a partir da planilha
de aderência da obra (aba CONSOLIDADO). A lógica fica em
ferramentas/materiais.py (a mesma do programa isolado de teste)."""

import os
import sys
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ferramentas import materiais
from hub.widgets import CaixaLog, Trabalhador, cabecalho, card

FILTRO_PLANILHA = "Planilhas do Excel (*.xlsx *.xlsm)"


def _abrir_pasta(caminho_arquivo):
    pasta = os.path.dirname(os.path.abspath(caminho_arquivo))
    try:
        if sys.platform.startswith("win"):
            os.startfile(pasta)  # noqa: S606 - abrir pasta no Explorer
        elif sys.platform == "darwin":
            os.system(f'open "{pasta}"')
        else:
            os.system(f'xdg-open "{pasta}" >/dev/null 2>&1 &')
    except Exception:
        pass


class PaginaMateriais(QWidget):
    def __init__(self):
        super().__init__()
        self.entrada = None
        self.trabalhador = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        layout.addLayout(cabecalho(
            "Materiais",
            "A partir da planilha de aderência da obra: gera a requisição "
            "(programação) ou a lista de baixa/estorno (fechamento), "
            "separando críticos de miscelânea.",
        ))

        # --- planilha de entrada ---
        frame, dentro = card("1. Planilha de entrada (aderência)")
        linha = QHBoxLayout()
        self.campo_entrada = QLineEdit()
        self.campo_entrada.setReadOnly(True)
        self.campo_entrada.setPlaceholderText("Selecione a planilha de aderência da obra…")
        btn_entrada = QPushButton("📄 Selecionar entrada")
        btn_entrada.clicked.connect(self._selecionar_entrada)
        linha.addWidget(self.campo_entrada, 1)
        linha.addWidget(btn_entrada)
        dentro.addLayout(linha)
        self.lbl_resumo = QLabel("Nenhuma planilha carregada ainda.")
        self.lbl_resumo.setWordWrap(True)
        dentro.addWidget(self.lbl_resumo)
        layout.addWidget(frame)

        # --- modo ---
        frame, dentro = card("2. O que gerar")
        self.radio_programacao = QRadioButton(
            "📋 PROGRAMAÇÃO — requisição de materiais (sem .D)")
        self.radio_programacao.setChecked(True)
        self.radio_fechamento = QRadioButton(
            "🧾 FECHAMENTO — baixa/estorno dos não aderentes")
        self.radio_programacao.toggled.connect(self._modo_mudou)
        dentro.addWidget(self.radio_programacao)
        dentro.addWidget(self.radio_fechamento)
        self.lbl_previa = QLabel("")
        self.lbl_previa.setWordWrap(True)
        dentro.addWidget(self.lbl_previa)
        layout.addWidget(frame)

        # --- modelo da requisição (só programação) ---
        self.frame_modelo, dentro = card("3. Modelo da requisição (só na programação)")
        linha = QHBoxLayout()
        self.campo_modelo = QLineEdit()
        self.campo_modelo.setReadOnly(True)
        self.campo_modelo.setPlaceholderText(
            "Planilha modelo com as abas REQUISIÇÃO, ENVIO e Banco de Dados…")
        btn_modelo = QPushButton("📄 Selecionar modelo")
        btn_modelo.clicked.connect(self._selecionar_modelo)
        linha.addWidget(self.campo_modelo, 1)
        linha.addWidget(btn_modelo)
        dentro.addLayout(linha)
        layout.addWidget(self.frame_modelo)

        # --- reservas por máscara ---
        frame, dentro = card("4. Reservas por máscara do PEP")
        formulario = QFormLayout()
        formulario.setSpacing(8)
        self.campos_reserva = {}
        for mascara in ("I", "M", "S", "D"):
            campo = QLineEdit()
            campo.setPlaceholderText(f"Reserva do {materiais.MASCARAS[mascara]}")
            self.campos_reserva[mascara] = campo
            formulario.addRow(materiais.MASCARAS[mascara] + ":", campo)
        dentro.addLayout(formulario)
        layout.addWidget(frame)

        # --- cabeçalho da requisição (só programação) ---
        self.frame_cabecalho, dentro = card("5. Cabeçalho da requisição (só na programação)")
        formulario = QFormLayout()
        formulario.setSpacing(8)
        self.campos_cabecalho = {}
        for chave, rotulo, dica in (
            ("projeto", "Projeto (OS/OC/PROJETO):", ""),
            ("descricao", "Descrição do projeto:", ""),
            ("municipio", "Município:", ""),
            ("setor", "Setor executor:", ""),
            ("data_retirada", "Data de retirada:", "DD/MM/AAAA"),
            ("encarregado", "Encarregado da equipe:", ""),
            ("solicitante", "Solicitante:", ""),
        ):
            campo = QLineEdit()
            if dica:
                campo.setPlaceholderText(dica)
            self.campos_cabecalho[chave] = campo
            formulario.addRow(rotulo, campo)
        dentro.addLayout(formulario)
        layout.addWidget(self.frame_cabecalho)

        # --- críticos extras ---
        frame, dentro = card("6. Códigos críticos extras (além de UC, da lista padrão e dos ELOs)")
        self.texto_criticos = QPlainTextEdit()
        self.texto_criticos.setPlainText(materiais.carregar_criticos())
        self.texto_criticos.setMaximumHeight(110)
        dentro.addWidget(self.texto_criticos)
        linha = QHBoxLayout()
        btn_salvar = QPushButton("💾 Salvar críticos")
        btn_salvar.clicked.connect(self._salvar_criticos)
        linha.addWidget(btn_salvar)
        linha.addStretch(1)
        dentro.addLayout(linha)
        layout.addWidget(frame)

        # --- executar ---
        self.lbl_status = QLabel("Pronto para trabalhar.")
        layout.addWidget(self.lbl_status)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        layout.addWidget(self.barra)

        self.btn_gerar = QPushButton("🚀 GERAR PLANILHA")
        self.btn_gerar.setObjectName("principal")
        self.btn_gerar.clicked.connect(self._gerar)
        layout.addWidget(self.btn_gerar)

        frame, dentro = card("Log do processo")
        self.log = CaixaLog("> Selecione a planilha de aderência para começar.")
        dentro.addWidget(self.log)
        layout.addWidget(frame, 1)

        self._modo_mudou()

    # ------------------------------------------------------------------ modo
    def _modo(self):
        return "programacao" if self.radio_programacao.isChecked() else "fechamento"

    def _modo_mudou(self):
        programacao = self._modo() == "programacao"
        self.frame_modelo.setVisible(programacao)
        self.frame_cabecalho.setVisible(programacao)
        # .D (sucata) nunca entra na programação: campo desabilitado
        self.campos_reserva["D"].setEnabled(not programacao)
        self._atualizar_previa()

    def _atualizar_previa(self):
        if not self.entrada:
            self.lbl_previa.setText("")
            return
        try:
            if self._modo() == "programacao":
                itens, excluidos_d = materiais.itens_programacao(self.entrada)
                por_mascara = Counter(i["mascara"] or "?" for i in itens)
                detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                                     for m in ("I", "M", "S") if por_mascara.get(m))
                texto = f"Prévia: {len(itens)} materiais a requisitar ({detalhe})."
                if excluidos_d:
                    texto += f" {excluidos_d} do .D ficam de fora (só no fechamento)."
            else:
                criticos = materiais.ler_criticos_texto(
                    self.texto_criticos.toPlainText())
                itens, _avisos = materiais.itens_fechamento(self.entrada, criticos)
                por_operacao = Counter(i["operacao"] for i in itens)
                por_classe = Counter(i["classificacao"] for i in itens)
                texto = (
                    f"Prévia: {len(itens)} linhas — BAIXA {por_operacao.get('BAIXA', 0)}, "
                    f"ESTORNO {por_operacao.get('ESTORNO', 0)}; "
                    f"CRÍTICO {por_classe.get('CRÍTICO', 0)}, "
                    f"MISCELÂNEA {por_classe.get('MISCELÂNEA', 0)}."
                )
            self.lbl_previa.setText(texto)
        except Exception:
            self.lbl_previa.setText("")

    # --------------------------------------------------------------- seleção
    def _selecionar_entrada(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Selecionar a planilha de aderência", "", FILTRO_PLANILHA)
        if not caminho:
            return
        try:
            self.entrada = materiais.carregar_entrada(caminho)
        except materiais.ErroMateriais as erro:
            QMessageBox.warning(self, "Planilha de entrada", str(erro))
            return
        self.campo_entrada.setText(caminho)
        resumo = materiais.resumo_entrada(self.entrada)
        self.lbl_resumo.setText(resumo)
        self.log.acrescentar(f"Entrada carregada: {os.path.basename(caminho)}\n{resumo}")

        # Pré-preenche projeto/descrição com o que veio da aderência.
        itens = self.entrada["itens"]
        projeto = Counter(i["pep3"] for i in itens if i["pep3"]).most_common(1)
        if projeto and not self.campos_cabecalho["projeto"].text().strip():
            self.campos_cabecalho["projeto"].setText(projeto[0][0])
        descricao = Counter(i["descricao_projeto"] for i in itens
                            if i["descricao_projeto"]).most_common(1)
        if descricao and not self.campos_cabecalho["descricao"].text().strip():
            self.campos_cabecalho["descricao"].setText(descricao[0][0])
        self._atualizar_previa()

    def _selecionar_modelo(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Selecionar o modelo da requisição", "", FILTRO_PLANILHA)
        if caminho:
            self.campo_modelo.setText(caminho)

    def _salvar_criticos(self):
        try:
            materiais.salvar_criticos(self.texto_criticos.toPlainText())
        except OSError as erro:
            QMessageBox.warning(self, "Críticos", f"Não consegui salvar:\n{erro}")
            return
        self.log.acrescentar(f"Críticos salvos em {materiais.ARQUIVO_CRITICOS}")
        self._atualizar_previa()

    # ------------------------------------------------------------- geração
    def _gerar(self):
        if not self.entrada:
            QMessageBox.warning(self, "Atenção",
                                "Selecione primeiro a planilha de aderência.")
            return
        modo = self._modo()
        reservas = {m: campo.text().strip()
                    for m, campo in self.campos_reserva.items()}
        cabecalho = {chave: campo.text().strip()
                     for chave, campo in self.campos_cabecalho.items()}
        modelo = self.campo_modelo.text().strip()
        criticos_texto = self.texto_criticos.toPlainText()
        try:
            materiais.salvar_criticos(criticos_texto)
        except OSError:
            pass
        criticos = materiais.ler_criticos_texto(criticos_texto)
        entrada = self.entrada

        nome_sugerido = ("requisicao_materiais.xlsx" if modo == "programacao"
                         else "baixa_de_material.xlsx")
        saida, _ = QFileDialog.getSaveFileName(
            self, "Salvar a planilha gerada", nome_sugerido, FILTRO_PLANILHA)
        if not saida:
            return
        if not saida.lower().endswith((".xlsx", ".xlsm")):
            saida += ".xlsx"

        self.btn_gerar.setEnabled(False)
        self.barra.setValue(0)
        self.lbl_status.setText("Gerando planilha…")
        self.log.acrescentar(f"Gerando ({modo}) → {saida}")

        def trabalho(trabalhador):
            if modo == "programacao":
                resultado = materiais.gerar_programacao(
                    entrada, modelo, saida, reservas, cabecalho,
                    on_log=trabalhador.log.emit,
                    on_progresso=trabalhador.progresso.emit)
            else:
                resultado = materiais.gerar_fechamento(
                    entrada, saida, reservas, criticos,
                    on_log=trabalhador.log.emit,
                    on_progresso=trabalhador.progresso.emit)
            return {"modo": modo, "saida": saida, "resultado": resultado}

        self.trabalhador = Trabalhador(trabalho)
        # Mesmo padrão seguro do compactador: métodos da página +
        # QueuedConnection explícita, nunca lambda tocando widget
        # a partir da thread do trabalhador (causa do crash antigo).
        fila = Qt.QueuedConnection
        self.trabalhador.log.connect(self.log.acrescentar, fila)
        self.trabalhador.progresso.connect(self._progresso, fila)
        self.trabalhador.status.connect(self.lbl_status.setText, fila)
        self.trabalhador.terminou.connect(self._terminou, fila)
        self.trabalhador.falhou.connect(self._falhou, fila)
        self.trabalhador.iniciar()

    def _progresso(self, pct):
        self.barra.setValue(int(pct))

    def _terminou(self, pacote):
        self.btn_gerar.setEnabled(True)
        self.lbl_status.setText("Pronto para trabalhar.")
        resultado = pacote["resultado"]
        if pacote["modo"] == "programacao":
            por_mascara = resultado["por_mascara"]
            detalhe = ", ".join(f".{m}: {por_mascara[m]}"
                                 for m in ("I", "M", "S") if por_mascara.get(m))
            mensagem = (f"Requisição gerada com {resultado['linhas']} materiais "
                        f"({detalhe}).")
            if resultado["excluidos_d"]:
                mensagem += (f"\n{resultado['excluidos_d']} materiais do .D ficaram "
                             "de fora (exclusivo do fechamento).")
            if resultado["linhas_inseridas"]:
                mensagem += (f"\nA folha foi estendida em "
                             f"{resultado['linhas_inseridas']} linhas, mantendo as fórmulas.")
        else:
            por_operacao = resultado["por_operacao"]
            por_classe = resultado["por_classificacao"]
            mensagem = (
                f"Fechamento gerado com {resultado['linhas']} linhas: "
                f"BAIXA {por_operacao.get('BAIXA', 0)}, "
                f"ESTORNO {por_operacao.get('ESTORNO', 0)}; "
                f"CRÍTICO {por_classe.get('CRÍTICO', 0)}, "
                f"MISCELÂNEA {por_classe.get('MISCELÂNEA', 0)}."
            )
            for aviso in resultado.get("avisos", []):
                self.log.acrescentar(f"⚠️ {aviso}")
        self.log.acrescentar(f"✅ {mensagem}\nArquivo: {pacote['saida']}")
        QMessageBox.information(self, "Planilha gerada", mensagem)
        _abrir_pasta(pacote["saida"])

    def _falhou(self, erro):
        # O programa NÃO fecha: erro visível no log e em janela, botão liberado.
        self.btn_gerar.setEnabled(True)
        self.lbl_status.setText("Pronto para trabalhar.")
        ultima = erro.strip().splitlines()[-1] if erro.strip() else erro
        self.log.acrescentar(f"❌ Erro: {ultima}")
        # Erro esperado (reserva faltando, modelo errado…) vem como
        # ErroMateriais com mensagem amigável na última linha.
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Warning if "ErroMateriais" in erro
                      else QMessageBox.Critical)
        caixa.setWindowTitle("Não consegui gerar")
        caixa.setText(ultima.split(": ", 1)[-1] if "ErroMateriais" in erro
                      else "A geração parou com erro, mas o programa continua aberto.\n"
                           "O detalhe completo ficou no log da tela.")
        caixa.setDetailedText(erro)
        caixa.exec()
