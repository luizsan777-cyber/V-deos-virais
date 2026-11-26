---
name: cidade-em-preto-e-branco
description: Animação 2D cinematográfica em preto e branco para histórias fictícias, suspense, humor e sobrevivência. Use para preparar ou renderizar cenas com personagens articulados, câmera baixa de faroeste, primeira pessoa, terceira pessoa e ascensão de drone.
---

# Cidade em preto e branco

Use português do Brasil e trabalhe com histórias e personagens fictícios. Mantenha a identidade de cada personagem entre planos. Aplique a câmera definida na solicitação. Para um teste, renderize somente a ação pedida na duração especificada.

## Personagens e figurinos no pacote

Para cenas com Luís, Francisco (Véi) ou Allyson, abra o [índice de personagens](assets/personagens/indice.md). Os desenhos estão no próprio ZIP, dentro de `assets/personagens/`. Abra os PNGs usando os caminhos relativos à pasta deste SKILL.md.

Quando o pedido for Luís de costas, use a vista da direita em `assets/personagens/luis-modelo.png`. A camisa do Flamengo, a bermuda e os chinelos são o figurino padrão. As opções de regata, polo e camiseta estão em `assets/personagens/luis-figurinos.png`.

O renderizador do teste rápido tem seu próprio desenho de personagem fictício. Em um pedido com Luís ou outra vista da câmera, use a prancha correspondente e adapte a animação para aquele desenho e trajetória antes de exportar o vídeo.

## Teste rápido de cinco segundos

Quando o pedido for o teste do personagem andando com a câmera subindo em estilo drone, use o script incluído e o cenário de amostra. Execute da pasta da habilidade:

```bash
python3 scripts/render_drone.py --output /mnt/data/Teste_Drone_2D_5s.mp4
```

O script usa Python 3, Pillow e FFmpeg com libx264. Se ffmpeg não estiver no PATH, ele tenta um executável disponível via imageio-ffmpeg. Se o ambiente aceitar instalação de pacotes mas faltar uma dependência, instale só a necessária. Em um ambiente local onde /mnt/data não exista, use `--output Teste_Drone_2D_5s.mp4` para gravar no diretório atual.

O vídeo de teste é 16:9, em 1280 × 720, 24 fps e sem áudio. O personagem e suas articulações são desenhados a cada quadro. A ascensão é simulada com um enquadramento que sobe e abre sobre um cenário 2D. A sequência mantém o mesmo cenário e o mesmo personagem em um único plano. O teste usa um sobrevivente fictício criado para a demonstração.

Confira se o MP4 foi criado, se possui 5 segundos e se a câmera termina mais aberta. Entregue o arquivo para download. Se a execução estiver bloqueada, diga qual dependência ou recurso faltou.

## Produção de outras cenas

1. Faça a decupagem da ação solicitada. Fixe o eixo, a posição relativa dos objetos e o estado final do plano para a cena seguinte.
2. Prepare frente, perfil, costas e três quartos conforme o trajeto da câmera. Separe cabeça, olhos, boca, tronco, braços, mãos, coxas, pernas, pés e roupa. Preserve as proporções e a espessura dos contornos.
3. Para caminhar, marque contato, transferência de peso, passagem da perna livre, elevação e novo contato. Assente o pé no chão durante o apoio. Alterne braços e pernas e desenhe posições intermediárias nas mudanças de silhueta. Faça a articulação do ombro acompanhar a manga. Confira mãos, dedos e a trajetória do cotovelo para evitar que atravessem o tronco.
4. Na fala, use bocas abertas, fechadas e arredondadas no tempo da voz. Inclua pausas e mudanças de olhar. Se o usuário pedir a voz já instalada, use a configuração existente quando estiver disponível.
5. Valide primeiro com câmera fixa. Depois confira o mesmo gesto no enquadramento final em velocidade normal e quadro a quadro nos contatos e oclusões.

## Câmera e montagem

- Para seguir o personagem, mova a câmera por trás ou de lado, mantendo a direção das passadas. Trabalhe com primeiro plano, plano da ação e fundo quando houver paralaxe.
- Para suspense, use a altura e a direção do olhar do personagem quando a revelação for subjetiva. Volte para o rosto ou use plano de costas quando a reação for mais importante.
- Para um arco ao redor da ação, mantenha os objetos presos à mesma geografia e desenhe as vistas do personagem nos ângulos intermediários.
- Para um drone mais elaborado que o exemplo incluído, use cenário em camadas ou perspectiva 2.5D com artes 2D. Comece baixo e próximo, suba com aceleração suave, abra a distância e incline o olhar para baixo. Faça o fim do plano revelar informação nova.
- Para cenas longas, renderize por planos, mantenha continuidade de luz e direção e monte os trechos com a ferramenta 2D ou de vídeo já disponível. Preserve pausas e ritmo de atuação.

## Estilo, cor e som

Use desenho em preto, branco e poucos cinzas. Use cor seletiva somente quando solicitada, para indicar uma pista ou objeto. Em suspense, priorize a reação, o silêncio, o som fora do quadro e a revelação. Quando houver áudio, mantenha voz, ambiente, efeitos e música bem equilibrados. Use trilhas próprias ou autorizadas.
