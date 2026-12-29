"""
Lógica do Scraper Híbrido Wikiloc (programa original do Nataniel), sem a interface Tkinter.
Extração, carimbo, km da obra, Cloudflare, Chrome real e proteções preservados como estavam.
A interface do HUB chama processar_lista()/montar_mensagem_final() e redireciona os print()
deste módulo para a caixa de log (RedirecionadorLog continua disponível).
"""
import os
import sys

# ----- Proteções para o .exe sem console: erros ao abrir deixam de ser invisíveis -----

class _SaidaNula:
    """Sem console, sys.stdout/sys.stderr são None; isto evita erros em quem escreve neles."""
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
    """Sem console, um erro ao abrir o programa seria invisível: salva em ERRO_PROGRAMA.txt
    (na pasta do programa) e mostra uma janela com o erro."""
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

# ================= CERTIFICADOS HTTPS DO WINDOWS =================
# Deve ser inicializado antes de importar requests/urllib3.
# Mantém a validação SSL ativa, mas permite utilizar certificados confiáveis
# instalados no repositório de certificados do Windows.
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError as e:
    raise RuntimeError(
        "A dependência 'truststore' não está instalada. "
        "Execute: python -m pip install --upgrade truststore"
    ) from e

import time
import re
import shutil
import subprocess
import math
import base64
import queue
import requests
import threading
import json
from datetime import datetime
from html import unescape as html_unescape
from urllib.parse import urlsplit, urlunsplit
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

# ================= CONFIGURAÇÕES (ajuste aqui se precisar) =================

# Numeração das fotos de um mesmo ponto de interesse: "... (1-5).jpg"
# (o Windows NÃO aceita "/" em nome de arquivo, por isso o separador é "-")
SEPARADOR_NUMERACAO = "-"
NUMERAR_PONTO_COM_UMA_FOTO = False   # True = também escreve "(1-1)" quando o ponto só tem 1 foto

# Cálculo do km da obra (sem contar voltas / círculos / vai-e-vem)
TOLERANCIA_REPETICAO_M = 20   # trecho a menos de X metros de um trecho já percorrido = repetido
PASSO_REAMOSTRAGEM_M = 5      # a rota é "re-desenhada" com um ponto a cada X metros
MIN_PONTOS_ROTA = 30          # mínimo de pontos para considerar que algo é a rota

# Vários links em sequência
PAUSA_ENTRE_LINKS_S = 3       # espera entre uma trilha e a próxima

# Ritmo do carrossel e verificação humana (Cloudflare)
PAUSA_ENTRE_FOTOS_MS = 1200   # pausa depois de cada foto (ritmo mais humano; aumente p/ 2000 se o desafio aparecer muito)
LIMITE_VERIFICACAO_S = 300    # quanto tempo o programa espera você clicar na caixinha "Confirme que é humano"
# Perfil do navegador (guarda a sessão/cookies entre execuções, fora da pasta do .exe)
PASTA_PERFIL_NAVEGADOR = os.path.join(os.path.expanduser("~"), "WikilocScraper_perfil")

# Navegador: por padrão usa o Google Chrome INSTALADO no computador (aberto normalmente, com perfil
# próprio do programa) e o programa se conecta a ele. É o mesmo Chrome que você usa no dia a dia,
# o que costuma ser bem mais aceito pelo Cloudflare do que o Chromium controlado direto pelo Playwright.
# Se o Chrome não for encontrado, cai automaticamente no Chromium do Playwright.
USAR_CHROME_REAL = True
PASTA_PERFIL_CHROME = os.path.join(os.path.expanduser("~"), "WikilocScraper_perfil_chrome")
PORTA_DEPURACAO = 9333

# ================= NAVEGADOR LOCAL (pasta "Navegador" ao lado do programa) =================

def configurar_navegador_local():
    """Se existir uma pasta 'Navegador' ao lado do .exe (ou do .py), manda o Playwright usar os
    navegadores que estão nela. Não mexe em nada se PLAYWRIGHT_BROWSERS_PATH já estiver definida
    ou se a pasta não existir. Devolve o caminho usado (ou None)."""
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        return None
    bases = []
    comp = globals().get("__compiled__")          # existe só no programa compilado pelo Nuitka
    if comp is not None and getattr(comp, "containing_dir", None):
        bases.append(comp.containing_dir)
    bases += [
        os.path.dirname(os.path.abspath(sys.argv[0])),
        os.path.dirname(os.path.abspath(sys.executable)),
        os.getcwd(),
    ]
    for base in bases:
        candidata = os.path.join(base, "Navegador")
        if os.path.isdir(candidata):
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = candidata
            return candidata
    return None

# ================= LOG NA PRÓPRIA JANELA (substitui o CMD) =================

class RedirecionadorLog:
    """Faz todo print() ir para a janela do programa (e para o console, se existir).
    Com o .exe sem console, sys.stdout seria None; isto evita qualquer problema."""
    def __init__(self, fila, original=None):
        self.fila = fila
        self.original = original

    def write(self, texto):
        if not texto:
            return 0
        try:
            if self.original is not None:
                self.original.write(texto)
        except Exception:
            pass
        self.fila.put(texto)
        return len(texto)

    def flush(self):
        pass

    def isatty(self):
        return False

# ================= FUNÇÕES DE APOIO E TRATAMENTO =================

def limpar_nome_arquivo(nome):
    nome_limpo = re.sub(r'[\\/*?:"<>|]', " ", nome)
    nome_limpo = nome_limpo.replace('\n', ' ').replace('\r', '')
    nome_limpo = re.sub(r'\s+', ' ', nome_limpo)
    return nome_limpo.strip()

def limpar_url_wikiloc(texto):
    """Aceita o link puro OU a mensagem inteira colada do WhatsApp e devolve a URL limpa da
    trilha (sem ?wa=share&utm_..., sem #, sem /photo-XXXX no final)."""
    if not texto:
        return ""
    m = re.search(r'(?:https?://)?(?:[\w-]+\.)*wikiloc\.com/[^\s<>"\']+', texto, re.IGNORECASE)
    if not m:
        return ""
    url = m.group(0).rstrip('.,;:!?)]}')
    if not re.match(r'https?://', url, re.IGNORECASE):
        url = "https://" + url
    partes = urlsplit(url)
    caminho = re.sub(r'/photo-\d+.*$', '', partes.path).rstrip('/')
    if not caminho:
        return ""
    return urlunsplit(("https", partes.netloc, caminho, "", ""))

def extrair_urls_wikiloc(texto):
    """Devolve TODAS as trilhas do Wikiloc achadas no texto (um ou vários links, ou várias
    mensagens do WhatsApp coladas juntas): limpas, sem repetir e na ordem em que aparecem."""
    urls, vistos = [], set()
    for m in re.finditer(r'(?:https?://)?(?:[\w-]+\.)*wikiloc\.com/[^\s<>"\']+', texto or "", re.IGNORECASE):
        url = limpar_url_wikiloc(m.group(0))
        if not url:
            continue
        m_id = re.search(r'-(\d+)$', urlsplit(url).path)
        chave = m_id.group(1) if m_id else url   # mesma trilha em www./pt. conta uma vez só
        if chave not in vistos:
            vistos.add(chave)
            urls.append(url)
    return urls

def nome_pasta_da_trilha(url):
    slug = urlsplit(url).path.rstrip('/').split('/')[-1]
    return limpar_nome_arquivo(slug)[:80] or "trilha"

def baixar_arquivo(url, caminho_salvar):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        resposta = requests.get(url, headers=headers, stream=True, timeout=15)
        if resposta.status_code == 200:
            with open(caminho_salvar, 'wb') as f:
                for chunk in resposta.iter_content(1024):
                    f.write(chunk)
            return True
    except Exception as e:
        print(f"   ❌ Erro download ({url}): {e}")
    return False

def buscar_coordenada_google_maps(municipio):
    if not municipio or not municipio.strip():
        return ""
    try:
        url = f"https://nominatim.openstreetmap.org/search?q={requests.utils.quote(municipio)}&format=json&limit=1"
        headers = {'User-Agent': 'SiprogWikilocScraper/1.0'}
        res = requests.get(url, headers=headers, timeout=5)
        if res.status_code == 200 and res.json():
            dados = res.json()[0]
            lat = f"{float(dados['lat']):.6f}".replace('.', ',')
            lng = f"{float(dados['lon']):.6f}".replace('.', ',')
            return f"{lat}, {lng}"
    except Exception:
        pass
    return ""

