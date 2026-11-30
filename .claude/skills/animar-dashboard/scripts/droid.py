"""Droid flutuante de visor animado e duas antenas independentes."""
import math
from functools import lru_cache

from PIL import Image, ImageDraw

from mascote import limitar


MEDIDA = 300
DENSIDADE = 2
LIMA = "#d5ffc6"
VERDE = "#82ffd8"
COBRE = "#ffc278"


@lru_cache(maxsize=20)
def cor_suave(cor):
    return (*bytes.fromhex(cor[1:]), 61)


class Droid:
    def __init__(self, pasta):
        self.carcaca = Image.open(pasta / 'carcaca.png').convert('RGBA')

    def desenhar(self, tela, t, origem, escala, sinal=0, alegria=0, olhar=0, salto=0):
        """Renderiza o personagem e retorna a posição da ponta da antena emissora."""
        f = DENSIDADE
        sprite = Image.new('RGBA', (MEDIDA*f, MEDIDA*f))
        d = ImageDraw.Draw(sprite)
        oscilacao = math.sin(t*3.25)
        reflexo = limitar(sinal + alegria)

        def box(x0, y0, x1, y1):
            return tuple(round(v*f) for v in (x0,y0,x1,y1))

        def ponto(x, y):
            return (round(x*f), round(y*f))

        def linha(pontos, cor, espessura):
            d.line([ponto(*p) for p in pontos], fill=cor, width=round(espessura*f), joint='curve')

        def luz(x, y, raio, cor):
            d.ellipse(box(x-raio*1.55,y-raio*1.55,x+raio*1.55,y+raio*1.55), fill=cor_suave(cor))
            d.ellipse(box(x-raio,y-raio,x+raio,y+raio), fill=cor)

        d.ellipse(box(90,268,214,281), fill=(44,114,88,48))
        largura = 31 + 8*reflexo + 3*oscilacao
        d.arc(box(151-largura,260,151+largura,277), 12, 160, fill=VERDE, width=round((2+reflexo)*f))
        d.arc(box(116,258,185,272), 198, 339, fill="#517e6f", width=f)

        pontas = []
        for i, (x, sentido, cor) in enumerate(((101,-1,COBRE),(201,1,VERDE))):
            inclinacao = 28 + 7*oscilacao*(-1)**i + 9*sinal*(1-i)
            topo_x = x + sentido*inclinacao
            topo_y = 31 - 8*reflexo + 3*math.sin(t*3.3+i)
            joelho = (x + sentido*13, 48)
            linha([(x,75), joelho, (topo_x,topo_y)], "#102226", 11)
            linha([(x,74), joelho, (topo_x,topo_y)], "#a0bc93", 5)
            luz(topo_x, topo_y, 4+3*reflexo, cor)
            pontas.append(complex(topo_x,topo_y))

        sprite.alpha_composite(self.carcaca)
        d = ImageDraw.Draw(sprite)
        altura_salto = 4*oscilacao + salto
        piscou = abs((t+.83) % 2.8 - 1.40) < .061 and reflexo < .5
        for x in (117,182):
            centro = x + 7*olhar
            if alegria > .42:
                d.arc(box(centro-10,128,centro+10,146),196,344,fill=LIMA,width=4*f)
            elif piscou:
                linha([(centro-8,140),(centro+8,140)],LIMA,3)
            else:
                d.rounded_rectangle(box(centro-6,128,centro+6,148),radius=5*f,fill=LIMA)
                d.rounded_rectangle(box(centro-3,129,centro,136),radius=f,fill="#f4ffea")

        for i in range(3):
            x = 140 + 10*i
            ativo = i == 0 or reflexo > .26*i
            d.rounded_rectangle(box(x,211,x+5,217),radius=f,fill=VERDE if ativo else "#39574d")
        if sinal > .2:
            largura = 20*sinal
            d.rounded_rectangle(box(152-largura,153,152+largura,156),radius=f,fill=COBRE)

        pixels = round(MEDIDA*escala)
        sprite = sprite.resize((pixels,pixels), Image.Resampling.LANCZOS)
        x = round(origem.real)
        y = round(origem.imag - altura_salto*escala)
        if tela.mode == 'RGBA':
            tela.alpha_composite(sprite, (x,y))
        else:
            tela.paste(sprite,(x,y),sprite)
        return complex(x,y) + pontas[0]*escala
