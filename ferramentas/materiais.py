"""Lógica da aba Materiais do HUB (sem interface).

A partir da planilha de aderência da obra (aba CONSOLIDADO), gera:
- PROGRAMAÇÃO: requisição de materiais (preenche a aba ENVIO e o cabeçalho
  numa cópia do modelo, mantendo fórmulas e Banco de Dados; .D nunca entra);
- FECHAMENTO: lista de BAIXA/ESTORNO comparando o projetado
  (TOMBADO PROJ) com o baixado (ATENDIDO SAP), com depósito SI99
  (sucata), SI19 (equipamento) ou SI01 (restante) e classificação
  CRÍTICO/MISCELÂNEA (UC sempre crítico, lista padrão de componentes
  menores obrigatórios, qualquer ELO, PINO e CRUZETA pela descrição e
  códigos extras do criticos.txt). Obrigatoriedade por máscara: .M, .S
  e .D são todos obrigatórios (incluindo miscelânea) e movimentam
  sempre que há diferença a movimentar; o .I pode ficar com não
  aderentes, mas críticos do .I sempre movimentam e a miscelânea do .I
  só entra quando está NÃO ADERENTE. Na sucata (.D/ODD) o projetado
  vem negativo: BAIXA do que falta para o módulo do projetado e
  ESTORNO do que foi baixado a mais.

Mesma lógica do programa isolado de teste aprovado pelo Nataniel.
"""

import os
import re
import sys
import unicodedata
from collections import Counter
from copy import copy
from datetime import datetime

try:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
except ImportError:  # mensagem clara em vez de traceback
    openpyxl = None