# ================= VERIFICAÇÃO HUMANA DO CLOUDFLARE =================

def _tem_desafio_cloudflare(page):
    """True se a página atual é a tela de verificação do Cloudflare ('Confirme que é humano')."""
    try:
        titulo = (page.title() or "").lower()
        if any(t in titulo for t in ("um momento", "just a moment", "un momento", "attention required")):
            return True
        if page.locator('iframe[src*="challenges.cloudflare.com"]').count() > 0:
            return True
        corpo = page.inner_text("body", timeout=2000).lower()
        return any(t in corpo for t in ("confirme que é humano", "verify you are human",
                                         "executando verificação de segurança"))
    except Exception:
        return False

def aguardar_verificacao_humana(page, limite_s=None):
    """Se o Cloudflare pedir verificação, espera VOCÊ resolver na janela do navegador e depois
    continua. Devolve True se não havia desafio ou se ele foi resolvido; False se estourou o tempo."""
    limite_s = limite_s or LIMITE_VERIFICACAO_S
    if not _tem_desafio_cloudflare(page):
        return True
    print("   🛑 O Wikiloc pediu verificação humana (Cloudflare).")
    print("   👉 Marque a caixinha 'Confirme que é humano' na janela do navegador. Aguardando...")
    try:
        import winsound
        winsound.MessageBeep()
    except Exception:
        pass
    fim = time.time() + limite_s
    while time.time() < fim:
        page.wait_for_timeout(1500)
        if not _tem_desafio_cloudflare(page):
            print("   ✅ Verificação concluída, continuando...")
            page.wait_for_timeout(2000)
            return True
    print("   ❌ Tempo esgotado esperando a verificação.")
    return False

# ================= NAVEGADOR (Chrome instalado + perfil próprio) =================

def _achar_chrome():
    candidatos = []
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            candidatos.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
    for nome in ("chrome", "chrome.exe"):
        achado = shutil.which(nome)
        if achado:
            candidatos.append(achado)
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None

def _chrome_pronto():
    """True se já existe um Chrome aceitando conexão do programa na porta configurada."""
    try:
        sessao = requests.Session()
        sessao.trust_env = False          # ignora proxy do sistema para o endereço local
        return sessao.get(f"http://127.0.0.1:{PORTA_DEPURACAO}/json/version", timeout=1.5).status_code == 200
    except Exception:
        return False

def abrir_navegador(p):
    """Devolve (context, page, encerrar). Tenta o Chrome instalado; se não der, usa o Chromium
    do Playwright com perfil persistente. Em ambos os casos a sessão (cookies) fica guardada."""
    if USAR_CHROME_REAL:
        proc = None
        try:
            if not _chrome_pronto():
                chrome = _achar_chrome()
                if not chrome:
                    raise RuntimeError("Google Chrome não encontrado")
                os.makedirs(PASTA_PERFIL_CHROME, exist_ok=True)
                proc = subprocess.Popen([
                    chrome,
                    f"--remote-debugging-port={PORTA_DEPURACAO}",
                    f"--user-data-dir={PASTA_PERFIL_CHROME}",
                    "--no-first-run", "--no-default-browser-check",
                    "about:blank",
                ], creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0))
                for _ in range(60):
                    if _chrome_pronto():
                        break
                    time.sleep(0.5)
                else:
                    raise RuntimeError("o Chrome não respondeu a tempo")
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORTA_DEPURACAO}")
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.pages[0] if context.pages else context.new_page()

            def encerrar():
                if proc is None:      # Chrome que já estava aberto antes: só desconecta
                    try:
                        browser.close()
                    except Exception:
                        pass
                    return
                try:                  # fecha o Chrome de forma limpa (garante que os cookies sejam salvos)
                    cdp = context.new_cdp_session(page)
                    cdp.send("Browser.close")
                except Exception:
                    pass
                try:
                    proc.wait(timeout=10)
                except Exception:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
            print("   🌐 Usando o Google Chrome instalado no computador.")
            return context, page, encerrar
        except Exception as e:
            print(f"   ⚠️ Não consegui usar o Chrome instalado ({e}). Usando o navegador do programa.")
            if proc is not None:
                try:
                    proc.terminate()
                except Exception:
                    pass

    perfil_pw = PASTA_PERFIL_NAVEGADOR + "_pw"
    os.makedirs(perfil_pw, exist_ok=True)
    context = p.chromium.launch_persistent_context(perfil_pw, headless=False)
    page = context.pages[0] if context.pages else context.new_page()

    def encerrar():
        try:
            context.close()
        except Exception:
            pass
    return context, page, encerrar

# ================= DOWNLOAD DAS FOTOS (pela sessão do próprio navegador) =================

_JS_BAIXAR = r"""
async (u) => {
  const r = await fetch(u, { credentials: 'include' });
  if (!r.ok) return null;
  const b = new Uint8Array(await r.arrayBuffer());
  let s = '';
  const n = 0x8000;
  for (let i = 0; i < b.length; i += n) s += String.fromCharCode.apply(null, b.subarray(i, i + n));
  return btoa(s);
}
"""

def _bytes_de_imagem_validos(dados):
    return bool(dados) and len(dados) > 500 and dados.lstrip()[:1] != b"<"   # descarta páginas HTML de bloqueio

def baixar_foto(page, context, url, caminho):
    """Baixa a foto usando a sessão do navegador (cookies da verificação). Ordem: 1) dentro da
    própria página; 2) requisição do navegador; 3) requests (método antigo, último recurso)."""
    try:
        b64 = page.evaluate(_JS_BAIXAR, url)
        if b64:
            dados = base64.b64decode(b64)
            if _bytes_de_imagem_validos(dados):
                with open(caminho, "wb") as f:
                    f.write(dados)
                return True
    except Exception:
        pass
    try:
        resp = context.request.get(url, headers={"Referer": "https://www.wikiloc.com/"}, timeout=20000)
        if resp.ok:
            dados = resp.body()
            if _bytes_de_imagem_validos(dados):
                with open(caminho, "wb") as f:
                    f.write(dados)
                return True
    except Exception:
        pass
    return baixar_arquivo(url, caminho)

def escrever_na_imagem(caminho_imagem, data_exec, coord_str, municipio, pep):
    try:
        img = Image.open(caminho_imagem)
        draw = ImageDraw.Draw(img, "RGBA")
        
        linhas = []
        if data_exec and data_exec.strip():
            linhas.append(data_exec.strip())
        if coord_str and coord_str.strip():
            linhas.append(coord_str.strip())
        if municipio and municipio.strip():
            linhas.append(municipio.strip())
        if pep and pep.strip():
            linhas.append(pep.strip())

        if not linhas:
            return 

        tamanho_fonte = max(22, int(img.height * 0.025))
        try:
            font = ImageFont.truetype("arial.ttf", tamanho_fonte)
        except IOError:
            font = ImageFont.load_default()

        larguras, alturas = [], []
        espacamento = 6 

        for linha in linhas:
            bbox = draw.textbbox((0, 0), linha, font=font)
            larguras.append(bbox[2] - bbox[0])
            alturas.append(bbox[3] - bbox[1])

        max_largura = max(larguras) if larguras else 100
        altura_linha = max(alturas) if alturas else 20
        altura_total = (altura_linha + espacamento) * len(linhas) - espacamento

        padding, margem_direita, margem_baixo = 12, 25, 25

        x_bloco_fundo = img.width - max_largura - margem_direita
        y_bloco_fundo = img.height - altura_total - margem_baixo

        retangulo_coord = [
            (x_bloco_fundo - padding, y_bloco_fundo - padding),
            (img.width - margem_direita + padding, y_bloco_fundo + altura_total + padding)
        ]
        draw.rectangle(retangulo_coord, fill=(0, 0, 0, 170))

        y_atual = y_bloco_fundo
        for linha in linhas:
            bbox = draw.textbbox((0, 0), linha, font=font)
            x_linha = (img.width - margem_direita) - (bbox[2] - bbox[0])
            draw.text((x_linha, y_atual), linha, font=font, fill=(255, 255, 255, 255))
            y_atual += altura_linha + espacamento

        img.save(caminho_imagem)
    except Exception as e:
        print(f"   ⚠️ Erro ao escrever na imagem: {e}")

