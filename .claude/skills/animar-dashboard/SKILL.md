---
name: animar-dashboard
description: Gere vídeos de dashboard em português com gráficos animados por dados, contador sincronizado, pop-ups didáticos acionados por toque e um mascote 2D articulado. Use quando o usuário pedir um Short de tecnologia, vídeo de painel, teste de animação, mascote para apontar ou apertar um botão, ou comparação visual de métricas.
---

# Animar dashboard

Apresente o valor inicial, mostre o toque e abra um pop-up sobre a tela. Revele cada dado no instante em que ele muda o gráfico e o contador. Apresente o antes e depois somente após a última etapa.

## Renderizar o teste incluído

Localize a pasta que contém este SKILL.md pela lista de habilidades do ambiente. O caminho de instalação pode ser diferente em cada sessão. Execute o script pelo caminho absoluto ou use essa pasta como diretório atual. Escreva a saída em um diretório de arquivos do usuário, como `/mnt/user-data/outputs/` no Claude.ai.

```bash
python3 scripts/renderizar.py --diagnostico
python3 scripts/renderizar.py --teste --saida /mnt/user-data/outputs/teste-dashboard-v2.mp4
```

O diagnóstico verifica Python com Pillow 9.2 ou superior e FFmpeg com H.264 e AAC. Também reconhece um FFmpeg já disponível em imageio-ffmpeg. Se faltar um componente, informe seu nome. A animação usa os recursos locais incluídos no pacote. No modo de teste, entregue o MP4 produzido. O exemplo mostra uma redução de 12 para 7,5 GB com dados identificados como simulados. O teste dura 12 s, tem 360 quadros a 30 fps, efeitos sonoros sincronizados e textos na tela. Caso o nome de saída já exista, escolha outro para manter a versão anterior.

## Criar um painel a partir de dados

1. Identifique a pergunta, a origem dos números, a unidade e a ação que muda o valor. Use [assets/exemplo.json](assets/exemplo.json) como modelo. Adapte os títulos, a legenda e o cenário ao assunto. Consulte [references/dados.md](references/dados.md) para o contrato e para o caso de uma base zero.
2. Marque os tempos da ação, das entradas, da curva e do resultado. Use o mesmo evento para a contagem, o ponto do gráfico e o som. Consulte [references/direcao.md](references/direcao.md) para o ritmo e as poses da referência.
3. Execute `python3 scripts/renderizar.py --dados /caminho/painel.json --cenario central --saida /mnt/user-data/outputs/painel.mp4`. Aceite `bancada` ou `central` como cenário inicial. A abertura e o resultado usam esse ambiente. O trecho de análise passa ao outro ambiente.
4. Leia o resumo impresso e compare os números com a fonte. Examine o contato da pata, a sobreposição do pop-up, uma entrada de item e a tela final em tamanho de celular. A renderização já decodifica o vídeo e verifica a quantidade de quadros antes de entregar.
5. Para capítulos mais longos ou outras formas de gráfico, reutilize o rig e a direção nos planos adicionais. O renderizador fornecido implementa séries acumuladas de entrada ou saída. Para um gráfico que represente uma distribuição ou misture aumentos e reduções, adapte a geometria e os cálculos antes de exportar. Quando houver fala enviada pelo usuário, ajuste a duração das cenas à fala. A habilidade complementar de edição pode conferir ou montar os planos já renderizados.

## Reusar Pico

O mestre [assets/pico/pico.svg](assets/pico/pico.svg) traz as partes por nome. [assets/pico/pecas.json](assets/pico/pecas.json) localiza cada parte em [assets/pico/pecas.png](assets/pico/pecas.png). O módulo [scripts/mascote.py](scripts/mascote.py) resolve ombro, cotovelo e mão, mantém o olhar preso ao dado e movimenta orelha e cabeça sobre os pivôs. Este comando exporta uma pose transparente.

```bash
python3 scripts/renderizar.py --pose apontar --saida /mnt/user-data/outputs/pico.png
```

As outras poses são `repouso`, `toque` e `comemorar`. No vídeo, interpole entre poses. Reserve a reação alegre para depois do resultado.
