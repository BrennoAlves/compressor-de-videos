#!/usr/bin/env python3
"""
Compressor Final (CLI)

Objetivo: execução simples em Ubuntu/WSL com autodetecção de encoder.
Ordem: NVENC (NVIDIA) -> VAAPI (AMD/Intel) -> QSV (Intel) -> CPU (libx264).
"""

import subprocess
import sys
import os
import time
from pathlib import Path
import shutil
import argparse

def obter_duracao_video(arquivo):
    """Obtém a duração total do vídeo em segundos"""
    try:
        cmd = [
            'ffprobe', '-v', 'quiet', '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1', arquivo
        ]
        resultado = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
        return float(resultado.stdout.strip())
    except:
        return None

def formatar_tempo(segundos):
    """Formata segundos em HH:MM:SS"""
    if segundos is None:
        return "??:??:??"
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    return f"{horas:02d}:{minutos:02d}:{segs:02d}"

def verificar_integridade_video(arquivo):
    """Verifica se o vídeo não está corrompido"""
    try:
        cmd = [
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=codec_name,duration',
            '-of', 'csv=p=0', arquivo
        ]
        resultado = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=60)
        return True, "OK"
    except subprocess.TimeoutExpired:
        return False, "Timeout na verificação"
    except subprocess.CalledProcessError as e:
        return False, f"Erro ffprobe: {e.stderr}"
    except Exception as e:
        return False, f"Erro geral: {str(e)}"

def log_erro(arquivo, motivo):
    """Registra erro no log"""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with open("compressao_log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] ERRO - {arquivo}: {motivo}\n")

def checar_ffmpeg_ou_sair():
    """Valida a presença do ffmpeg no PATH e retorna sua versão."""
    if not shutil.which('ffmpeg'):
        print("❌ ffmpeg não encontrado. Instale com: sudo apt update && sudo apt install -y ffmpeg")
        sys.exit(1)
    try:
        out = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True, check=True, timeout=10)
        return out.stdout.splitlines()[0].strip()
    except Exception:
        return "ffmpeg (versão desconhecida)"

def detectar_encoders_disponiveis():
    """Retorna um set com encoders H.264 disponíveis informados pelo ffmpeg."""
    encs = set()
    try:
        res = subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-encoders'], capture_output=True, text=True, check=True, timeout=10)
        texto = res.stdout
        for nome in ('h264_nvenc', 'h264_vaapi', 'h264_qsv', 'libx264'):
            if nome in texto:
                encs.add(nome)
    except Exception:
        pass
    return encs

def escolher_encoder(preferencia: str, encoders_disponiveis: set):
    """Determina o encoder final a usar baseado na preferência e disponibilidade."""
    preferencia = (preferencia or 'auto').lower()
    mapa = {
        'nvenc': 'h264_nvenc',
        'vaapi': 'h264_vaapi',
        'qsv': 'h264_qsv',
        'cpu': 'libx264',
        'libx264': 'libx264',
    }

    if preferencia != 'auto':
        alvo = mapa.get(preferencia, preferencia)
        if alvo in encoders_disponiveis or alvo == 'libx264':
            return alvo, (alvo not in encoders_disponiveis and alvo == 'libx264')
        # Preferido indisponível: cai para auto

    ordem = ['h264_nvenc', 'h264_vaapi', 'h264_qsv', 'libx264']
    for enc in ordem:
        if enc in encoders_disponiveis or enc == 'libx264':
            return enc, False
    return 'libx264', False

def montar_comando_ffmpeg(arquivo_entrada, arquivo_saida, encoder, crf, preset, threads, vaapi_device):
    """Monta a linha de comando do ffmpeg conforme o encoder escolhido."""
    base = ['ffmpeg', '-i', arquivo_entrada]

    if encoder == 'h264_nvenc':
        cmd_v = [
            '-c:v', 'h264_nvenc', '-preset', preset, '-cq', str(crf),
            '-b:v', '0', '-maxrate', '15M', '-bufsize', '30M', '-rc', 'vbr',
            '-spatial_aq', '1', '-temporal_aq', '0',
        ]
    elif encoder == 'h264_vaapi':
        dispositivo = vaapi_device or '/dev/dri/renderD128'
        # mapeamento simples CRF->QP
        qp = int(crf)
        cmd_v = [
            '-hwaccel', 'vaapi', '-vaapi_device', dispositivo,
            '-vf', 'format=nv12,hwupload',
            '-c:v', 'h264_vaapi', '-qp', str(qp),
        ]
    elif encoder == 'h264_qsv':
        # mapeamento simples CRF->global_quality
        gq = int(crf)
        cmd_v = [
            '-c:v', 'h264_qsv', '-global_quality', str(gq), '-preset', preset,
        ]
    else:  # libx264 CPU
        cmd_v = [
            '-c:v', 'libx264', '-preset', preset, '-crf', str(crf),
        ]

    cmd = base + cmd_v + [
        '-c:a', 'aac', '-b:a', '128k', '-ac', '2',
        '-movflags', '+faststart', '-threads', str(threads),
        '-progress', 'pipe:1', '-v', 'error', '-y',
        arquivo_saida
    ]
    return cmd