# ================= NUMERAÇÃO DAS FOTOS POR PONTO DE INTERESSE =================

def numerar_fotos_por_ponto(registros):
    """Recebe as fotos na ordem do carrossel e renomeia cada uma com (posição-total) dentro do
    seu ponto de interesse. Ex.: '004 - 12-345 Torre (2-5).jpg'.
    Fotos seguidas com o mesmo nome de ponto formam um grupo; se a própria página trouxer um
    contador '(n/m)' que reinicia, isso também inicia um novo grupo."""
    grupos = []
    for reg in registros:
        if grupos:
            ant = grupos[-1][-1]
            mesmo_ponto = ant["ponto"] == reg["ponto"]
            reiniciou = (ant["idx_pagina"] is not None and reg["idx_pagina"] is not None
                         and reg["idx_pagina"] <= ant["idx_pagina"])
            if mesmo_ponto and not reiniciou:
                grupos[-1].append(reg)
                continue
        grupos.append([reg])

    for grupo in grupos:
        total = len(grupo)
        if total == 1 and not NUMERAR_PONTO_COM_UMA_FOTO:
            continue
        for pos, reg in enumerate(grupo, start=1):
            novo_nome = f"{reg['contador']:03d} - {reg['ponto']} ({pos}{SEPARADOR_NUMERACAO}{total}).jpg"
            novo_caminho = os.path.join(os.path.dirname(reg["caminho"]), novo_nome)
            try:
                os.replace(reg["caminho"], novo_caminho)
                reg["caminho"] = novo_caminho
            except OSError as e:
                print(f"   ⚠️ Não consegui renomear {os.path.basename(reg['caminho'])}: {e}")
    print(f"   ✅ {len(grupos)} ponto(s) de interesse identificados.")

# ================= KM DA OBRA (ROTA) =================

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def distancia_bruta_km(pontos):
    """Soma simples de todos os pontos da rota (conta voltas e círculos)."""
    total = 0.0
    for (la1, lo1), (la2, lo2) in zip(pontos, pontos[1:]):
        total += haversine_m(la1, lo1, la2, lo2)
    return total / 1000.0

