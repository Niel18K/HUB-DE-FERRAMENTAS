"""
Lógica do Compactador Zip v7.4 (programa original do Nataniel), sem a interface Tkinter.
O processamento foi preservado; a interface do HUB conversa com este módulo por callbacks
(on_log, on_progresso, on_status) passados para processar_lista().
"""
import os
import sys
import zipfile
import shutil
import subprocess
import configparser
import re
import threading
from PIL import Image, ImageOps
from datetime import datetime

# ================= MÁGICA ANTI-BUG DO WINDOWS =================
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    class SHFILEINFO(ctypes.Structure):
        _fields_ = [("hIcon", wintypes.HANDLE),
                    ("iIcon", ctypes.c_int),
                    ("dwAttributes", wintypes.DWORD),
                    ("szDisplayName", wintypes.WCHAR * 260),
                    ("szTypeName", wintypes.WCHAR * 80)]

def aplicar_vacina_windows(pasta_mae):
    if sys.platform != "win32": return
    # Assinatura declarada: sem isto, em processo 64 bits o ctypes pode
    # truncar ponteiros e derrubar o programa inteiro (crash nativo).
    try:
        _shget = ctypes.windll.shell32.SHGetFileInfoW
        _shget.argtypes = [wintypes.LPCWSTR, wintypes.DWORD,
                           ctypes.POINTER(SHFILEINFO), wintypes.UINT, wintypes.UINT]
        _shget.restype = ctypes.c_size_t
    except Exception:
        pass
    SHGFI_DISPLAYNAME = 0x000000200
    teve_correcao = False

    for item in os.listdir(pasta_mae):
        caminho_completo = os.path.join(pasta_mae, item)
        if os.path.isdir(caminho_completo):
            info = SHFILEINFO()
            ctypes.windll.shell32.SHGetFileInfoW(caminho_completo, 0, ctypes.byref(info), ctypes.sizeof(info), SHGFI_DISPLAYNAME)
            nome_mascara = info.szDisplayName

            if nome_mascara and nome_mascara != item:
                novo_caminho = os.path.join(pasta_mae, nome_mascara)
                ini_path = os.path.join(caminho_completo, "desktop.ini")
                
                if os.path.exists(ini_path):
                    try:
                        os.chmod(ini_path, 0o777)
                        os.remove(ini_path)
                    except: pass
                try:
                    os.rename(caminho_completo, novo_caminho)
                    adicionar_log(f"🛠️ VACINA APLICADA: '{item}' -> '{nome_mascara}'")
                    teve_correcao = True
                except Exception: pass
    
    if teve_correcao:
        adicionar_log("✅ Sanitização concluída: Máscaras do Windows removidas.")

# ================= CONFIGURAÇÕES GERAIS =================
USUARIO_PATH = os.path.expanduser("~")
PASTA_SAIDA_RAIZ = os.path.join(USUARIO_PATH, "Downloads", "zips_gerados")
PASTA_BUFFER = os.path.join(PASTA_SAIDA_RAIZ, "buffer_temp")
TAMANHO_MAX_ZIP = 9.5 * 1024 * 1024  

EXTENSOES_IMAGEM = (".jpg", ".jpeg", ".png", ".webp")
EXTENSOES_VIDEO = (".mp4", ".mov", ".avi", ".mkv")

LOG_AUDITORIA = []
LOG_CALLBACK = None  # a interface do HUB registra aqui para receber cada linha do log

try:
    import imageio_ffmpeg
    FFMPEG_BINARY = imageio_ffmpeg.get_ffmpeg_exe()
    if not os.path.exists(FFMPEG_BINARY):
        FFMPEG_BINARY = "ffmpeg"
except Exception:
    FFMPEG_BINARY = "ffmpeg"

# ================= FUNÇÕES DE APOIO =================
def ordenacao_humana(texto):
    return [int(c) if c.isdigit() else c.lower() for c in re.split('([0-9]+)', texto)]

def adicionar_log(mensagem):
    timestamp = datetime.now().strftime("%H:%M:%S")
    linha = f"[{timestamp}] {mensagem}"
    print(linha)
    LOG_AUDITORIA.append(linha)
    if LOG_CALLBACK is not None:
        try:
            LOG_CALLBACK(linha)
        except Exception:
            pass