def comprimir_video(arquivo_entrada, arquivo_saida, encoder, crf, preset, threads, vaapi_device):
    """Comprime vídeo com verificação de integridade usando encoder escolhido."""

    duracao_total = obter_duracao_video(arquivo_entrada)
    comando = montar_comando_ffmpeg(arquivo_entrada, arquivo_saida, encoder, crf, preset, threads, vaapi_device)

    nome_video = Path(arquivo_entrada).name
    print(f"🎬 {nome_video}")
    qual_txt = f"CRF {crf}" if encoder in ('libx264', 'h264_nvenc') else f"Qualidade {crf}"
    print(f"🎯 Encoder: {encoder} | {qual_txt} | preset {preset}")
    print()

    try:
        processo = subprocess.Popen(
            comando,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True
        )

        inicio = time.time()
        tempo_processado = 0
        ultima_atualizacao = 0
        velocidade = 0

        while True:
            linha = processo.stdout.readline()
            if not linha and processo.poll() is not None:
                break

            if linha.strip():
                if linha.startswith('out_time_ms='):
                    try:
                        tempo_ms = int(linha.split('=')[1].strip())
                        tempo_processado = tempo_ms / 1000000
                        
                        agora = time.time()
                        if agora - ultima_atualizacao >= 1.0:
                            ultima_atualizacao = agora
                            
                            if duracao_total and duracao_total > 0:
                                progresso = min(tempo_processado / duracao_total, 1.0)
                                porcentagem = progresso * 100
                                tempo_decorrido = agora - inicio

                                if progresso > 0.001:
                                    tempo_total_estimado = tempo_decorrido / progresso
                                    tempo_restante = tempo_total_estimado - tempo_decorrido
                                else:
                                    tempo_restante = float('inf')

                                barra_tamanho = 40
                                preenchido = int(barra_tamanho * progresso)
                                barra = '█' * preenchido + '░' * (barra_tamanho - preenchido)

                                if tempo_decorrido > 0:
                                    velocidade = tempo_processado / tempo_decorrido
                                
                                tempo_restante_str = formatar_tempo(tempo_restante) if tempo_restante != float('inf') else "??:??:??"

                                print(f"\r📊 [{barra}] {porcentagem:5.1f}% | "
                                      f"⏱️  {formatar_tempo(tempo_processado)}/{formatar_tempo(duracao_total)} | "
                                      f"🚀 {velocidade:.1f}x | "
                                      f"⏳ {tempo_restante_str} restante", end='', flush=True)
                    except (ValueError, IndexError):
                        pass
                
                elif linha.startswith('progress='):
                    if 'end' in linha:
                        break

        codigo_retorno = processo.wait()
        
        if codigo_retorno == 0:
            if duracao_total:
                barra_final = '█' * 40
                velocidade_final = duracao_total / (time.time() - inicio)
                print(f"\r📊 [{barra_final}] 100.0% | "
                      f"⏱️  {formatar_tempo(duracao_total)}/{formatar_tempo(duracao_total)} | "
                      f"🚀 {velocidade_final:.1f}x | "
                      f"⏳ 00:00:00 restante", flush=True)
            print("\n🔍 Verificando integridade do vídeo...")
            integro, motivo = verificar_integridade_video(arquivo_saida)
            
            if integro:
                print("✅ Vídeo íntegro - compressão bem-sucedida!")
                return True
            else:
                print(f"❌ Vídeo corrompido: {motivo}")
                log_erro(arquivo_entrada, f"Vídeo corrompido após compressão: {motivo}")
                if os.path.exists(arquivo_saida):
                    os.remove(arquivo_saida)
                return False
        else:
            print() # Nova linha para não sobrescrever a barra
            stderr_output = processo.stderr.read()
            erro_msg = f"FFmpeg falhou (código {codigo_retorno}): {stderr_output}"
            print(f"❌ {erro_msg}")
            log_erro(arquivo_entrada, erro_msg)
            return False

    except Exception as e:
        erro_msg = f"Erro na execução: {e}"
        print(f"❌ {erro_msg}")
        log_erro(arquivo_entrada, erro_msg)
        return False