def distancia_sem_repeticao_km(pontos, tolerancia_m=None, passo_m=None):
    """Extensão da rota contando cada trecho de chão UMA vez só.
    A rota é reamostrada (um ponto a cada passo_m); um ponto só soma distância se não estiver
    a menos de tolerancia_m de algum trecho percorrido bem antes. Assim, ficar rodando em
    círculos, parado com o GPS oscilando ou ir e voltar pelo mesmo caminho não infla o km."""
    tolerancia_m = tolerancia_m or TOLERANCIA_REPETICAO_M
    passo_m = passo_m or PASSO_REAMOSTRAGEM_M
    if len(pontos) < 2:
        return 0.0

    m_por_grau = 111195.0
    lat0 = sum(p[0] for p in pontos) / len(pontos)
    lon0 = pontos[0][1]
    kx = m_por_grau * math.cos(math.radians(lat0))
    xy = [((lo - lon0) * kx, (la - lat0) * m_por_grau) for la, lo in pontos]

    # 1) reamostragem em passos regulares
    amostras = [xy[0]]
    d = passo_m
    for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
        seg = math.hypot(x2 - x1, y2 - y1)
        if seg == 0:
            continue
        while d <= seg:
            t = d / seg
            amostras.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))
            d += passo_m
        d -= seg
    if math.hypot(xy[-1][0] - amostras[-1][0], xy[-1][1] - amostras[-1][1]) > 0:
        amostras.append(xy[-1])

    # 2) soma só o que é "chão novo"
    janela = int(math.ceil(2 * tolerancia_m / passo_m)) + 1   # ignora os vizinhos imediatos da própria rota
    tol2 = tolerancia_m ** 2
    grade = {}
    total = 0.0
    for i, (x, y) in enumerate(amostras):
        cx, cy = int(x // tolerancia_m), int(y // tolerancia_m)
        repetido = False
        if i >= janela:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in grade.get((cx + dx, cy + dy), ()):
                        if j <= i - janela:
                            xj, yj = amostras[j]
                            if (x - xj) ** 2 + (y - yj) ** 2 <= tol2:
                                repetido = True
                                break
                    if repetido:
                        break
                if repetido:
                    break
        grade.setdefault((cx, cy), []).append(i)
        if i > 0 and not repetido:
            total += math.hypot(x - amostras[i - 1][0], y - amostras[i - 1][1])
    return total / 1000.0

def _numero(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None

def _lista_para_pontos(lista, ordem_lonlat=False):
    """Tenta ler uma lista JSON como sequência de coordenadas -> [(lat, lon), ...]."""
    amostra = lista[:20]
    pontos = []
    if all(isinstance(x, dict) for x in amostra):
        for x in lista:
            if not isinstance(x, dict):
                continue
            lat = _numero(x.get("lat", x.get("latitude")))
            lon = _numero(x.get("lon", x.get("lng", x.get("long", x.get("longitude")))))
            if lat is not None and lon is not None:
                pontos.append((lat, lon))
    elif all(isinstance(x, (list, tuple)) and len(x) >= 2 for x in amostra):
        for x in lista:
            if not (isinstance(x, (list, tuple)) and len(x) >= 2):
                continue
            a, b = _numero(x[0]), _numero(x[1])
            if a is None or b is None:
                continue
            pontos.append((b, a) if ordem_lonlat else (a, b))
    else:
        return []
    pontos = [(la, lo) for la, lo in pontos
              if -90 <= la <= 90 and -180 <= lo <= 180 and not (la == 0 and lo == 0)]
    return pontos if len(pontos) >= MIN_PONTOS_ROTA else []

def _procurar_rota(obj, achados, origem, chave="", prof=0):
    """Varre qualquer JSON procurando listas que pareçam uma rota (muitos pontos lat/lon)."""
    if prof > 30:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                _procurar_rota(v, achados, origem, str(k), prof + 1)
            elif isinstance(v, str) and len(v) >= 40:
                _tentar_twkb_em_texto(v, achados, origem)
    elif isinstance(obj, list):
        if len(obj) >= MIN_PONTOS_ROTA:
            pts = _lista_para_pontos(obj, ordem_lonlat=(chave.lower() == "coordinates"))
            if pts:
                achados.append((f"{origem} [{chave}]", pts))
                return
        for item in obj:
            if isinstance(item, (dict, list)):
                _procurar_rota(item, achados, origem, chave, prof + 1)

def _varrer_html(html, achados):
    """Procura a rota dentro de blocos <script> com JSON embutido na página."""
    for m in re.finditer(r'<script[^>]*>(.*?)</script>', html, re.DOTALL | re.IGNORECASE):
        txt = m.group(1).strip()
        if len(txt) < 200 or not re.search(r'lat|coord|track', txt, re.IGNORECASE):
            continue
        candidatos = [txt]
        i, j = txt.find('{'), txt.rfind('}')
        if i > 0 and j > i:
            candidatos.append(txt[i:j + 1])
        for c in candidatos:
            if c[:1] in "{[":
                try:
                    _procurar_rota(json.loads(c), achados, "HTML")
                    break
                except Exception:
                    continue
    _tentar_twkb_em_texto(html, achados, "HTML")

def _monitorar_respostas(page, achados, urls_json):
    """Escuta as respostas JSON que a página recebe enquanto carrega (a rota costuma vir daí)."""
    def ao_responder(resp):
        try:
            tipo = (resp.headers.get("content-type") or "").lower()
            url = resp.url
            if "json" not in tipo and not url.lower().split("?")[0].endswith((".json", ".geojson")):
                return
            urls_json.append(url)
            _procurar_rota(resp.json(), achados, url.split("?")[0])
        except Exception:
            pass
    page.on("response", ao_responder)
    return ao_responder

# --- TWKB (formato binário compacto que o Wikiloc usa para guardar a rota, em base64) ---

def _varint(buf, i):
    valor, shift = 0, 0
    while True:
        b = buf[i]
        i += 1
        valor |= (b & 0x7F) << shift
        if not (b & 0x80):
            return valor, i
        shift += 7
        if shift > 63:
            raise ValueError("varint inválido")

def _zigzag(n):
    return (n >> 1) ^ -(n & 1)

def decodificar_twkb(buf):
    """Decodifica LineString (2) ou MultiLineString (5) em TWKB -> lista de segmentos [(x, y), ...].
    Levanta exceção se os bytes não forem um TWKB válido (usado como teste de validade)."""
    if len(buf) < 4:
        raise ValueError("curto demais")
    tipo = buf[0] & 0x0F
    if tipo not in (2, 5):
        raise ValueError("tipo não suportado")
    precisao = _zigzag(buf[0] >> 4)
    meta = buf[1]
    tem_bbox, tem_tam, tem_ids, tem_ext, vazio = meta & 1, meta & 2, meta & 4, meta & 8, meta & 16
    i, ndims = 2, 2
    if tem_ext:
        ext = buf[i]
        i += 1
        ndims += (1 if ext & 1 else 0) + (1 if ext & 2 else 0)
    if vazio:
        return []
    if tem_tam:
        _, i = _varint(buf, i)
    if tem_bbox:
        for _ in range(ndims * 2):
            _, i = _varint(buf, i)
    fator = 10.0 ** precisao
    ultimo = [0] * ndims

    def ler_pontos(i, n):
        if n > len(buf):
            raise ValueError("contagem absurda")
        pts = []
        for _ in range(n):
            for d in range(ndims):
                v, i = _varint(buf, i)
                ultimo[d] += _zigzag(v)
            pts.append((ultimo[0] / fator, ultimo[1] / fator))
        return pts, i

    segmentos = []
    if tipo == 2:
        n, i = _varint(buf, i)
        pts, i = ler_pontos(i, n)
        segmentos.append(pts)
    else:
        ngeo, i = _varint(buf, i)
        if ngeo > len(buf):
            raise ValueError("contagem absurda")
        if tem_ids:
            for _ in range(ngeo):
                _, i = _varint(buf, i)
        for _ in range(ngeo):
            n, i = _varint(buf, i)
            pts, i = ler_pontos(i, n)
            segmentos.append(pts)
    if i != len(buf):
        raise ValueError("sobraram bytes")
    return segmentos

_RE_BASE64 = re.compile(r'[A-Za-z0-9+/_-]{40,}={0,2}')

def _tentar_twkb_em_texto(texto, achados, origem):
    """Procura em um texto qualquer (HTML, JSON) strings em base64 que sejam uma rota em TWKB."""
    if not texto or len(texto) < 40:
        return
    texto = texto.replace("\\/", "/")
    texto = re.sub(r'\\u002[Ff]', '/', texto)
    texto = re.sub(r'\\u002[Bb]', '+', texto)
    texto = re.sub(r'\\u003[Dd]', '=', texto)
    for m in _RE_BASE64.finditer(texto):
        s = m.group(0).rstrip("=").replace("-", "+").replace("_", "/")
        if len(s) % 4 == 1:
            continue
        try:
            bruto = base64.b64decode(s + "=" * (-len(s) % 4))
            segmentos = decodificar_twkb(bruto)
        except Exception:
            continue
        pts = [(y, x) for seg in segmentos for (x, y) in seg]        # TWKB guarda (x=lon, y=lat)
        pts = [(la, lo) for la, lo in pts if -90 <= la <= 90 and -180 <= lo <= 180]
        if len(pts) >= MIN_PONTOS_ROTA:
            achados.append((f"{origem} [TWKB]", pts))

# --- Rota lida direto do mapa que já está aberto no navegador (Leaflet / GL) ---

JS_ROTA_NO_NAVEGADOR = r"""
() => {
  const mapas = [];
  const globais = [];
  const add = (v) => { if (v && !mapas.includes(v)) mapas.push(v); };
  try { if (typeof trailMap !== 'undefined') add(trailMap); } catch (e) {}
  let chaves = [];
  try { chaves = Object.keys(window); } catch (e) {}
  for (const k of chaves) {
    try {
      const v = window[k];
      if (/map|trail|track|leaflet/i.test(k)) globais.push(k + ':' + typeof v);
      if (v && v !== window && typeof v.eachLayer === 'function') add(v);
      else if (v && v !== window && typeof v.getStyle === 'function' && typeof v.getSource === 'function') add(v);
    } catch (e) {}
  }
  const achatar = (arr, out) => {
    for (const x of arr) {
      if (Array.isArray(x)) achatar(x, out);
      else if (x && typeof x.lat === 'number' && typeof x.lng === 'number') out.push([x.lat, x.lng]);
    }
  };
  const linhas = [], geojsons = [];
  for (const m of mapas) {
    try {
      if (typeof m.eachLayer === 'function') {
        m.eachLayer((l) => {
          try {
            if (typeof l.getLatLngs === 'function') {
              const pts = [];
              achatar(l.getLatLngs(), pts);
              if (pts.length >= 2) linhas.push(pts);
            }
          } catch (e) {}
        });
      }
      if (typeof m.getStyle === 'function' && typeof m.getSource === 'function') {
        const fontes = (m.getStyle() || {}).sources || {};
        for (const id of Object.keys(fontes)) {
          try {
            const s = m.getSource(id);
            const d = s && (s._data || (typeof s.serialize === 'function' ? s.serialize().data : null));
            if (d && typeof d === 'object') geojsons.push(d);
          } catch (e) {}
        }
      }
    } catch (e) {}
  }
  return { linhas: linhas, geojsons: geojsons, globais: globais.slice(0, 60) };
}
"""

def _coletar_do_navegador(page, achados, diag):
    """Pede ao navegador as linhas desenhadas no mapa da trilha. Devolve quantas rotas candidatas achou."""
    try:
        dados = page.evaluate(JS_ROTA_NO_NAVEGADOR) or {}
    except Exception as e:
        print(f"   ⚠️ Não consegui ler o mapa da página: {e}")
        return 0
    diag["globais"] = dados.get("globais", [])
    linhas = dados.get("linhas", [])
    diag["linhas_leaflet"] = len(linhas)
    adicionadas, todas = 0, []
    for k, linha in enumerate(linhas, start=1):
        pts = []
        for par in linha:
            la, lo = _numero(par[0]), _numero(par[1])
            if la is not None and lo is not None and -90 <= la <= 90 and -180 <= lo <= 180:
                pts.append((la, lo))
        todas.extend(pts)
        if len(pts) >= MIN_PONTOS_ROTA:
            achados.append((f"Mapa [linha {k}]", pts))
            adicionadas += 1
    if adicionadas > 1:
        achados.append(("Mapa [todas as linhas]", todas))
    for gj in dados.get("geojsons", []):
        antes = len(achados)
        _procurar_rota(gj, achados, "Mapa GL")
        adicionadas += len(achados) - antes
    return adicionadas

# --- Distância que o próprio Wikiloc mostra na página (usada para conferir a rota) ---

def _parse_numero(txt):
    txt = txt.strip().strip(".,")
    if "," in txt and "." in txt:
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    elif "," in txt:
        txt = txt.replace(",", ".")
    try:
        return float(txt)
    except ValueError:
        return None

def ler_distancia_pagina(page):
    try:
        texto = page.inner_text("body", timeout=5000)
    except Exception:
        return None
    m = re.search(r'(?:Dist[aâ]ncia|Distance)\s*[:\-]?\s*([\d.,]+)\s*(km|mi)\b', texto, re.IGNORECASE)
    if not m:
        return None
    valor = _parse_numero(m.group(1))
    if not valor or valor <= 0:
        return None
    return valor * 1.609344 if m.group(2).lower() == "mi" else valor

def _parece_rota(pts):
    """Descarta listas que não são uma rota de verdade: sem extensão (tudo no mesmo lugar) ou
    com saltos enormes entre pontos."""
    passos = sorted(haversine_m(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:]))
    if not passos:
        return False
    return sum(passos) / 1000.0 >= 0.05 and passos[len(passos) // 2] <= 1500

def _validar_pelas_fotos(pontos, ancoras):
    """Confere (e, se preciso, inverte lat/lon) usando as coordenadas das fotos como referência:
    as fotos estão ao longo da trilha, então a rota certa passa perto delas."""
    if not ancoras:
        return pontos
    melhor = None
    for variante in (pontos, [(lo, la) for la, lo in pontos if -90 <= lo <= 90]):
        if len(variante) < MIN_PONTOS_ROTA:
            continue
        dist = min(haversine_m(a[0], a[1], p[0], p[1]) for a in ancoras[:3] for p in variante)
        if melhor is None or dist < melhor[0]:
            melhor = (dist, variante)
    if melhor and melhor[0] <= 2000:
        return melhor[1]
    return None

def analisar_rota(html, achados, coordenadas_map, km_pagina=None):
    """Escolhe a melhor rota entre todas as candidatas. Se o Wikiloc informou a distância da
    trilha, vence a candidata cujo comprimento mais se aproxima dela (rota de verdade)."""
    _varrer_html(html, achados)
    if not achados:
        return None
    ancoras = []
    for valor in coordenadas_map.values():
        try:
            lat, lon = [float(s) for s in valor.split(",")]
            ancoras.append((lat, lon))
        except Exception:
            continue
    validos = []
    for origem, pontos in sorted(achados, key=lambda c: len(c[1]), reverse=True)[:12]:
        pts = _validar_pelas_fotos(pontos, ancoras)
        if not pts or not _parece_rota(pts):
            continue
        validos.append((origem, pts, distancia_bruta_km(pts)))
    if not validos:
        return None
    if km_pagina:
        validos.sort(key=lambda v: abs(math.log(v[2] / km_pagina)))
    else:
        validos.sort(key=lambda v: len(v[1]), reverse=True)
    origem, pts, bruto = validos[0]
    desvio = abs(bruto - km_pagina) / km_pagina if km_pagina else None
    if desvio is not None and desvio > 0.5:
        return None   # nada que bata com a distância do Wikiloc: melhor não confiar
    return {
        "origem": origem,
        "pontos": len(pts),
        "km_bruto": bruto,
        "km_obra": distancia_sem_repeticao_km(pts),
        "desvio": desvio,
        "candidatos": [(o, len(p), b) for o, p, b in validos[:5]],
    }

def fmt_km(km):
    return f"{km:.2f}".replace(".", ",") + " km"

def _km_da_trilha(r):
    """(valor, estimado). 'estimado' = não deu para traçar a rota e o valor é o km informado pelo
    próprio Wikiloc (inclui voltas)."""
    if r.get("km_obra") is not None:
        return r["km_obra"], False
    if r.get("km_wikiloc"):
        return r["km_wikiloc"], True
    return None, False

def salvar_resumo_km(pasta, url, info, km_wikiloc=None):
    try:
        caminho = os.path.join(pasta, "KM_TOTAL.txt")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(f"Trilha: {url}\n")
            f.write(f"Processado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n")
            if info:
                f.write(f"KM DA OBRA (sem voltas/repetições): {fmt_km(info['km_obra'])}\n")
                f.write(f"KM bruto (soma de todos os pontos da rota): {fmt_km(info['km_bruto'])}\n")
                f.write(f"Pontos da rota analisados: {info['pontos']}\n")
            else:
                f.write("Não foi possível traçar a rota; o km abaixo é só o informado pelo Wikiloc.\n")
            if km_wikiloc:
                f.write(f"KM informado pelo Wikiloc (inclui voltas, sem filtro): {fmt_km(km_wikiloc)}\n")
        print(f"   📝 Resumo salvo em: {caminho}")
    except Exception as e:
        print(f"   ⚠️ Não consegui salvar o KM_TOTAL.txt: {e}")

def salvar_diagnostico_rota(pasta, urls_json, diag, html, km_pagina):
    """Quando a rota não é encontrada, guarda pistas do que a página tem (para eu ajustar o código)."""
    try:
        caminho = os.path.join(pasta, "DIAGNOSTICO_ROTA.txt")
        baixo = (html or "").lower()
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n")
            f.write(f"Distância lida na página: {km_pagina}\n")
            f.write(f"Linhas encontradas no mapa: {diag.get('linhas_leaflet')}\n")
            f.write(f"Variáveis globais com cara de mapa: {diag.get('globais')}\n")
            f.write(f"Tamanho do HTML: {len(html or '')}\n")
            for kw in ("twkb", "mapdata", "trailmap", "geometry", "coordinates", "polyline", "linestring", "leaflet"):
                f.write(f"Ocorrências de '{kw}' no HTML: {baixo.count(kw)}\n")
            maiores = sorted(len(m.group(0)) for m in _RE_BASE64.finditer(html or ""))[-5:]
            f.write(f"Maiores blocos tipo base64 no HTML (tamanhos): {maiores}\n")
            f.write("Respostas JSON recebidas pela página:\n")
            for u in urls_json[:40]:
                f.write(f"  - {u[:200]}\n")
    except Exception as e:
        print(f"   ⚠️ Não consegui salvar o diagnóstico: {e}")

# ================= COORDENADAS DAS FOTOS (cada ID com a coordenada do SEU objeto) =================

def _ler_latlon(d):
    """Lê (lat, lon) de um dict, aceitando variações de nome e coordenadas aninhadas."""
    lat = _numero(next((d[k] for k in ("lat", "latitude") if k in d), None))
    lon = _numero(next((d[k] for k in ("lon", "lng", "long", "longitude") if k in d), None))
    if lat is None or lon is None:
        lat = lon = None
        for k in ("coordinates", "coordinate", "position", "location", "latlng", "point", "geo"):
            v = d.get(k)
            if isinstance(v, dict):
                r = _ler_latlon(v)
                if r:
                    return r
            elif isinstance(v, (list, tuple)) and len(v) >= 2:
                a, b = _numero(v[0]), _numero(v[1])
                if a is not None and b is not None:
                    lat, lon = (b, a) if k == "coordinates" else (a, b)   # GeoJSON = [lon, lat]
                    break
    if lat is None or lon is None:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    return lat, lon

def _id_foto(d, dentro_de_fotos):
    for v in d.values():
        if isinstance(v, str):
            m = re.search(r'photo-(\d+)', v)
            if m:
                return m.group(1)
    for k in ("photoId", "photo_id", "idPhoto"):
        if d.get(k) not in (None, ""):
            return str(d[k])
    if dentro_de_fotos and d.get("id") not in (None, ""):
        return str(d["id"])
    return None

def _chave_waypoint(chave):
    return any(t in chave.lower() for t in ("waypoint", "wpt", "poi", "marker", "pontos"))

def _coletar_fotos(obj, mapa, herdado=None, chave_pai="", prof=0):
    """Percorre o JSON ligando cada foto à coordenada do PRÓPRIO objeto. Fotos dentro de um ponto
    de interesse (waypoint) herdam a coordenada dele. O ponto inicial/trilha NÃO é herdado."""
    if prof > 25:
        return
    if isinstance(obj, dict):
        proprio = _ler_latlon(obj)
        coord = proprio or herdado
        em_fotos = any(t in chave_pai.lower() for t in ("photo", "foto", "image", "picture"))
        pid = _id_foto(obj, em_fotos)
        if pid and coord and pid not in mapa:
            mapa[pid] = f"{coord[0]}, {coord[1]}"
        coord_filhos = proprio if (proprio and _chave_waypoint(chave_pai)) else None
        if coord_filhos:
            for k, v in obj.items():
                if isinstance(v, list) and any(t in k.lower() for t in ("photo", "foto", "image", "picture")):
                    for item in v:
                        if isinstance(item, (int, str)) and str(item).isdigit():
                            mapa.setdefault(str(item), f"{coord_filhos[0]}, {coord_filhos[1]}")
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                _coletar_fotos(v, mapa, coord_filhos, str(k), prof + 1)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                _coletar_fotos(item, mapa, herdado, chave_pai, prof + 1)

def _json_balanceado(texto, i):
    """Devolve o trecho JSON que começa em texto[i] ('[' ou '{') até o fecho correspondente."""
    fecha_de = {"[": "]", "{": "}"}
    if i >= len(texto) or texto[i] not in fecha_de:
        return None
    prof, em_str, esc = 0, False, False
    for j in range(i, min(len(texto), i + 3_000_000)):
        c = texto[j]
        if em_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                em_str = False
            continue
        if c == '"':
            em_str = True
        elif c in "[{":
            prof += 1
        elif c in "]}":
            prof -= 1
            if prof == 0:
                return texto[i:j + 1]
    return None

def _coordenadas_por_json(html):
    """Nível 1: lê as listas JSON de fotos/pontos da página de forma estruturada."""
    mapa = {}
    textos = [html]
    if "&quot;" in html:
        textos.append(html_unescape(html))
    for texto in textos:
        for k, m in enumerate(re.finditer(r'"(\w*(?:photo|foto|waypoint|wpt|poi|image|picture)\w*)"\s*:\s*(?=\[)', texto, re.IGNORECASE)):
            if k >= 60:
                break
            bruto = _json_balanceado(texto, m.end())
            if not bruto:
                continue
            try:
                _coletar_fotos(json.loads(bruto), mapa, None, m.group(1))
            except Exception:
                continue
    return mapa

def _coordenadas_por_objeto(html):
    """Nível 2: olha cada objeto {...} isoladamente; o ID da foto e a coordenada precisam estar
    DENTRO do mesmo objeto (nunca cruza para o objeto vizinho)."""
    mapa = {}
    textos = [html]
    if "&quot;" in html:
        textos.append(html_unescape(html))
    for texto in textos:
        for m in re.finditer(r'\{[^{}]*\}', texto):
            obj = m.group(0)
            if "lat" not in obj:
                continue
            mlat = re.search(r'["\']?\blat(?:itude)?["\']?\s*:\s*"?(-?\d+(?:\.\d+)?)', obj)
            mlon = re.search(r'["\']?\bl(?:ongitude|ong|on|ng)["\']?\s*:\s*"?(-?\d+(?:\.\d+)?)', obj)
            if not (mlat and mlon):
                continue
            mid = re.search(r'photo-(\d+)', obj) or re.search(r'["\']?(?:photoId|photo_id)["\']?\s*:\s*"?(\d+)', obj)
            if mid:
                mapa.setdefault(mid.group(1), f"{mlat.group(1)}, {mlon.group(1)}")
    return mapa

def _coordenadas_varredura_antiga(html):
    """Último recurso (o método antigo). Pode deslocar coordenadas, pois casa o ID com a próxima
    coordenada do texto, mesmo que ela seja de outro ponto."""
    mapa = {}
    try:
        bloco_json = re.search(r'\"photos\"\s*:\s*(\[\{.*?\}\])', html)
        if bloco_json:
            for foto in json.loads(bloco_json.group(1)):
                pid = str(foto.get('id', ''))
                lat = foto.get('lat')
                lon = foto.get('lon') or foto.get('lng')
                if pid and lat and lon:
                    mapa[pid] = f"{lat}, {lon}"
    except Exception:
        pass
    if not mapa:
        padroes_gps = re.findall(r'photo-(\d+)[^>]*?lat["\']?\s*:\s*(-?\d+\.\d+)[^>]*?l[no][ng]["\']?\s*:\s*(-?\d+\.\d+)', html, re.IGNORECASE)
        for p_id, lat, lon in padroes_gps:
            mapa[p_id] = f"{lat}, {lon}"
    return mapa

def _mesma_coord(a, b):
    try:
        la1, lo1 = [float(x) for x in a.split(",")]
        la2, lo2 = [float(x) for x in b.split(",")]
        return abs(la1 - la2) < 1e-6 and abs(lo1 - lo2) < 1e-6
    except Exception:
        return a == b

def salvar_diagnostico_fotos(pasta, html):
    """Guarda trechos crus da página para diagnóstico quando nenhum método estruturado funcionou."""
    try:
        os.makedirs(pasta, exist_ok=True)
        caminho = os.path.join(pasta, "DIAGNOSTICO_FOTOS.txt")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n")
            for k, m in enumerate(re.finditer(r'photo-(\d+)', html)):
                if k >= 3:
                    break
                i = m.start()
                f.write(f"--- trecho {k + 1} (photo-{m.group(1)}) ---\n{html[max(0, i - 400):i + 600]}\n\n")
            m = re.search(r'"photos"\s*:\s*\[', html)
            if m:
                f.write("--- início do bloco \"photos\" ---\n" + html[m.start():m.start() + 1500] + "\n")
        print(f"   🧪 Salvei o DIAGNOSTICO_FOTOS.txt na pasta (me envie se as coordenadas continuarem trocadas).")
    except Exception as e:
        print(f"   ⚠️ Não consegui salvar o diagnóstico das fotos: {e}")

def extrair_coordenadas_fotos(html, pasta_destino):
    """Devolve {id_da_foto: 'lat, lon'}. Tenta do método mais confiável ao menos confiável."""
    por_json = _coordenadas_por_json(html)
    por_objeto = _coordenadas_por_objeto(html)
    antiga = _coordenadas_varredura_antiga(html)
    print(f"   📊 JSON estruturado: {len(por_json)} fotos | por objeto: {len(por_objeto)} | método antigo: {len(antiga)}")
    if por_json:
        escolhido, nome = por_json, "JSON estruturado"
    elif por_objeto:
        escolhido, nome = por_objeto, "objeto a objeto"
    else:
        escolhido, nome = antiga, "varredura antiga (último recurso)"
        salvar_diagnostico_fotos(pasta_destino, html)
    print(f"   ✅ Coordenadas das fotos lidas por: {nome}")
    if escolhido is not antiga and antiga:
        divergentes = sum(1 for k, v in antiga.items() if k in escolhido and not _mesma_coord(escolhido[k], v))
        if divergentes:
            print(f"   🔧 O método antigo associaria coordenada errada a {divergentes} de {len(antiga)} fotos (corrigido).")
    return escolhido

# ================= LÓGICA HÍBRIDA (EXTRAÇÃO + CARROSSEL) =================

def processo_scraping(url_entrada, pasta_destino, iniciar_zero, data_exec, municipio, pep):
    resultado = {"fotos": 0, "km_bruto": None, "km_obra": None, "km_wikiloc": None}
    inicio_contador = 0 if iniciar_zero else 1
    print("\n" + "="*50)
    print("▶️ INICIANDO EXTRAÇÃO HÍBRIDA (Mapeamento + Carrossel)...")
    print("="*50 + "\n")

    url_base_trilha = limpar_url_wikiloc(url_entrada)
    if not url_base_trilha:
        print("❌ Não encontrei um link do Wikiloc no texto informado.")
        return resultado
    print(f"🔗 Link tratado: {url_base_trilha}")

    os.makedirs(pasta_destino, exist_ok=True)
    coord_municipio_fallback = buscar_coordenada_google_maps(municipio)
    registros_fotos = []   # (arquivo, ponto, contador) para numerar por ponto de interesse no final

    with sync_playwright() as p:
        # Chrome instalado (ou Chromium do Playwright, se não houver) com perfil próprio: mantém a
        # sessão/cookies, inclusive a verificação do Cloudflare, entre trilhas e execuções.
        context, page, encerrar_navegador = abrir_navegador(p)

        achados_rota, urls_json = [], []
        ouvinte_rota = _monitorar_respostas(page, achados_rota, urls_json)

        try:
            print(f"🌍 [Passo 1] Acessando a trilha e mapeando coordenadas...")
            page.goto(url_base_trilha, timeout=60000)
            page.wait_for_load_state('domcontentloaded')
            if not aguardar_verificacao_humana(page):
                print("❌ Não foi possível passar da verificação do Cloudflare. Trilha ignorada.")
                return resultado
            page.wait_for_timeout(5000)

            try:
                page.remove_listener("response", ouvinte_rota)
            except Exception:
                pass

            html = page.content()
            coordenadas_map = {}

            print("🔍 Vasculhando o código-fonte em busca de dados...")
            coordenadas_map = extrair_coordenadas_fotos(html, pasta_destino)

            # ========================================================
            # KM DA OBRA (a partir da rota da trilha)
            # ========================================================
            print("\n📏 Calculando o km da obra pela rota...")
            diag_js, html_atual = {}, html
            try:
                km_pagina = ler_distancia_pagina(page)
                resultado["km_wikiloc"] = km_pagina
                if km_pagina:
                    print(f"   ℹ️ Distância informada pelo Wikiloc: {fmt_km(km_pagina)}")
                n_rotas = _coletar_do_navegador(page, achados_rota, diag_js)
                if n_rotas == 0:
                    print("   ⏳ Aguardando o mapa carregar...")
                    page.wait_for_timeout(5000)
                    _coletar_do_navegador(page, achados_rota, diag_js)
                try:
                    html_atual = page.content()
                except Exception:
                    pass
                info_rota = analisar_rota(html_atual, achados_rota, coordenadas_map, km_pagina)
                if info_rota:
                    resultado["km_bruto"] = info_rota["km_bruto"]
                    resultado["km_obra"] = info_rota["km_obra"]
                    print(f"   📍 Rota encontrada ({info_rota['origem']}): {info_rota['pontos']} pontos")
                    print(f"   ➡️ KM bruto (todos os pontos): {fmt_km(info_rota['km_bruto'])}")
                    print(f"   ✅ KM DA OBRA (sem voltas/círculos): {fmt_km(info_rota['km_obra'])}")
                    if info_rota["desvio"] is not None and info_rota["desvio"] > 0.25:
                        print(f"   ⚠️ O km bruto difere {info_rota['desvio']*100:.0f}% do informado pelo Wikiloc; confira.")
                    salvar_resumo_km(pasta_destino, url_base_trilha, info_rota, km_pagina)
                else:
                    print("   ⚠️ Não consegui localizar a rota nos dados da página.")
                    if km_pagina:
                        print(f"   ℹ️ Usando o km informado pelo Wikiloc ({fmt_km(km_pagina)}), que inclui eventuais voltas.")
                        salvar_resumo_km(pasta_destino, url_base_trilha, None, km_pagina)
                    salvar_diagnostico_rota(pasta_destino, urls_json, diag_js, html_atual, km_pagina)
                    print("   🧪 Salvei o DIAGNOSTICO_ROTA.txt na pasta (útil se o km continuar falhando).")
            except Exception as e:
                print(f"   ⚠️ Erro ao calcular o km: {e}")

            ids_fotos = []
            padroes_links = re.findall(r'href=["\'][^"\']*?/photo-(\d+)["\']', html)
            for pid in padroes_links:
                if pid not in ids_fotos and pid in coordenadas_map:
                    ids_fotos.append(pid)
            
            if not ids_fotos:
                ids_fotos = list(coordenadas_map.keys())

            if not ids_fotos:
                print("❌ Não foi possível mapear os IDs das fotos.")
                return resultado

            primeiro_id = ids_fotos[0]
            print(f"📍 Mapeamento concluído! Encontradas {len(ids_fotos)} fotos com GPS no índice.")
            
            print("🎯 Tentando abrir o carrossel de fotos...")
            carrossel_aberto = False

            try:
                btn_ver_mais = page.get_by_role(
                    "button",
                    name=re.compile(r"Ver mais fotos|See more photos|View more photos|Ver más fotos", re.IGNORECASE)
                ).first
                if btn_ver_mais.is_visible():
                    btn_ver_mais.click()
                    page.wait_for_timeout(1000)
                    page.locator("span").nth(2).click()
                    page.wait_for_timeout(3000)
                    carrossel_aberto = True
            except Exception:
                pass 

            # Se o Cloudflare apareceu ao abrir o carrossel, espera você resolver
            if not aguardar_verificacao_humana(page):
                print("❌ Não foi possível passar da verificação do Cloudflare ao abrir o carrossel.")
                return resultado

            # Garante que a varredura comece na primeira foto identificada no índice.
            # A abertura visual do carrossel pode manter selecionada uma foto intermediária.
            match_aberta = re.search(r'photo-(\d+)', page.url)
            id_aberto = match_aberta.group(1) if match_aberta else None
            print(f"   ID inicial do índice de fotos com GPS: {primeiro_id}")
            print(f"   ID selecionado ao abrir o carrossel: {id_aberto or 'não identificado'}")

            if id_aberto != primeiro_id:
                if carrossel_aberto:
                    print(f"   Alinhando o carrossel: {id_aberto or 'sem ID'} -> {primeiro_id}")
                else:
                    print("⚠️ Forçando abertura via URL exata da primeira foto do índice...")

                page.goto(f"{url_base_trilha}/photo-{primeiro_id}", timeout=60000)
                page.wait_for_load_state('domcontentloaded')
                if not aguardar_verificacao_humana(page):
                    print("❌ Não foi possível passar da verificação do Cloudflare na primeira foto.")
                    return resultado
                page.wait_for_timeout(3000)

            # Confirma a posição antes de iniciar os downloads.
            match_confirmacao = re.search(r'photo-(\d+)', page.url)
            id_confirmado = match_confirmacao.group(1) if match_confirmacao else None
            print(f"   ID confirmado para início da extração: {id_confirmado or 'não identificado'}")
            if id_confirmado != primeiro_id:
                print("   ⚠️ Não foi possível confirmar a primeira foto; a extração pode começar fora de ordem.")

            print("\n🚀 [Passo 2] Varrendo o carrossel e carimbando imagens...")
            
            fotos_processadas = 0
            ids_visitados = set()
            contador_global = inicio_contador
            
            ultima_coordenada_valida = coord_municipio_fallback 
            ultimo_src_baixado = None # MEMÓRIA DA IMAGEM PARA EVITAR DESSINCRONIZAÇÃO
            
            while True:
                try:
                    # Se a verificação do Cloudflare reaparecer no meio do carrossel, espera você resolver
                    if not aguardar_verificacao_humana(page):
                        print("❌ Verificação do Cloudflare não resolvida. Interrompendo o carrossel.")
                        break

                    url_atual = page.url
                    match = re.search(r'photo-(\d+)', url_atual)
                    
                    if not match:
                        print("⚠️ URL não parece ser uma foto. Saindo do carrossel...")
                        break
                        
                    id_atual = match.group(1)
                    
                    if id_atual in ids_visitados:
                        print("🛑 Carrossel deu a volta! Finalizando...")
                        break
                        
                    ids_visitados.add(id_atual)

                    # ========================================================
                    # TRAVA 1: AGUARDAR O DOM (HTML) ATUALIZAR A IMAGEM
                    # ========================================================
                    src_imagem = None
                    temp_src = None
                    for _ in range(20): 
                        img_elem = page.locator('xpath=/html/body/div[2]/section/div[1]/div/figure[2]/img')
                        if img_elem.count() == 0:
                            img_elem = page.locator('img[src*="wikiloc.com/wikiloc/images/"]').first
                        
                        if img_elem.count() > 0:
                            temp_src = img_elem.get_attribute("src")
                            if temp_src and temp_src != ultimo_src_baixado:
                                src_imagem = temp_src
                                break
                        page.wait_for_timeout(200)

                    if not src_imagem:
                        print(f"⚠️ Aviso: A imagem do ID {id_atual} demorou a atualizar o src. Tentando forçar...")
                        src_imagem = temp_src 
                        
                    # ========================================================
                    # HERANÇA DE COORDENADAS
                    # ========================================================
                    if id_atual in coordenadas_map:
                        coord_final = coordenadas_map[id_atual]
                        ultima_coordenada_valida = coord_final 
                    else:
                        coord_final = ultima_coordenada_valida 

                    # ========================================================
                    # LOG DE DEBUG SOLICITADO
                    # ========================================================
                    print("\n" + "-"*35)
                    print("--- DEBUG SINC ---")
                    print(f"PHOTO-ID: {id_atual}")
                    print(f"URL ATUAL: {url_atual}")
                    print(f"SRC DA IMAGEM: {src_imagem}")
                    print(f"COORDENADA ASSOCIADA: {coord_final}")
                    print("-" * 35)

                    bloco_info = page.locator('xpath=/html/body/div[2]/aside/div[1]/p')
                    texto_info = f"Ponto_{id_atual}"
                    if bloco_info.count() > 0:
                        try:
                            texto_info = bloco_info.inner_text(timeout=2000)
                        except:
                            pass
                    
                    # contador "(n/m)" que a própria página coloca no fim do texto (se existir)
                    idx_pagina = None
                    m_cont = re.search(r'\((\d+)\s*/\s*\d+\)\s*$', texto_info.strip())
                    if m_cont:
                        idx_pagina = int(m_cont.group(1))
                            
                    nome_base = re.sub(r'\(\d+/\d+\)$', '', texto_info).strip()
                    padrao_estrutura = re.search(r'(\d{1,2}/\d{3,4}.*)', nome_base)
                    
                    if padrao_estrutura:
                        nome_ponto_seguro = padrao_estrutura.group(1).strip().replace('/', '-')
                    else:
                        nome_ponto_seguro = limpar_nome_arquivo(nome_base.split(' - ')[-1].strip())
                        
                    if not nome_ponto_seguro:
                        nome_ponto_seguro = f"Ponto_{id_atual}"

                    nome_arquivo = f"{contador_global:03d} - {nome_ponto_seguro}.jpg"
                    caminho_completo = os.path.join(pasta_destino, nome_arquivo)

                    if src_imagem:
                        fotos_processadas += 1
                        print(f"📸 [{fotos_processadas}] Salvando: {nome_arquivo}", end=" ")
                        
                        if baixar_foto(page, context, src_imagem, caminho_completo):
                            escrever_na_imagem(caminho_completo, data_exec, coord_final, municipio, pep)
                            log_coord = coord_final if coord_final else "Sem Coordenada"
                            print(f"✅ OK! [{log_coord}]")
                            registros_fotos.append({
                                "caminho": caminho_completo,
                                "ponto": nome_ponto_seguro,
                                "contador": contador_global,
                                "idx_pagina": idx_pagina,
                            })
                            contador_global += 1
                        else:
                            print("⚠️ Falha no download")
                    else:
                        print("⚠️ Imagem não encontrada de forma alguma.")

                    ultimo_src_baixado = src_imagem 

                    page.locator('xpath=/html/body/div[2]/section/div[1]/button[1]').click()
                    
                    # ========================================================
                    # TRAVA 2: AGUARDAR A URL MUDAR DE VERDADE
                    # ========================================================
                    try:
                        page.wait_for_function(f"window.location.href !== '{url_atual}'", timeout=3000)
                        page.wait_for_timeout(300) 
                    except Exception:
                        pass 

                    # Ritmo mais humano entre uma foto e outra
                    page.wait_for_timeout(PAUSA_ENTRE_FOTOS_MS)

                except Exception as e:
                    print(f"⚠️ Erro navegando no carrossel: {e}")
                    break

        except Exception as e:
            print(f"\n❌ ERRO CRÍTICO: {e}")
        
        finally:
            if registros_fotos:
                print("\n🔢 Numerando as fotos por ponto de interesse...")
                try:
                    numerar_fotos_por_ponto(registros_fotos)
                except Exception as e:
                    print(f"   ⚠️ Erro ao numerar as fotos: {e}")
            resultado["fotos"] = len(registros_fotos)
            print("-" * 50)
            print(f"🏁 PROCESSO FINALIZADO! Arquivos salvos em: {pasta_destino}")
            encerrar_navegador()

    return resultado

# ================= VÁRIAS TRILHAS EM SEQUÊNCIA =================

def salvar_resumo_geral(pasta_base, resultados):
    try:
        os.makedirs(pasta_base, exist_ok=True)
        caminho = os.path.join(pasta_base, "RESUMO_GERAL.txt")
        soma, com_km, estimadas = 0.0, 0, 0
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(f"Processado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n")
            f.write(f"Trilhas processadas: {len(resultados)}\n\n")
            for n, r in enumerate(resultados, start=1):
                f.write(f"{n}) {r.get('url', '')}\n")
                f.write(f"   Pasta: {r.get('pasta', '')}\n")
                f.write(f"   Fotos salvas: {r.get('fotos', 0)}\n")
                km, estimado = _km_da_trilha(r)
                if km is None:
                    f.write("   KM da obra: não obtido\n")
                elif estimado:
                    f.write(f"   KM (informado pelo Wikiloc, inclui voltas): {fmt_km(km)}  *\n")
                    soma += km
                    com_km += 1
                    estimadas += 1
                else:
                    f.write(f"   KM da obra: {fmt_km(km)} (bruto: {fmt_km(r['km_bruto'])})\n")
                    soma += km
                    com_km += 1
                f.write("\n")
            f.write(f"KM TOTAL DA OBRA (soma): {fmt_km(soma)}\n")
            if estimadas:
                f.write(f"* {estimadas} trilha(s) sem rota traçada: foi somado o km informado pelo Wikiloc (inclui voltas).\n")
            if com_km < len(resultados):
                f.write(f"Atenção: só {com_km} de {len(resultados)} trilhas tiveram km.\n")
        print(f"\n📝 Resumo geral salvo em: {caminho}")
    except Exception as e:
        print(f"⚠️ Não consegui salvar o RESUMO_GERAL.txt: {e}")

def processar_lista(urls, pasta_base, iniciar_zero, data_exec, municipio, pep):
    """Processa uma trilha por vez. Com 1 link, salva direto na pasta escolhida (como antes);
    com 2 ou mais, cada trilha ganha a sua própria subpasta (a contagem 001, 002... recomeça)."""
    total = len(urls)
    resultados = []
    for n, url in enumerate(urls, start=1):
        print("\n" + "#" * 50)
        print(f"📦 TRILHA {n}/{total}: {url}")
        print("#" * 50)
        pasta = pasta_base if total == 1 else os.path.join(pasta_base, nome_pasta_da_trilha(url))
        try:
            res = processo_scraping(url, pasta, iniciar_zero, data_exec, municipio, pep)
        except Exception as e:
            print(f"❌ Erro inesperado nesta trilha (seguindo para a próxima): {e}")
            res = {"fotos": 0, "km_bruto": None, "km_obra": None}
        res["url"], res["pasta"] = url, pasta
        resultados.append(res)
        if n < total:
            time.sleep(PAUSA_ENTRE_LINKS_S)
    if total > 1:
        salvar_resumo_geral(pasta_base, resultados)
    return resultados

def montar_mensagem_final(resultados):
    if not resultados:
        return "O processo terminou com erro (veja o log)."
    if len(resultados) == 1:
        r = resultados[0]
        msg = "Download e estamparia finalizados!"
        km, estimado = _km_da_trilha(r)
        if km is None:
            msg += "\n\nNão consegui obter o km (veja o log)."
        elif estimado:
            msg += ("\n\nNão consegui traçar a rota. KM informado pelo Wikiloc (inclui voltas): "
                    f"{fmt_km(km)}")
        else:
            msg += (f"\n\nKM da obra (sem voltas/repetições): {fmt_km(km)}"
                    f"\nKM bruto da rota: {fmt_km(r['km_bruto'])}")
        return msg
    linhas = [f"Processo finalizado: {len(resultados)} trilhas.\n"]
    soma, com_km, estimadas = 0.0, 0, 0
    for n, r in enumerate(resultados, start=1):
        km, estimado = _km_da_trilha(r)
        if km is None:
            txt = "km não obtido"
        else:
            soma += km
            com_km += 1
            txt = fmt_km(km) + (" *" if estimado else "")
            estimadas += 1 if estimado else 0
        linhas.append(f"{n}) {nome_pasta_da_trilha(r['url'])[:40]}: {r.get('fotos', 0)} fotos | {txt}")
    linhas.append(f"\nKM TOTAL DA OBRA (soma): {fmt_km(soma)}")
    if estimadas:
        linhas.append(f"* sem rota traçada: km informado pelo Wikiloc (inclui voltas)")
    if com_km < len(resultados):
        linhas.append(f"(só {com_km} de {len(resultados)} trilhas tiveram km)")
    linhas.append("\nO resumo ficou salvo em RESUMO_GERAL.txt, na pasta escolhida.")
    return "\n".join(linhas)