def salvar_relatorio_final():
    caminho_log = os.path.join(PASTA_SAIDA_RAIZ, f"Relatorio_Geral_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    with open(caminho_log, "w", encoding="utf-8") as f:
        f.write("RELATÓRIO DE PROCESSAMENTO - MASTER EDITION v7.4\n")
        f.write("=================================================================\n")
        f.write(f"Data: {datetime.now().strftime('%d/%m/%Y')}\n\n")
        for linha in LOG_AUDITORIA:
            f.write(linha + "\n")
    return caminho_log

def limpar_ambiente_inicial():
    adicionar_log("🧹 Limpando diretório raiz para o novo processamento...")
    if os.path.exists(PASTA_SAIDA_RAIZ):
        try: 
            shutil.rmtree(PASTA_SAIDA_RAIZ)
        except Exception as e: 
            adicionar_log(f"⚠️ Erro ao limpar a pasta: {e}")
            pass
            
    os.makedirs(PASTA_SAIDA_RAIZ, exist_ok=True)
    limpar_buffer()

def limpar_buffer():
    if os.path.exists(PASTA_BUFFER):
        try: shutil.rmtree(PASTA_BUFFER)
        except: pass
    os.makedirs(PASTA_BUFFER, exist_ok=True)

def contar_arquivos_totais(pastas_mae):
    total = 0
    for pasta in pastas_mae:
        for r, d, f in os.walk(pasta):
            for file in f:
                if not file.startswith("~$") and "_temp" not in file and file.lower() not in ["desktop.ini", "thumbs.db"]:
                    total += 1
    return total

# ================= FUNÇÕES DE MÍDIA =================
def processar_imagem(caminho_input, caminho_destino):
    try:
        os.makedirs(os.path.dirname(caminho_destino), exist_ok=True)
        with Image.open(caminho_input) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.thumbnail((1280, 1280)) 
            img.save(caminho_destino, "JPEG", quality=75, optimize=True)
        return True
    except Exception as e:
        adicionar_log(f"ERRO Imagem {os.path.basename(caminho_input)}: {e}")
        return False

def processar_video(caminho_input, caminho_destino, duracao_maxima):
    os.makedirs(os.path.dirname(caminho_destino), exist_ok=True)
    ffmpeg_cmd = f'"{FFMPEG_BINARY}"'
    
    comando_str = (
        f'{ffmpeg_cmd} -y -hide_banner -loglevel error '
        f'-ss 0 -t {duracao_maxima} '
        f'-i "{caminho_input}" '
        f'-vf "scale=-2:1080,format=yuv420p,fps=25" '
        f'-c:v libx264 -preset veryfast -crf 32 '
        f'-c:a aac -b:a 32k -ac 1 '
        f'-movflags +faststart '
        f'"{caminho_destino}"'
    )
    
    try:
        if sys.platform == "win32":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            subprocess.run(
                comando_str, 
                shell=True, 
                check=True, 
                startupinfo=startupinfo, 
                creationflags=subprocess.CREATE_NO_WINDOW,  # 0x08000000: ffmpeg sem piscar CMD 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL
            )
        else:
            subprocess.run(comando_str, shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
        return True
    except Exception as e:
        adicionar_log(f"ERRO Vídeo {os.path.basename(caminho_input)}: {e}")
        return False

# ================= EMPACOTAMENTO INTELIGENTE =================
def criar_zips_do_buffer(nome_base_zip, pasta_destino_especifica):
    os.makedirs(pasta_destino_especifica, exist_ok=True)
    arquivos_para_zipar = []
    
    for r, d, f in os.walk(PASTA_BUFFER):
        for file in f:
            full_path = os.path.join(r, file)
            rel_path = os.path.relpath(full_path, PASTA_BUFFER)
            size = os.path.getsize(full_path)
            arquivos_para_zipar.append({'path': full_path, 'arcname': rel_path, 'size': size})
    
    if not arquivos_para_zipar:
        return

    arquivos_para_zipar.sort(key=lambda x: ordenacao_humana(x['arcname']))

    pastas_agrupadas = {}
    for item in arquivos_para_zipar:
        partes = item['arcname'].split(os.sep)
        chave_pasta = partes[0] if len(partes) > 1 else "Arquivos_Raiz"
        if chave_pasta not in pastas_agrupadas:
            pastas_agrupadas[chave_pasta] = []
        pastas_agrupadas[chave_pasta].append(item)

    zip_idx = 1
    current_size = 0
    zip_name_file = f"{nome_base_zip}.zip"
    current_zip_path = os.path.join(pasta_destino_especifica, zip_name_file)
    
    while os.path.exists(current_zip_path):
        zip_idx += 1
        zip_name_file = f"{nome_base_zip} ({zip_idx}).zip"
        current_zip_path = os.path.join(pasta_destino_especifica, zip_name_file)

    zf = zipfile.ZipFile(current_zip_path, "w", zipfile.ZIP_DEFLATED)
    adicionar_log(f"  📦 ZIP Volume {zip_idx} Iniciado")

    for nome_pasta, itens in pastas_agrupadas.items():
        tamanho_total_pasta = sum(i['size'] for i in itens)
        
        if tamanho_total_pasta > TAMANHO_MAX_ZIP:
            for item in itens:
                if current_size > 0 and current_size + item['size'] > TAMANHO_MAX_ZIP:
                    zf.close()
                    zip_idx += 1
                    zip_name_file = f"{nome_base_zip} ({zip_idx}).zip"
                    current_zip_path = os.path.join(pasta_destino_especifica, zip_name_file)
                    
                    while os.path.exists(current_zip_path):
                        zip_idx += 1
                        zip_name_file = f"{nome_base_zip} ({zip_idx}).zip"
                        current_zip_path = os.path.join(pasta_destino_especifica, zip_name_file)
                        
                    zf = zipfile.ZipFile(current_zip_path, "w", zipfile.ZIP_DEFLATED)
                    current_size = 0
                
                zf.write(item['path'], item['arcname'])
                current_size += item['size']
        else:
            if current_size > 0 and current_size + tamanho_total_pasta > TAMANHO_MAX_ZIP:
                zf.close()
                zip_idx += 1
                zip_name_file = f"{nome_base_zip} ({zip_idx}).zip"
                current_zip_path = os.path.join(pasta_destino_especifica, zip_name_file)
                
                while os.path.exists(current_zip_path):
                    zip_idx += 1
                    zip_name_file = f"{nome_base_zip} ({zip_idx}).zip"
                    current_zip_path = os.path.join(pasta_destino_especifica, zip_name_file)

                zf = zipfile.ZipFile(current_zip_path, "w", zipfile.ZIP_DEFLATED)
                current_size = 0
            
            for item in itens:
                zf.write(item['path'], item['arcname'])
                current_size += item['size']
    
    zf.close()
    limpar_buffer()

# ================= LÓGICA DE PROCESSAMENTO =================
def processar_lista(obras_configuradas, pasta_saida=None, on_progresso=None, on_status=None):
    """Processa a fila de obras. obras_configuradas = [(caminho, "SEPARADO"|"JUNTO"), ...].
    on_progresso(pct) e on_status(texto) são callbacks opcionais da interface.
    Devolve dict com ok/mensagem/pasta_saida. Quem pergunta se limpa a lista é a interface."""
    global PASTA_SAIDA_RAIZ, PASTA_BUFFER
    if pasta_saida:
        PASTA_SAIDA_RAIZ = pasta_saida
        PASTA_BUFFER = os.path.join(PASTA_SAIDA_RAIZ, "buffer_temp")

    def _status(texto):
        if on_status is not None:
            on_status(texto)

    def _progresso(pct):
        if on_progresso is not None:
            on_progresso(pct)
    limpar_ambiente_inicial()
    LOG_AUDITORIA.clear()
    
    pastas_apenas = [obra[0] for obra in obras_configuradas]
    
    adicionar_log("=== INICIANDO PROTOCOLO DE SEGURANÇA ===")
    for pasta in pastas_apenas:
        _status(f"Lendo Verdadeira Face em: {os.path.basename(pasta)}...")
        aplicar_vacina_windows(pasta)
    adicionar_log("=== PROTOCOLO DE SEGURANÇA CONCLUÍDO ===")

    _status("Calculando carga de trabalho real...")
    
    total_arquivos_global = contar_arquivos_totais(pastas_apenas)
    arquivos_processados_count = 0
    
    if total_arquivos_global == 0:
        _status("Pronto para trabalhar.")
        return {"ok": False, "mensagem": "Nenhum arquivo válido encontrado nas pastas selecionadas.",
                "pasta_saida": PASTA_SAIDA_RAIZ}

    adicionar_log("INICIANDO PROCESSAMENTO")

    for pasta_mae, modo in obras_configuradas:
        duracao = 10 if modo == "SEPARADO" else 5
        nome_obra_mae = os.path.basename(pasta_mae)
        pasta_saida_desta_obra = os.path.join(PASTA_SAIDA_RAIZ, nome_obra_mae)
        os.makedirs(pasta_saida_desta_obra, exist_ok=True)
        
        adicionar_log(f"📂 Iniciando Obra: {nome_obra_mae} [{modo}]")

        itens_a_processar = []
        if modo == "SEPARADO":
            subitens = [os.path.join(pasta_mae, x) for x in os.listdir(pasta_mae) if os.path.isdir(os.path.join(pasta_mae, x))]
            subitens.sort(key=lambda x: ordenacao_humana(os.path.basename(x)))
            itens_a_processar = subitens if subitens else [pasta_mae]
        else:
            itens_a_processar = [pasta_mae]

        for alvo in itens_a_processar:
            nome_alvo = os.path.basename(alvo)
            if modo == "JUNTO": nome_alvo = nome_obra_mae

            adicionar_log(f"  🔹 Lendo dados de: {nome_alvo}")
            
            tem_arquivos_no_alvo = False
            for r, d, f in os.walk(alvo):
                for file in f:
                    if not file.startswith("~$") and "_temp" not in file and file.lower() not in ["desktop.ini", "thumbs.db"]:
                        arquivos_processados_count += 1
                        progresso_pct = (arquivos_processados_count / total_arquivos_global) * 100
                        _progresso(progresso_pct)
                        _status(f"Processando: {file[:25]}... ({int(progresso_pct)}%)")
                        
                        caminho_origem = os.path.join(r, file)
                        sub_caminho_interno = os.path.relpath(caminho_origem, alvo)
                        caminho_buffer_base = os.path.join(PASTA_BUFFER, nome_alvo, sub_caminho_interno)
                        
                        base_sem_ext = os.path.splitext(caminho_buffer_base)[0]
                        sucesso = False
                        
                        # SISTEMA ANTI-COLISÃO 
                        if file.lower().endswith(EXTENSOES_VIDEO):
                            caminho_buffer = base_sem_ext + ".mp4"
                            contador = 1
                            while os.path.exists(caminho_buffer):
                                caminho_buffer = f"{base_sem_ext}_{contador}.mp4"
                                contador += 1
                            sucesso = processar_video(caminho_origem, caminho_buffer, duracao)
                            
                        elif file.lower().endswith(EXTENSOES_IMAGEM):
                            caminho_buffer = base_sem_ext + ".jpg"
                            contador = 1
                            while os.path.exists(caminho_buffer):
                                caminho_buffer = f"{base_sem_ext}_{contador}.jpg"
                                contador += 1
                            sucesso = processar_imagem(caminho_origem, caminho_buffer)
                            
                        else:
                            ext_original = os.path.splitext(file)[1]
                            caminho_buffer = base_sem_ext + ext_original
                            contador = 1
                            while os.path.exists(caminho_buffer):
                                caminho_buffer = f"{base_sem_ext}_{contador}{ext_original}"
                                contador += 1
                            try:
                                os.makedirs(os.path.dirname(caminho_buffer), exist_ok=True)
                                shutil.copy2(caminho_origem, caminho_buffer)
                                sucesso = True
                            except Exception as e:
                                adicionar_log(f"ERRO ao copiar {file}: {e}")
                                sucesso = False
                        
                        if sucesso: tem_arquivos_no_alvo = True

            if tem_arquivos_no_alvo and modo == "SEPARADO":
                criar_zips_do_buffer(nome_alvo, pasta_saida_desta_obra)

        if modo == "JUNTO":
             criar_zips_do_buffer(nome_obra_mae, pasta_saida_desta_obra)

    _progresso(100)
    _status("Finalizando Relatório...")
    salvar_relatorio_final()

    if sys.platform == "win32":
        try:
            os.startfile(PASTA_SAIDA_RAIZ)
        except Exception:
            pass

    _status("Pronto para trabalhar.")
    return {"ok": True,
            "mensagem": "Processamento Finalizado!\n\nDeseja limpar a lista de obras para um novo processamento?",
            "pasta_saida": PASTA_SAIDA_RAIZ}