def processar_arquivo(arquivo_entrada, pasta_saida, encoder, crf, preset, threads, vaapi_device):
    """Processa um único arquivo de vídeo."""
    print("=" * 70)
    print(f"Iniciando processamento de: {arquivo_entrada}")
    
    # Verificar integridade do arquivo original
    print("🔍 Verificando integridade do vídeo original...")
    integro, motivo = verificar_integridade_video(arquivo_entrada)
    if not integro:
        erro_msg = f"Vídeo original corrompido: {motivo}"
        print(f"❌ {erro_msg}")
        log_erro(arquivo_entrada, erro_msg)
        return False

    print("✅ Vídeo original íntegro")

    # Nome do arquivo de saída
    nome_arquivo = Path(arquivo_entrada).name
    arquivo_saida = pasta_saida / nome_arquivo

    # Se já existe, não processar novamente
    if arquivo_saida.exists():
        print(f"⚠️  Aviso: O arquivo já existe em '{pasta_saida}'. Pulando.")
        # Opcional: logar que o arquivo foi pulado
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with open("compressao_log.txt", "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] INFO - Arquivo já existe, pulado: {arquivo_saida}\n")
        return True # Considerar como sucesso para não parar o lote

    sucesso = comprimir_video(arquivo_entrada, str(arquivo_saida), encoder, crf, preset, threads, vaapi_device)

    if sucesso:
        print(f"\n✅ Compressão de {nome_arquivo} concluída com sucesso!")
        print(f"📁 Salvo em: {arquivo_saida}")

        # Mostrar tamanhos
        try:
            tamanho_original = os.path.getsize(arquivo_entrada) / (1024*1024)
            tamanho_comprimido = os.path.getsize(arquivo_saida) / (1024*1024)
            economia = tamanho_original - tamanho_comprimido
            percentual = (economia / tamanho_original) * 100 if tamanho_original > 0 else 0

            print(f"📊 Original: {tamanho_original:.1f} MB | Comprimido: {tamanho_comprimido:.1f} MB")
            print(f"💾 Economia: {economia:.1f} MB ({percentual:.1f}%)")
            
            # Log de sucesso
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            with open("compressao_log.txt", "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] SUCESSO - {arquivo_entrada} -> {arquivo_saida} "
                       f"({tamanho_original:.1f}MB -> {tamanho_comprimido:.1f}MB, "
                       f"economia: {percentual:.1f}%)\n")
        except FileNotFoundError:
            print("⚠️  Aviso: Não foi possível calcular a economia de tamanho.")

    else:
        print(f"\n❌ Falha na compressão de {nome_arquivo}! Verifique o log.")
        print("📄 Log salvo em: compressao_log.txt")
    
    print("=" * 70 + "\n")
    return sucesso

def parse_args():
    p = argparse.ArgumentParser(description='Comprimir vídeos em lote com autodetecção de encoder.')
    p.add_argument('input', nargs='?', default='videos', help='Diretório de entrada (padrão: videos)')
    p.add_argument('-o', '--output', default='compactados', help='Diretório de saída (padrão: compactados)')
    p.add_argument('--encoder', default='auto', choices=['auto','nvenc','vaapi','qsv','cpu','libx264'], help='Encoder a usar (padrão: auto)')
    p.add_argument('--crf', type=int, default=20, help='Qualidade CRF/QP (padrão: 20; menor=melhor)')
    p.add_argument('--preset', default='slow', help='Preset de qualidade/velocidade (padrão: slow)')
    p.add_argument('--threads', type=int, default=8, help='Número de threads (padrão: 8)')
    p.add_argument('--vaapi-device', default=None, help='Dispositivo VAAPI (padrão: /dev/dri/renderD128)')
    return p.parse_args()

def main():
    versao_ffmpeg = checar_ffmpeg_ou_sair()
    args = parse_args()

    diretorio_entrada = args.input
    if not os.path.isdir(diretorio_entrada):
        print(f"❌ Erro: O caminho especificado não é um diretório: {diretorio_entrada}")
        sys.exit(1)

    pasta_saida = Path(args.output)
    pasta_saida.mkdir(exist_ok=True)

    enc_disponiveis = detectar_encoders_disponiveis()
    encoder_escolhido, forcou_cpu = escolher_encoder(args.encoder, enc_disponiveis)

    # Encontrar todos os arquivos de vídeo no diretório
    tipos_de_video = ('*.mp4', '*.mkv', '*.avi', '*.mov', '*.webm')
    arquivos_video = []
    for tipo in tipos_de_video:
        arquivos_video.extend(Path(diretorio_entrada).glob(tipo))

    if not arquivos_video:
        print(f"Nenhum vídeo encontrado em {diretorio_entrada}")
        sys.exit(0)

    total_videos = len(arquivos_video)
    print("🎬 Compressor Final")
    print(f"🧰 {versao_ffmpeg}")
    print(f"🎥 Encontrados {total_videos} vídeos em '{diretorio_entrada}'")
    if args.encoder != 'auto' and encoder_escolhido != 'libx264' and encoder_escolhido not in enc_disponiveis:
        print("⚠️  Encoder solicitado indisponível. Usando auto.")
    print(f"⚙️  Encoder em uso: {encoder_escolhido}")
    print("=" * 70 + "\n")

    sucessos = 0
    falhas = 0

    for i, arquivo_entrada in enumerate(arquivos_video):
        print(f"Processando vídeo {i+1} de {total_videos}...")
        if processar_arquivo(str(arquivo_entrada), pasta_saida, encoder_escolhido, args.crf, args.preset, args.threads, args.vaapi_device):
            sucessos += 1
        else:
            falhas += 1

    print("\n" + "=" * 70)
    print("🏁 Processamento do lote concluído!")
    print(f"✅ Sucessos: {sucessos}")
    print(f"❌ Falhas: {falhas}")
    print("=" * 70)

if __name__ == "__main__":
    main()