def pasta_programa():
    """Pasta onde o criticos.txt mora: ao lado do executável quando
    empacotado (PyInstaller), na raiz do projeto rodando pelo .py."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


PASTA_PROGRAMA = pasta_programa()
ARQUIVO_CRITICOS = os.path.join(PASTA_PROGRAMA, "criticos.txt")

MASCARAS = {
    "I": ".I — INVEST",
    "M": ".M — MEDIÇÃO",
    "S": ".S — PADRÃO FINANCIADO",
    "D": ".D — SUCATA",
}


class ErroMateriais(Exception):
    """Erro esperado, para mostrar ao usuário sem fechar o programa."""


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def normalizar(texto):
    """Maiúsculas, sem acento e sem espaços nas pontas (para comparar)."""
    if texto is None:
        return ""
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.upper().split())


def numero(valor, padrao=0.0):
    """Converte célula para float aceitando '1.234,56', '0,5', texto etc."""
    if valor is None or valor == "":
        return padrao
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip().replace(" ", "")
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return padrao


def qtd_limpa(valor):
    """Quantidade sem casas desnecessárias: 2.0 -> 2, 0.30000004 -> 0.3."""
    valor = round(float(valor), 6)
    return int(valor) if valor == int(valor) else valor


def codigo_limpo(valor):
    """Código de material/reserva: número quando for só dígitos."""
    if valor is None:
        return ""
    if isinstance(valor, float) and valor == int(valor):
        return int(valor)
    texto = str(valor).strip()
    return int(texto) if texto.isdigit() else texto


def tipo_por_mascara(mascara):
    """TIPO da planilha de fechamento conforme a mascara do PEP."""
    return {"I": "ODI", "M": "ODM", "S": "ODS", "D": "ODD"}.get(
        str(mascara or "").upper().lstrip("."), "ODI"
    )


def mascara_do_pep(pep):
    """Sufixo do PEP4NIVEL: .I/.M/.S/.D (ou '' se não reconhecer)."""
    texto = str(pep or "").strip().upper()
    if "." in texto:
        sufixo = texto.rsplit(".", 1)[-1].strip()
        if sufixo in MASCARAS:
            return sufixo
    return ""


def exigir_openpyxl():
    if openpyxl is None:
        raise ErroMateriais(
            "A biblioteca openpyxl não está instalada.\n\n"
            "Abra o Prompt de Comando e rode:\n\n"
            "    pip install openpyxl\n\n"
            "Depois abra este programa de novo."
        )


# ---------------------------------------------------------------------------
# Leitura da planilha de entrada (aderência)
# ---------------------------------------------------------------------------

COLUNAS_ESPERADAS = {
    "PEP3NIVEL": ("PEP3NIVEL",),
    "PEP4NIVEL": ("PEP4NIVEL", "PEP"),
    "DESCRICAO": ("DESCRICAO",),
    "MATERIAL": ("MATERIAL", "CODIGO", "COD. SAP", "COD SAP"),
    "DESC_MATERIAL": ("DESC_MATERIAL", "DESCRICAO DO MATERIAL"),
    "FAMILIA": ("FAMILIA",),
    "ATENDIDO": ("ATENDIDO SAP", "ATENDIDO"),
    "TOMBADO": ("TOMBADO PROJ", "TOMBADO"),
    "UNIDADE": ("UNIDADE", "UNID", "U.M."),
    "TIPO": ("TIPO",),
    "QTD_DEVOLVER": ("QTD_DEVOLVER", "QTD DEVOLVER"),
    "QTD_REQUISITAR": ("QTD_REQUISITAR", "QTD REQUISITAR"),
    "SITUACAO": ("SITUACAO_DO_MATERIAL", "SITUACAO DO MATERIAL", "SITUACAO"),
}
COLUNAS_OBRIGATORIAS = (
    "PEP4NIVEL", "MATERIAL", "DESC_MATERIAL", "ATENDIDO", "TOMBADO",
    "UNIDADE", "TIPO", "QTD_DEVOLVER", "QTD_REQUISITAR", "SITUACAO",
)


def carregar_entrada(caminho):
    """Lê a aba CONSOLIDADO localizando as colunas pelo cabeçalho."""
    exigir_openpyxl()
    if not caminho or not os.path.isfile(caminho):
        raise ErroMateriais("Selecione a planilha de entrada (aderência).")
    try:
        wb = openpyxl.load_workbook(caminho, data_only=True, read_only=True)
    except Exception as exc:
        raise ErroMateriais(f"Não consegui abrir a planilha de entrada:\n{exc}")

    nome_aba = None
    for nome in wb.sheetnames:
        if normalizar(nome) == "CONSOLIDADO":
            nome_aba = nome
            break
    if nome_aba is None:
        wb.close()
        raise ErroMateriais(
            "A planilha não tem a aba CONSOLIDADO.\n"
            f"Abas encontradas: {', '.join(wb.sheetnames)}"
        )
    ws = wb[nome_aba]

    linhas = ws.iter_rows(values_only=True)
    cabecalho = next(linhas, None) or ()
    posicoes = {}
    for indice, titulo in enumerate(cabecalho):
        chave = normalizar(titulo).replace(" ", "_")
        if chave and chave not in posicoes:
            posicoes[chave] = indice
        chave2 = normalizar(titulo)
        if chave2 and chave2 not in posicoes:
            posicoes[chave2] = indice

    colunas = {}
    faltando = []
    for campo, apelidos in COLUNAS_ESPERADAS.items():
        achou = None
        for apelido in apelidos:
            for chave in (normalizar(apelido).replace(" ", "_"), normalizar(apelido)):
                if chave in posicoes:
                    achou = posicoes[chave]
                    break
            if achou is not None:
                break
        colunas[campo] = achou
        if achou is None and campo in COLUNAS_OBRIGATORIAS:
            faltando.append(apelidos[0])
    if faltando:
        wb.close()
        raise ErroMateriais(
            "Não encontrei estas colunas no CONSOLIDADO:\n- "
            + "\n- ".join(faltando)
            + "\n\nConfira se é a planilha de aderência certa."
        )

    def pegar(linha, campo):
        indice = colunas.get(campo)
        if indice is None or indice >= len(linha):
            return None
        return linha[indice]

    itens = []
    for linha in linhas:
        if linha is None or all(v is None or v == "" for v in linha):
            continue
        codigo = pegar(linha, "MATERIAL")
        if codigo is None or str(codigo).strip() == "":
            continue
        pep4 = str(pegar(linha, "PEP4NIVEL") or "").strip()
        itens.append({
            "pep3": str(pegar(linha, "PEP3NIVEL") or "").strip(),
            "pep4": pep4,
            "mascara": mascara_do_pep(pep4),
            "descricao_projeto": str(pegar(linha, "DESCRICAO") or "").strip(),
            "codigo": codigo_limpo(codigo),
            "descricao": str(pegar(linha, "DESC_MATERIAL") or "").strip(),
            "familia": str(pegar(linha, "FAMILIA") or "").strip(),
            "atendido": numero(pegar(linha, "ATENDIDO")),
            "tombado": numero(pegar(linha, "TOMBADO")),
            "unidade": str(pegar(linha, "UNIDADE") or "").strip(),
            "tipo": normalizar(pegar(linha, "TIPO")),
            "qtd_devolver": numero(pegar(linha, "QTD_DEVOLVER")),
            "qtd_requisitar": numero(pegar(linha, "QTD_REQUISITAR")),
            "situacao": normalizar(pegar(linha, "SITUACAO")),
        })

    resumo = {}
    for nome in wb.sheetnames:
        if normalizar(nome) == "RESUMO":
            ws_resumo = wb[nome]
            dados = list(ws_resumo.iter_rows(values_only=True))
            if len(dados) >= 2 and dados[0]:
                for titulo, valor in zip(dados[0], dados[1]):
                    chave = normalizar(titulo)
                    if "ADERENCIA" in chave and "COMPONENTE" in chave:
                        resumo["com"] = valor
                    elif "ADERENCIA" in chave and "CADASTRO" in chave:
                        resumo["uc"] = valor
                    elif chave == "PEP":
                        resumo["pep"] = valor
            break
    wb.close()

    if not itens:
        raise ErroMateriais("A aba CONSOLIDADO não tem nenhum material.")
    return {"caminho": caminho, "itens": itens, "resumo": resumo}


def resumo_entrada(entrada):
    itens = entrada["itens"]
    nao_aderentes = [i for i in itens if i["situacao"].startswith("NAO")]
    mascaras = Counter(i["mascara"] or "?" for i in itens)
    texto_mascaras = ", ".join(
        f".{m} ({mascaras[m]})" if m != "?" else f"sem máscara ({mascaras[m]})"
        for m in ("I", "M", "S", "D", "?") if mascaras.get(m)
    )
    linhas = [
        f"Materiais no CONSOLIDADO: {len(itens)}",
        f"Não aderentes: {len(nao_aderentes)}  |  Aderentes: {len(itens) - len(nao_aderentes)}",
        f"Máscaras encontradas: {texto_mascaras}",
        "A requisitar (QTD_REQUISITAR > 0, sem .D): "
        f"{sum(1 for i in itens if i['qtd_requisitar'] > 0 and i['mascara'] != 'D')}",
    ]
    resumo = entrada.get("resumo") or {}
    if resumo.get("com") is not None or resumo.get("uc") is not None:
        linhas.append(
            f"Aderência da aba RESUMO: COM {resumo.get('com', '-')}  |  "
            f"UC {resumo.get('uc', '-')}"
        )
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Críticos extras (códigos não-UC passados pelo Nataniel)
# ---------------------------------------------------------------------------

# Materiais obrigatorios mesmo em COM (componentes menores criticos),
# lista passada pelo Nataniel em 2026-12-29. Observacao da lista original:
# todos os materiais da ODM e da ODS devem ser baixados, sejam criticos ou nao;
# qualquer elo e obrigatorio (detectado pela descricao, ver eh_elo).
CRITICOS_PADRAO = {
    "134300026",  # ALCA PREF SERV ACO MULTI NN 10MM2 PT PDE
    "108200039",  # LACRE SEG SINALIZACAO CZ PDE
    "108200015",  # LACRE SEG PECA UNICA PC CZ/FM 160MM BLQ
    "124120005",  # CON PERF POL/CU P16-95XD4-35 1KV PDE
    "134780025",  # PARAFUSO CAB ABAUL FEND 4,8X13MM SOBERB
    "124010010",  # CONEC CUN CU-EST RAM TIPO:II VD PDE
    "124210075",  # TERMINAL ILH TB CPS CU 10MM2 ISOL VM PDE
    "104000004",  # PARA-RAIO BT POL ZNO 10KA 280V RD ISO PDE
    "104010001",  # PARA-RAIO DT POL 12KV 10KA 13,8KV PDE
    "134250015",  # GANCHO OLHAL AC ZC 21X80MM 5000DAN
    "134200006",  # MANILHA SAPAT AC ZC 34X20X110MM 5000DAN
    "124150011",  # GRAMPO L/V P 6-4/0AWG D 8-2/0 ROSCA GRAF
    "105360020",  # ELO FUS DT 6A K 500MM AS
    "105360132",  # ELO FUSIVEL DT 2A H 500MM LL PDE
    "134600010",  # HASTE SPL AC/CU 13,2MM 3,4M 254 PDE
    "123230001",  # ISOL POL BAST 15KV NPIV GARF-OLHAL PDE
    "123000001",  # ISOL ROLD PORCEL D-80MM E-70MM F-19 PDE
    "123140003",  # ISOLADOR PILAR PORC 15KV P60 M16 800DAN
    "134170001",  # ARMACAO SEC 1EST AC ZC 110X16X150MM
    "122230007",  # CABO IS CU MOL 10MM2 0,6/1KV PVC PT CL5
    "105300003",  # CHAVE FUS C POR/POL 13,8KV 100A 10KA PDE
    "122050001",  # FIO ACO COBREADO 16MM2 LCA 40PCT PDE
    "134010023",  # CAIXA 1MED 1F POL 203X295X140MM VS VID
    "103000003",  # DISJ TERMOMAG 1P 20A 220/380V 3KA
    "122050003",  # FIO LCA ACO COBR 6MM2 40%
    "175110016",  # PLACA IDENT AL ESC ALT
}


def eh_elo(item):
    """Qualquer elo fusivel e obrigatorio, mesmo fora da lista de codigos.

    Detecta pela descricao comecando com ELO (ELO FUS, ELO FUSIVEL...),
    com ou sem acento, e tambem pelo codigo da familia 10536xxxx.
    """
    desc = str(item.get("descricao") or "").strip().upper()
    desc = desc.replace("Í", "I").replace("É", "E")
    if desc.startswith("ELO ") or desc.startswith("ELO-") or " ELO FUS" in desc:
        return True
    return str(item.get("codigo") or "").startswith("10536")

def _descricao_normalizada(item):
    return normalizar(item.get("descricao") or "")


def eh_pino(item):
    """Pino de isolador e obrigatorio: descricao comecando com PINO
    (PINO ISO, PINO ISOL etc.), mesmo fora da lista de codigos."""
    desc = _descricao_normalizada(item)
    return desc == "PINO" or desc.startswith("PINO ") or desc.startswith("PINO-")


def eh_cruzeta(item):
    """Cruzeta e obrigatoria: descricao comecando com CRUZ ou CRUZETA."""
    desc = _descricao_normalizada(item)
    return desc.startswith("CRUZ ") or desc.startswith("CRUZ-") or desc.startswith("CRUZETA")


def obrigatorio_por_descricao(item):
    """Familias obrigatorias reconhecidas pela descricao (estilo ELO)."""
    return eh_elo(item) or eh_pino(item) or eh_cruzeta(item)


def ler_criticos_texto(texto):
    codigos = set()
    for linha in (texto or "").splitlines():
        linha = linha.split("#", 1)[0].strip()
        if linha:
            codigos.add(str(codigo_limpo(linha)))
    return codigos


def carregar_criticos():
    if os.path.isfile(ARQUIVO_CRITICOS):
        try:
            with open(ARQUIVO_CRITICOS, encoding="utf-8") as arq:
                return arq.read()
        except OSError:
            return ""
    linhas = [
        "# Códigos de materiais críticos que NÃO são UC (um por linha).",
        "# UC já é sempre crítico; ELO, PINO e CRUZETA também (pela descrição).",
        "# Lista padrão de componentes menores obrigatórios já incluída:",
    ]
    linhas += sorted(CRITICOS_PADRAO)
    return "\n".join(linhas) + "\n"


def salvar_criticos(texto):
    with open(ARQUIVO_CRITICOS, "w", encoding="utf-8") as arq:
        arq.write(texto if texto.endswith("\n") else texto + "\n")


def classificacao(item, criticos_extras):
    if (
        item["tipo"] == "UC"
        or str(item["codigo"]) in CRITICOS_PADRAO
        or str(item["codigo"]) in criticos_extras
        or obrigatorio_por_descricao(item)
    ):
        return "CRÍTICO"
    return "MISCELÂNEA"


# ---------------------------------------------------------------------------
# Modo PROGRAMAÇÃO — requisição de materiais
# ---------------------------------------------------------------------------

def itens_programacao(entrada):
    """Todos com QTD_REQUISITAR > 0, exceto .D (exclusivo do fechamento)."""
    selecionados, excluidos_d = [], 0
    for item in entrada["itens"]:
        if item["qtd_requisitar"] > 0:
            if item["mascara"] == "D":
                excluidos_d += 1
            else:
                selecionados.append(item)
    return selecionados, excluidos_d


def _achar_folha_requisicao(wb):
    for nome in wb.sheetnames:
        if normalizar(nome).startswith("REQUISI"):
            return wb[nome]
    for nome in wb.sheetnames:
        if normalizar(nome) not in ("ENVIO", "BANCO DE DADOS", "BC COLABORADORES"):
            return wb[nome]
    raise ErroMateriais("Não encontrei a folha de requisição no modelo.")


def _linha_cabecalho_requisicao(ws):
    for linha in range(1, min(ws.max_row, 30) + 1):
        if normalizar(ws.cell(linha, 1).value).startswith("COD"):
            return linha
    return 8


def _linha_rodape_requisicao(ws, inicio):
    for linha in range(inicio, ws.max_row + 1):
        if normalizar(ws.cell(linha, 1).value).startswith("INFORMACOES COMPLEMENTARES"):
            return linha
    return None


def _intervalo_banco(ws, inicio, fim, coluna):
    """Reaproveita o intervalo do Banco de Dados usado nas fórmulas atuais."""
    padrao = re.compile(r"'Banco de Dados'!\$[A-Z]+\$\d+:\$[A-Z]+\$\d+", re.I)
    for linha in range(inicio, fim + 1):
        valor = ws.cell(linha, coluna).value
        if isinstance(valor, str) and valor.startswith("="):
            achado = padrao.search(valor)
            if achado:
                return achado.group(0)
    return "'Banco de Dados'!$B$3:$D$11419"


def _copiar_estilo_linha(ws, origem, destino):
    ws.row_dimensions[destino].height = ws.row_dimensions[origem].height
    for coluna in range(1, 18):
        cel_origem = ws.cell(origem, coluna)
        cel_destino = ws.cell(destino, coluna)
        if cel_origem.has_style:
            cel_destino.font = copy(cel_origem.font)
            cel_destino.fill = copy(cel_origem.fill)
            cel_destino.border = copy(cel_origem.border)
            cel_destino.alignment = copy(cel_origem.alignment)
            cel_destino.number_format = cel_origem.number_format
            cel_destino.protection = copy(cel_origem.protection)


def _mesclagens_da_linha(ws, linha):
    resultado = []
    for intervalo in list(ws.merged_cells.ranges):
        if intervalo.min_row == linha and intervalo.max_row == linha:
            resultado.append((intervalo.min_col, intervalo.max_col))
    return resultado


def _preparar_linhas_requisicao(ws, inicio, quantidade):
    """
    Garante linhas de dados suficientes antes do rodapé, inserindo linhas
    (com estilo e mesclagens copiados) quando a requisição é maior que o
    modelo. Devolve (última linha de dados, linhas inseridas).
    """
    rodape = _linha_rodape_requisicao(ws, inicio)
    if rodape is None:
        ultima = inicio + max(quantidade, 1) - 1
        return ultima, 0
    # Linha em branco de respiro antes do rodapé não é linha de dados.
    ultima = rodape - 2
    capacidade = ultima - inicio + 1
    if quantidade <= capacidade:
        return ultima, 0
    faltam = quantidade - capacidade
    modelo = ultima  # última linha de dados existente
    mesclagens = _mesclagens_da_linha(ws, modelo)
    ws.insert_rows(rodape - 1, faltam)
    for deslocamento in range(faltam):
        nova = rodape - 1 + deslocamento
        _copiar_estilo_linha(ws, modelo, nova)
        for col_ini, col_fim in mesclagens:
            ws.merge_cells(start_row=nova, start_column=col_ini,
                           end_row=nova, end_column=col_fim)
    return ultima + faltam, faltam


def _escrever_formulas_requisicao(ws, inicio, ultima):
    """
    Alinha as fórmulas de cada linha de dados com a mesma linha da aba
    ENVIO (código, reserva, descrição/unidade via Banco de Dados e
    quantidade). O modelo preenchido de exemplo traz as primeiras linhas
    digitadas na mão e referências desencontradas; sem alinhar, a folha
    mostraria código de um material com quantidade de outro.
    """
    intervalo_desc = _intervalo_banco(ws, inicio, ultima, 5)
    intervalo_unid = _intervalo_banco(ws, inicio, ultima, 10)
    for linha in range(inicio, ultima + 1):
        envio = linha - inicio + 2  # primeira linha de dados da ENVIO é a 2
        ws.cell(linha, 1).value = f'=IF(ENVIO!A{envio}="","",ENVIO!A{envio})'
        ws.cell(linha, 2).value = f"=ENVIO!D{envio}"
        ws.cell(linha, 5).value = (
            f'=IFERROR(VLOOKUP(A{linha},{intervalo_desc},2,0),"")'
        )
        ws.cell(linha, 10).value = (
            f'=IFERROR(VLOOKUP(A{linha},{intervalo_unid},3,0),"")'
        )
        ws.cell(linha, 11).value = f"=ENVIO!C{envio}"
        # Colunas preenchidas depois (expedido/aplicado/devolução): limpar
        # resíduo do modelo preenchido.
        for coluna in (13, 14, 15):
            ws.cell(linha, coluna).value = None


def gerar_programacao(entrada, caminho_modelo, caminho_saida, reservas, cabecalho,
                      on_log=None, on_progresso=None, permitir_sem_reserva=False):
    exigir_openpyxl()
    if not caminho_modelo or not os.path.isfile(caminho_modelo):
        raise ErroMateriais(
            "Selecione o modelo da requisição de materiais "
            "(a planilha com as abas REQUISIÇÃO, ENVIO e Banco de Dados)."
        )
    itens, excluidos_d = itens_programacao(entrada)
    if not itens:
        raise ErroMateriais(
            "Nenhum material com QTD_REQUISITAR maior que zero "
            "(fora o .D). Nada para requisitar."
        )
    mascaras_usadas = sorted({i["mascara"] for i in itens if i["mascara"]})
    sem_reserva = [m for m in mascaras_usadas if not str(reservas.get(m, "")).strip()]
    if sem_reserva and not permitir_sem_reserva:
        raise ErroMateriais(
            "Falta digitar a reserva de: "
            + ", ".join(MASCARAS[m] for m in sem_reserva)
        )

    if on_log:
        on_log(f"Programação: {len(itens)} materiais a requisitar.")
    if on_progresso:
        on_progresso(20)
    try:
        wb = openpyxl.load_workbook(caminho_modelo)
    except Exception as exc:
        raise ErroMateriais(f"Não consegui abrir o modelo da requisição:\n{exc}")
    if "ENVIO" not in wb.sheetnames:
        raise ErroMateriais("O modelo não tem a aba ENVIO.")
    envio = wb["ENVIO"]
    folha = _achar_folha_requisicao(wb)

    # Limpa a ENVIO antiga e escreve código, descrição, quantidade, reserva.
    ultima_limpeza = max(envio.max_row, len(itens) + 1)
    for linha in range(2, ultima_limpeza + 1):
        for coluna in range(1, 5):
            envio.cell(linha, coluna).value = None
    for indice, item in enumerate(itens):
        linha = indice + 2
        envio.cell(linha, 1).value = item["codigo"]
        envio.cell(linha, 2).value = item["descricao"]
        envio.cell(linha, 3).value = qtd_limpa(item["qtd_requisitar"])
        envio.cell(linha, 4).value = codigo_limpo(reservas.get(item["mascara"], ""))

    # Cabeçalho da folha (campos digitados na tela; vazio limpa o modelo).
    folha["C4"] = cabecalho.get("projeto", "") or None
    folha["G4"] = cabecalho.get("descricao", "") or None
    folha["K4"] = cabecalho.get("municipio", "") or None
    folha["D5"] = cabecalho.get("setor", "") or None
    data_texto = str(cabecalho.get("data_retirada", "") or "").strip()
    if data_texto:
        try:
            folha["H5"] = datetime.strptime(data_texto, "%d/%m/%Y")
            folha["H5"].number_format = "DD/MM/YYYY"
        except ValueError:
            raise ErroMateriais(
                "Data de retirada inválida. Use o formato DD/MM/AAAA, "
                f"por exemplo 18/12/2026. Você digitou: {data_texto}"
            )
    else:
        folha["H5"] = None
    folha["G6"] = cabecalho.get("encarregado", "") or None
    folha["K6"] = cabecalho.get("solicitante", "") or None

    cabecalho_linha = _linha_cabecalho_requisicao(folha)
    inicio = cabecalho_linha + 1
    ultima, inseridas = _preparar_linhas_requisicao(folha, inicio, len(itens))
    _escrever_formulas_requisicao(folha, inicio, ultima)

    try:
        wb.calculation.fullCalcOnLoad = True
    except Exception:
        pass
    if on_progresso:
        on_progresso(80)
    wb.save(caminho_saida)
    if on_progresso:
        on_progresso(100)

    return {
        "linhas": len(itens),
        "por_mascara": Counter(i["mascara"] or "?" for i in itens),
        "excluidos_d": excluidos_d,
        "linhas_inseridas": inseridas,
        "capacidade_folha": ultima - inicio + 1,
    }


# ---------------------------------------------------------------------------
# Modo FECHAMENTO — baixa de material
# ---------------------------------------------------------------------------

def itens_fechamento(entrada, criticos_extras):
    """
    Monta a movimentação do fechamento comparando projetado (TOMBADO
    PROJ) com baixado (ATENDIDO SAP):
    projetado > baixado -> BAIXA da diferença;
    projetado < baixado -> ESTORNO do excedente.

    Obrigatoriedade por máscara (regra do Nataniel):
    - .M, .S e .D: TODOS os materiais são obrigatórios, incluindo
      miscelânea. Entram sempre que há diferença a movimentar, mesmo
      se a situação vier ADERENTE (nada dessas máscaras pode ficar
      não aderente; linha zerada não é gerada).
    - .I: pode ficar com não aderentes, mas os CRÍTICOS do .I sempre
      movimentam (mesmo se vierem ADERENTE com diferença); a
      miscelânea do .I só entra quando está NÃO ADERENTE, como antes.
    - Sem máscara reconhecida: só NÃO ADERENTE, como antes.

    Sucata (.D/ODD): o projetado vem negativo (-4, -5, -6), porque o
    sistema entende que a sucata está saindo da obra; na prática é
    BAIXA. Exemplos: projetado -5 e atendido 0 -> BAIXA 5; projetado
    -5 e atendido 7 -> ESTORNO 2 (baixou a mais que o módulo).
    """
    resultado, avisos = [], []
    for item in entrada["itens"]:
        mascara = item["mascara"]
        classe = classificacao(item, criticos_extras)
        nao_aderente = item["situacao"].startswith("NAO")
        obrigatorio = (
            mascara in ("M", "S", "D")
            or (mascara == "I" and classe == "CRÍTICO")
        )
        if not obrigatorio and not nao_aderente:
            continue

        if mascara == "D":
            # Projetado negativo = quantidade de sucata a baixar. O
            # atendido da sucata ja baixada tambem vem negativo no
            # sistema (ex.: projetado -1, atendido -1 = aderente, sem
            # movimentacao), entao a comparacao e em modulo dos dois
            # lados: -5/0 -> BAIXA 5; -5/7 -> ESTORNO 2; -1/-1 -> nada.
            alvo = abs(item["tombado"]) if item["tombado"] < 0 else item["tombado"]
            baixado = abs(item["atendido"]) if item["tombado"] < 0 else item["atendido"]
            diferenca = round(alvo - baixado, 6)
        else:
            diferenca = round(item["tombado"] - item["atendido"], 6)

        if abs(diferenca) < 1e-9:
            if nao_aderente:
                avisos.append(
                    f"{item['codigo']} está NÃO ADERENTE mas projetado = baixado "
                    f"({qtd_limpa(item['tombado'])}); ficou de fora."
                )
            continue
        if diferenca > 0:
            operacao, quantidade = "BAIXA", diferenca
            conferencia = item["qtd_requisitar"]
        else:
            operacao, quantidade = "ESTORNO", -diferenca
            conferencia = item["qtd_devolver"]
        # Conferência com QTD_REQUISITAR/QTD_DEVOLVER só fora da sucata:
        # no .D essas colunas não refletem a regra do projetado negativo.
        if mascara != "D" and abs(conferencia - quantidade) > 1e-6:
            avisos.append(
                f"{item['codigo']}: {operacao} de {qtd_limpa(quantidade)} pela "
                f"comparação projetado x baixado, mas a coluna "
                f"{'QTD_REQUISITAR' if operacao == 'BAIXA' else 'QTD_DEVOLVER'} "
                f"marca {qtd_limpa(conferencia)}."
            )
        texto = normalizar(f"{item['familia']} {item['descricao']}")
        if mascara == "D":
            deposito = "SI99"
        elif "TRAFO" in texto or "TRANSFORMADOR" in texto:
            deposito = "SI19"
        else:
            deposito = "SI01"
        resultado.append({
            **item,
            "operacao": operacao,
            "quantidade": quantidade,
            "deposito": deposito,
            "classificacao": classe,
        })
    return resultado, avisos


def mascaras_com_movimentacao(entrada, modo, criticos_extras=None):
    """Máscaras que têm material para movimentar no modo escolhido.

    A tela usa isto para liberar só os campos de reserva necessários;
    os demais ficam visíveis, mas bloqueados.
    """
    if not entrada:
        return set()
    if modo == "programacao":
        itens, _excluidos = itens_programacao(entrada)
    else:
        itens, _avisos = itens_fechamento(entrada, criticos_extras or set())
    return {i["mascara"] for i in itens if i["mascara"] in MASCARAS}


def nome_arquivo_sugerido(entrada, modo):
    """Nome sugerido ao salvar, com o PEP da obra e o tipo da planilha."""
    prefixo = "requisicao" if modo == "programacao" else "baixa"
    pep = ""
    if entrada:
        candidatos = Counter(i["pep3"] for i in entrada["itens"] if i["pep3"])
        if candidatos:
            pep = candidatos.most_common(1)[0][0]
    pep_limpo = re.sub(r"[^A-Za-z0-9._-]+", "-", pep).strip("-.")
    return f"{prefixo}_{pep_limpo}.xlsx" if pep_limpo else f"{prefixo}_materiais.xlsx"


def gerar_fechamento(entrada, caminho_saida, reservas, criticos_extras,
                     on_log=None, on_progresso=None, permitir_sem_reserva=False):
    exigir_openpyxl()
    itens, avisos = itens_fechamento(entrada, criticos_extras)
    if not itens:
        raise ErroMateriais(
            "Nenhum material NÃO ADERENTE com diferença entre projetado e "
            "baixado. Nada para baixar nem estornar."
        )
    mascaras_usadas = sorted({i["mascara"] for i in itens if i["mascara"]})
    sem_reserva = [m for m in mascaras_usadas if not str(reservas.get(m, "")).strip()]
    if sem_reserva and not permitir_sem_reserva:
        raise ErroMateriais(
            "Falta digitar a reserva de: "
            + ", ".join(MASCARAS[m] for m in sem_reserva)
        )

    if on_log:
        on_log(f"Fechamento: {len(itens)} linhas de baixa/estorno.")
    if on_progresso:
        on_progresso(30)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CONSOLIDADO"
    titulos = ["PEP", "CODIGO", "DESCRIÇÃO", "RESERVA", "UNID", "QTD",
               "DEPOSITO", "OPERAÇÃO", "TIPO", "CLASSIFICAÇÃO"]
    larguras = [26, 13, 46, 13, 8, 9, 11, 12, 8, 16]
    fonte_titulo = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    fundo_titulo = PatternFill("solid", fgColor="003A63")
    fonte = Font(name="Arial", size=11)
    borda = Border(*(Side(style="thin", color="B0B0B0"),) * 4)
    centro = Alignment(horizontal="center", vertical="center")

    for coluna, (titulo, largura) in enumerate(zip(titulos, larguras), start=1):
        celula = ws.cell(1, coluna, titulo)
        celula.font = fonte_titulo
        celula.fill = fundo_titulo
        celula.alignment = centro
        celula.border = borda
        ws.column_dimensions[openpyxl.utils.get_column_letter(coluna)].width = largura

    for indice, item in enumerate(itens):
        linha = indice + 2
        valores = [
            item["pep4"], item["codigo"], item["descricao"],
            codigo_limpo(reservas.get(item["mascara"], "")),
            item["unidade"], qtd_limpa(item["quantidade"]),
            item["deposito"], item["operacao"], tipo_por_mascara(item.get("mascara")), item["classificacao"],
        ]
        fundo = PatternFill("solid", fgColor="DDEBF7") if indice % 2 == 0 else None
        for coluna, valor in enumerate(valores, start=1):
            celula = ws.cell(linha, coluna, valor)
            celula.font = fonte
            celula.border = borda
            if fundo:
                celula.fill = fundo
            if coluna not in (1, 3):
                celula.alignment = centro
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:J{len(itens) + 1}"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    if on_progresso:
        on_progresso(80)
    wb.save(caminho_saida)
    if on_progresso:
        on_progresso(100)

    return {
        "linhas": len(itens),
        "por_operacao": Counter(i["operacao"] for i in itens),
        "por_mascara": Counter(i["mascara"] or "?" for i in itens),
        "por_classificacao": Counter(i["classificacao"] for i in itens),
        "por_deposito": Counter(i["deposito"] for i in itens),
        "avisos": avisos,
    }

