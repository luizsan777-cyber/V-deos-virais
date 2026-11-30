# Plano de edição

Informe os tempos em segundos a partir do começo de cada clipe. As bordas são aproximadas ao quadro mais próximo a 30 fps. O final do intervalo é exclusivo. Os nomes de arquivos são relativos à pasta do JSON, salvo caminhos absolutos.

```json
{
  "largura": 720,
  "planos": [
    {"arquivo": "introducao.mp4", "de": 0, "ate": 3.0},
    {"arquivo": "grafico.mp4", "de": 0, "ate": 4.0, "entrada": "dissolver", "quadros": 8},
    {"arquivo": "resultado.mp4", "de": 0.3, "ate": 3.3, "entrada": "corte"}
  ]
}
```

Nesse exemplo há 300 quadros de origem selecionados e 8 sobrepostos. A saída tem 292 quadros, cerca de 9,73 s. O parâmetro `entrada` fica no plano que chega. O corte seco preserva todos os quadros selecionados. A dissolução sobrepõe os quadros indicados e cruza os áudios na mesma duração. Cada trecho precisa comportar as transições de entrada e saída.

A saída é vertical em 540 × 960, 720 × 1280 ou 1080 × 1920. A montagem preserva a proporção da imagem e preenche as bordas quando necessário. O resultado é H.264 com áudio AAC. Para um plano sem áudio, a montagem cria o silêncio correspondente.

Acrescente a chave opcional `"voz": "narracao.wav"` no mesmo nível de `largura` para usar uma gravação existente. A montagem preserva o tempo da fala e reduz o volume do áudio dos clipes. Uma voz que ultrapasse a montagem precisa de mais tempo de cena. Se o objetivo for continuar com o áudio já embutido, omita a chave.

Para conferir uma entrega já pronta, o comando `conferir` pode receber só o MP4, ou limites esperados como `--segundos 12 --fps 30`. A conferência não recodifica o arquivo.
