"""Edição tipográfica de um episódio de dados em planos verticais."""
from decimal import Decimal
import math

from PIL import Image, ImageDraw, ImageFilter

from droid import Droid
from mascote import limitar, mistura, pico
from painel import Arte, ATIVOS, fmt, subir

PAPEL = "#f7f3ee"
CINZA = "#bab4c7"
LUZ = "#ff935f"
VERDE = "#92e7c4"
VIOLETA = "#cab7fb"
AMARELO = "#fad579"
LINHA = "#443948"
INK = "#100e19"
CORES = (LUZ, VIOLETA, AMARELO, VERDE)


def chega(t, inicio, duracao=.23):
    """A entrada chega depressa e perde velocidade perto do destino."""
    p = limitar((t - inicio) / duracao)
    return 1 - (1 - p)**3


class FilmeMotion:
    def __init__(self, episodio, largura, cenario):
        self.ep = episodio
        self.w = largura
        self.h = largura * 16 // 9
        self.droid = Droid(ATIVOS / 'droid')
        self.fundo = self.preparar_fundo(cenario)
        self.abre_resultado = episodio.revela + .17

    def preparar_fundo(self, cenario):
        base = Image.new('RGB', (self.w, self.h), INK)
        brilho = Image.new('L', base.size)
        d = ImageDraw.Draw(brilho)
        s = self.w / 720
        desloc = 0 if cenario == "bancada" else 225
        d.ellipse(tuple(round(v*s) for v in (-270+desloc, 110, 490+desloc, 880)), fill=128)
        d.ellipse(tuple(round(v*s) for v in (510, 735, 940, 1260)), fill=81)
        brilho = brilho.filter(ImageFilter.GaussianBlur(round(145*s)))
        tom = '#91402f' if cenario == 'bancada' else '#5f4593'
        base.paste(tom, (0, 0, self.w, self.h), brilho)
        c = Arte(base)
        for linha in range(220, 1121, 36):
            for coluna in range(52, 671, 36):
                c.el(coluna, linha, .85, .85, '#493545')
        return base

    def quantidade(self, valor):
        return self.ep.formatar(valor) + ' ' + self.ep.unidade

    def cabecalho(self, c):
        # Identidade do assunto e origem dos números também ficam legíveis durante os cortes.
        c.linha([(51,132),(656,132)],LINHA,1)
        c.ret((53,80,60,109),3,LUZ)
        c.txt(75, 94, self.ep.nome.upper(), 23, PAPEL, True, 'lm', 330)
        c.txt(654, 94, self.ep.origem, 19, CINZA, False, 'rm', 227)

    def tipo(self, c, texto, y, inicio, t, tamanho, cor, x=50, maxw=609):
        p = chega(t, inicio)
        if p <= 0:
            return
        if p == 1:
            c.txt(x, y, texto, tamanho, cor, maxw=maxw)
            return
        camada = Image.new('RGBA', c.im.size)
        Arte(camada).txt(x, y + 46*(1-p), texto, tamanho, cor, maxw=maxw)
        # Uma máscara horizontal faz a palavra surgir do movimento de baixo.
        faixa = camada.crop(c.box((48, y, 660, y + tamanho + 11)))
        c.im.paste(faixa, c.xy(48,y), faixa)

    def toque(self, c, t):
        e = self.ep
        cor = LUZ if t >= e.abre - .03 else PAPEL
        c.ret((53,708,414,914),24,"#241a28","#754f56",2)
        c.txt(75, 733, e.metrica, 24, CINZA, maxw=302)
        c.txt(72, 772, self.quantidade(e.antes), 61, PAPEL, maxw=321)
        c.ret((74,857,400,902),10,cor)
        c.txt(237, 879, 'Ver detalhes', 24, INK, True, 'mm')
        pulsou = pico(t,e.abre-.04,e.abre+.07,e.abre+.10,e.abre+.25)
        if pulsou > .05:
            raio = 8+28*pulsou
            c.el(394,879,raio,raio,None,LUZ,3)
        gesto = pico(t,e.abre-.43,e.abre-.09,e.abre+.08,e.abre+.30)
        origem = complex((416-9*gesto)*c.s,650*c.s)
        antena = self.droid.desenhar(c.im,t,origem,.88*c.s,
                                     sinal=gesto,olhar=-gesto,salto=8*gesto)
        pulso = (t - (e.abre-.18))/.18
        if 0 < pulso < 1:
            inicio = antena/c.s
            destino = complex(394,879)
            ponta = mistura(inicio,destino,pulso)
            cauda = mistura(inicio,destino,max(0,pulso-.38))
            c.linha([(cauda.real,cauda.imag),(ponta.real,ponta.imag)], "#8b593f", 8)
            c.linha([(cauda.real,cauda.imag),(ponta.real,ponta.imag)], LUZ, 3)
            c.el(ponta.real,ponta.imag,5,5,"#fff2d3")

    def introducao(self, c, t):
        e = self.ep
        self.tipo(c, e.abertura[0].upper(), 279, 0, t, 75, PAPEL)
        segunda_linha = e.abertura[1].upper().split()
        corte = max(1, (len(segunda_linha)+1)//2)
        cima = ' '.join(segunda_linha[:corte])
        baixo = ' '.join(segunda_linha[corte:])
        self.tipo(c, cima, 374, .17, t, 120, PAPEL if baixo else LUZ)
        if baixo:
            self.tipo(c, baixo, 506, .32, t, 124, LUZ)
        self.toque(c,t)

    def popup(self, c, t):
        e = self.ep
        p = chega(t, e.abre, .29)
        if p == 0:
            return
        c.im.paste(INK, (0,0,self.w,self.h), Image.new('L', c.im.size, round(142*p)))
        y = 402 + 95*(1-p)
        largura = 606*(.84+.16*p)
        x = 355-largura/2
        c.ret((x+8,y+15,x+largura+8,y+431),33,"#070611")
        c.ret((x,y,x+largura,y+416),33,PAPEL)
        c.ret((x+25,y+29,x+34,y+74),4,LUZ)
        c.txt(x+52, y+52, 'Ponto de partida', 29, INK, True, 'lm', largura-85)
        c.txt(x+31, y+116, self.quantidade(e.antes), 113, INK, maxw=largura-60)
        c.txt(x+34, y+257, e.metrica, 30, "#635260", maxw=largura-65)
        c.linha([(x+33,y+314),(x+largura-33,y+314)],"#cdbdc1",2)
        texto = 'Veja o impacto de cada item' if len(e.itens)>1 else 'Veja o impacto deste item'
        c.txt(x+34, y+359, texto, 27, INK, True, 'lm', largura-65)

    def trilha(self, c, ps, atual, cor):
        e = self.ep
        esquerda, direita = 54, 655
        teto = max(e.antes,e.depois,Decimal('.01'))
        c.linha([(esquerda,969),(direita,969)], LINHA, 2)
        for i, p in enumerate(ps):
            if p <= 0:
                break
            x0 = esquerda + i*(direita-esquerda)/len(ps)
            x1 = esquerda + (i+p)*(direita-esquerda)/len(ps)
            c.linha([(x0,969),(x1,969)], cor, 4)
        for i in range(len(ps)+1):
            x = esquerda + i*(direita-esquerda)/len(ps)
            ativo = i == 0 or ps[i-1] > .995
            c.el(x,969,5 if ativo else 3.6,5 if ativo else 3.6,cor if ativo else CINZA)

        c.txt(54, 779, e.metrica, 25, CINZA, maxw=570)
        c.txt(50, 821, self.quantidade(atual), 68, PAPEL, maxw=582)
        c.ret((55,918,654,934),8,"#463747")
        fim = 599*float(atual/teto)
        if fim >= 1:
            c.ret((55,918,55+fim,934),min(8,fim/2),cor)

    def curva(self, c, ps, cor):
        e = self.ep
        x0, x1, y0, y1 = 87, 655, 1019, 1127
        teto = max(e.antes, e.depois, Decimal('.01'))

        def altura(valor):
            return y1 - (y1-y0)*float(valor/teto)

        c.linha([(x0,y0),(x1,y0)], LINHA, 1)
        c.linha([(x0,y1),(x1,y1)], LINHA, 1)
        c.txt(75, y0, e.formatar(teto), 19, CINZA, False, 'rm', 29)
        c.txt(75, y1, '0', 19, CINZA, False, 'rm')
        pontos = [(x0, altura(e.antes))]
        acumulado = e.antes
        for i, progresso in enumerate(ps):
            if progresso <= 0:
                break
            alvo_x = x0 + (x1-x0)*(i+1)/len(ps)
            delta = e.sinal*e.itens[i].valor
            valor = acumulado + delta*Decimal(str(progresso))
            pontos.append((mistura(pontos[-1][0], alvo_x, progresso), altura(valor)))
            acumulado += delta
        if len(pontos) > 1:
            c.linha(pontos, cor, 4)
        for x,y in pontos:
            c.el(x,y,4,4,cor)

    def item(self, c, t, ps, atual, index):
        e = self.ep
        dado = e.itens[index]
        cor = CORES[index % len(CORES)]
        inicio = e.batidas[index] - .125
        p = chega(t, inicio, .24)
        c.txt(53, 283, f'{index+1:02d}  /  {len(ps):02d}', 29, cor)
        self.tipo(c, dado.nome.upper(), 338, inicio+.08, t, 76, PAPEL)
        desloc = 64*(1-p)
        x = 52+desloc
        c.ret((x,460,656,685),25,cor)
        sinal = '–' if e.sinal < 0 else '+'
        valor = self.quantidade(dado.valor)
        self.tipo(c, sinal+valor, 503, inicio+.14, t, 115, "#231c2c", x=74, maxw=490)
        confirmacao = chega(t, e.batidas[index]+.46, .24)
        if confirmacao > 0:
            raio = 22*confirmacao
            c.el(593,570,raio,raio,None,"#231c2c",3)
            if confirmacao > .6:
                c.linha([(584,570),(591,578),(603,563)], "#231c2c", 4)
        self.trilha(c, ps, atual, cor)
        self.curva(c, ps, cor)

    def comparacao(self, c, t, rotulo, valor, teto, y, cor, inicia):
        if t <= inicia:
            return
        _, desloc = subir(t,inicia,.24)
        c.txt(54, y+desloc, rotulo, 29, CINZA, False)
        c.txt(653, y+13+desloc, self.quantidade(valor), 32, PAPEL, True, 'rm', 315)
        base = y+47+desloc
        c.ret((55,base,655,base+16),8,"#443b4f")
        fim = 600*float(valor/teto)*chega(t,inicia,.49)
        if fim >= 1:
            c.ret((55,base,55+fim,base+16),min(8,fim/2),cor)

    def final(self, c, t):
        e = self.ep
        corte = self.abre_resultado
        self.tipo(c, e.resultado.upper(), 290, corte, t, 61, PAPEL)
        self.tipo(c, self.quantidade(e.total), 398, corte+.13, t, 145, VERDE)
        if e.percentual is not None and t > corte+.48:
            _, dy = subir(t,corte+.48,.22)
            c.ret((53,592+dy,655,656+dy),15,"#343041")
            sinal = '–' if e.sinal < 0 else '+'
            c.txt(72,624+dy,sinal+fmt(e.percentual,1)+'% sobre o valor inicial',27,VERDE,True,'lm',560)
        teto = max(e.antes, e.depois)
        self.comparacao(c,t,'Antes',e.antes,teto,708,LUZ,corte+.51)
        self.comparacao(c,t,'Depois',e.depois,teto,823,VERDE,corte+.89)
        alegria = pico(t,corte+.78,corte+1.15,corte+1.39,corte+1.85)
        s = c.s
        salto = math.sin(math.pi*limitar((t-corte-.88)/.49))*16
        self.droid.desenhar(c.im,t,complex(443*s,946*s),.76*s,
                             alegria=alegria,olhar=-alegria,salto=salto)

    def corte(self, c, t, inicio, cor):
        """Uma passagem diagonal breve encobre a troca de plano."""
        p = limitar((t-inicio+.11)/.22)
        if 0 < p < 1:
            x = -460+1680*p
            c.poly([(x-105,204),(x+147,204),(x-18,1100),(x-270,1100)],cor)
            c.linha([(x+195,207),(x+30,1094)],cor,3)

    def quadro(self, t):
        e = self.ep
        im = self.fundo.copy()
        c = Arte(im)
        indice = sum(t >= batida - .125 for batida in e.batidas) - 1
        if t < e.batidas[0] - .125:
            self.introducao(c,t)
            self.popup(c,t)
        elif t >= self.abre_resultado:
            self.final(c,t)
        else:
            ps, atual = e.estados(t)
            self.item(c,t,ps,atual,indice)
        self.corte(c,t,e.batidas[0]-.125,LUZ)
        self.corte(c,t,self.abre_resultado,VERDE)
        self.cabecalho(c)
        return im
