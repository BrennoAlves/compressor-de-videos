# Compressor de vídeos (Python)

Ferramenta simples em Python para comprimir vídeos em lote no Ubuntu/WSL. Usa FFmpeg, detecta automaticamente GPU (NVENC/VAAPI/QSV) e funciona em qualquer PC com fallback para CPU. CLI fácil, barra de progresso e verificação de integridade.

## Requisitos
- Ubuntu 20.04+ ou WSL2 Ubuntu.
- Python 3.8+ (já incluso no Ubuntu/WSL).
- ffmpeg instalado.
- GPU opcional:
  - NVIDIA: NVENC requer driver NVIDIA no host e ffmpeg compilado com suporte a `h264_nvenc`.
  - AMD/Intel: VAAPI requer `/dev/dri` disponível e ffmpeg com `h264_vaapi`.
  - Intel QSV: requer suporte QSV ativo e ffmpeg com `h264_qsv`.
  - Em qualquer cenário, CPU (`libx264`) funciona.

## Instalação do ffmpeg
```bash
sudo apt update && sudo apt install -y ffmpeg
```

Observação: o suporte a NVENC/VAAPI/QSV depende de como o ffmpeg foi compilado no seu sistema. Se um encoder não estiver disponível, o script faz fallback automático para CPU.

## Uso rápido
1) Coloque seus vídeos na pasta `videos/` (ou indique outra pasta).
2) Execute:
```bash
chmod +x run.sh
./run.sh
```
Por padrão, lê de `videos/` e salva em `compactados/`.

### Exemplos
- Diretório padrão:
```bash
./run.sh
```
- Diretório personalizado de entrada e saída:
```bash
./run.sh ./meus_videos -o ./saida
```
- Forçar CPU (caso encoder de GPU não esteja disponível):
```bash
./run.sh ./videos --encoder cpu
```
- Ajustar qualidade (menor número = melhor qualidade, arquivos maiores):
```bash
./run.sh ./videos --crf 22
```

## Opções da CLI
```text
posicional:
  input                 Diretório de entrada (padrão: videos)

opções:
  -o, --output          Diretório de saída (padrão: compactados)
  --encoder             auto | nvenc | vaapi | qsv | cpu (padrão: auto)
  --crf                 Qualidade CRF/QP (padrão: 20; menor=melhor)
  --preset              Preset de qualidade/velocidade (padrão: slow)
  --threads             Número de threads (padrão: 8)
  --vaapi-device        Dispositivo VAAPI (padrão: /dev/dri/renderD128)
```

## Notas de compatibilidade
- WSL2: ffmpeg com aceleração por GPU pode não estar disponível dependendo da configuração. Se não houver GPU, use `--encoder cpu` (fallback automático já é aplicado).
- NVIDIA: instale o driver no Windows/Linux host. No Ubuntu bare-metal funciona normalmente com `h264_nvenc` quando suportado.
- VAAPI (AMD/Intel): exige acesso ao `/dev/dri`. Em containers/WSL pode não estar presente; nesse caso, use CPU.

## Logs
- Os resultados e erros são registrados em `compressao_log.txt`.

## Estrutura do projeto
- `compressor.py` — script principal com autodetecção e barra de progresso.
- `run.sh` — atalho para execução com caminhos relativos.
- `videos/` — pasta de entrada (mantida no repositório com `.gitkeep`).
- `compactados/` — pasta de saída (mantida com `.gitkeep`).

Observação: as pastas `videos/` e `compactados/` já estão no repositório como vazias (via `.gitkeep`) para facilitar o uso. O script também cria a pasta de saída automaticamente se ela não existir. O arquivo de log `compressao_log.txt` não é versionado.
