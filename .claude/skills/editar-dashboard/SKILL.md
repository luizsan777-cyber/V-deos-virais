---
name: editar-dashboard
description: Edite e confira vídeos de dashboard ou Shorts de tecnologia. Use para montagem com cortes precisos, dissoluções curtas, áudio sincronizado, conferência de duração e exportação de gráficos e mascotes animados em vídeo vertical.
---

# Editar dashboard

Use o MP4 animado ou os planos enviados pelo usuário. Conserve os arquivos de entrada. Para um vídeo único que já tem o ritmo solicitado, confira o próprio MP4 e entregue-o diretamente. A montagem serve para cortes, junções ou adição de uma faixa de voz existente.

## Conferir o teste da animação

Localize esta habilidade na lista do ambiente. Execute os comandos na pasta deste SKILL.md ou invoque os scripts por caminho absoluto. No Claude.ai, entregue arquivos que estejam em `/mnt/user-data/outputs/`.

```bash
python3 scripts/editar.py diagnostico
python3 scripts/editar.py conferir /mnt/user-data/outputs/teste-dashboard.mp4 --largura 720 --altura 1280 --fps 30 --segundos 12 --exigir-audio
```

A conferência decodifica o arquivo até o fim, mede os quadros e verifica as configurações pedidas. No teste padrão, o resultado deve ter 360 quadros. Além da conferência técnica, examine uma imagem no contato da pata, uma no meio da mudança numérica e uma no resultado. Compare soma, porcentagem e unidade com a origem dos dados. Contagens em andamento podem mostrar valores intermediários.

## Montar planos

Leia [references/montagem.md](references/montagem.md) para preparar o JSON de montagem. Coloque-o na pasta dos clipes ou use nomes absolutos. Execute a montagem com este comando.

```bash
python3 scripts/editar.py montar --plano /caminho/montagem.json --saida /mnt/user-data/outputs/dashboard-final.mp4
```

Corte no gesto ou na mudança de foco quando a continuidade já estiver clara. Para mudar de escala ou de ambiente, comece com 6–10 quadros de dissolução e reveja os rótulos intermediários. Use o tempo necessário à leitura do resultado. Faça ajustes nos tempos da animação original quando o dado e o som precisarem acompanhar a mesma ação. Acelerar o MP4 inteiro altera também a duração das pausas.

O diagnóstico localiza o FFmpeg instalado no ambiente ou o executável que acompanha o pacote imageio-ffmpeg. Se faltar o codificador de vídeo ou de áudio, informe o componente necessário. O relatório usa FFprobe quando disponível. A alternativa com FFmpeg também faz decodificação integral. O render de animação e esta conferência podem funcionar independentemente, sem navegador ou conta de serviço.
