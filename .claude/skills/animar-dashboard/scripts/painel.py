"""Dashboard animado. Um único estado do episódio alimenta os números, o gráfico e as falas."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
import math
import json
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from mascote import Pico, fase, mistura, pico, limitar

ATIVOS = Path(__file__).resolve().parents[1] / 'assets'
PAPEL = "#f9f5e9"
MENTA = "#a9f2d1"
AMBAR = "#ffca8b"
NEVOA = "#d4e9e1"
TINTA = "#143830"
SUBTEXTO = "#3d645a"
VERDE = "#21654f"
LINHA = "#bed2c5"
CARTAO = "#fff9ec"
CATEGORIAS = (
    ("#ffe2c0", "#8b4826"),
    ("#d6edde", "#265f4d"),
    ("#e3e5fa", "#454e88"),
    ("#f7e7a7", "#6b561c"),
)


def decimal(v):
    try:
        n = Decimal(str(v).replace(',', '.'))
    except (InvalidOperation, ValueError):
        raise ValueError('Use valores numéricos sem separador de milhar.') from None
    if not n.is_finite() or n < 0 or n > Decimal('999999999'):
        raise ValueError('Use um valor finito entre zero e 999999999.')
    return n


def fmt(v, casas=2):
    n = Decimal(str(v)).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)
    s = f'{n:,.{casas}f}' if casas else f'{n:,.0f}'
    if casas:
        s = s.rstrip('0').rstrip('.')
    return s.replace(',', '_').replace('.', ',').replace('_', '.')


def texto(valor, minimo=1, maximo=48):
    if not isinstance(valor, str) or not minimo <= len(valor.strip()) <= maximo:
        raise ValueError(f'Texto inválido. Use entre {minimo} e {maximo} caracteres.')
    return valor.strip()


def titulo(valor):
    if not isinstance(valor, list) or len(valor) != 2:
        raise ValueError('O título deve ter exatamente duas linhas.')
    return [texto(v, 1, 30) for v in valor]


@dataclass
class Dado:
    nome: str
    valor: Decimal


class Episodio:
    def __init__(self, caminho):
        cfg = json.loads(Path(caminho).read_text(encoding='utf-8-sig'))
        self.abertura = titulo(cfg['pergunta'])
        self.analise = titulo(cfg.get('titulo_painel', ['Etapa por etapa.', 'Veja a mudança.']))
        self.encerramento = titulo(cfg.get('titulo_resultado', ['O resultado', 'do teste.']))
        self.nome = texto(cfg['titulo'], 1, 30)
        self.metrica = texto(cfg['metrica'], 1, 30)
        self.resultado = texto(cfg['resultado'], 1, 30)
        self.origem = texto(cfg['origem'], 1, 40)
        self.unidade = texto(cfg['unidade'], 1, 10)
        self.antes = decimal(cfg['antes'])
        sentido = cfg.get('sentido', 'reduzir')
        if sentido not in ('reduzir', 'aumentar'):
            raise ValueError('sentido precisa ser reduzir ou aumentar.')
        self.sinal = -1 if sentido == 'reduzir' else 1
        dados = cfg['itens']
        if not isinstance(dados, list) or not 1 <= len(dados) <= 8:
            raise ValueError('Use de 1 a 8 itens por cena.')
        self.itens = [Dado(texto(m['nome'], 1, 30), decimal(m['valor'])) for m in dados]
        if any((it.valor.quantize(Decimal('.01')) != it.valor or it.valor <= 0 for it in self.itens)) or self.antes.quantize(Decimal('.01')) != self.antes:
            raise ValueError('Use variações positivas e até duas casas decimais.')
        medidas = [self.antes] + [it.valor for it in self.itens]
        automatico = min(2, max(0, *(-v.normalize().as_tuple().exponent for v in medidas)))
        self.casas = cfg.get('casas', automatico)
        if type(self.casas) is not int or not 0 <= self.casas <= 2 or any((v.quantize(Decimal(1).scaleb(-self.casas)) != v for v in medidas)):
            raise ValueError('casas aceita 0, 1 ou 2 e precisa representar os dados sem perda.')
        self.depois = self.antes + self.sinal * sum((i.valor for i in self.itens))
        if self.depois < 0:
            raise ValueError('A redução excede a base. Confira dados e unidade.')
        self.total = abs(self.depois - self.antes)
        self.percentual = self.total / self.antes * 100 if self.antes else None
        self.abre = 1.47
        self.batidas = [2.70 + 1.22 * i for i in range(len(self.itens))]
        self.revela = max(7.86, self.batidas[-1] + 1.5)
        self.nquadros = round(max(12, self.revela + 3.7) * 30)
        self.duracao = self.nquadros / 30

    def estados(self, t):
        ps = [fase(t, a, a + 0.64) for a in self.batidas]
        if self.casas == 0:
            ps = [float((it.valor * Decimal(str(p))).quantize(Decimal(1), rounding=ROUND_HALF_UP) / it.valor) for it, p in zip(self.itens, ps)]
        mudanca = sum((it.valor * Decimal(str(p)) for it, p in zip(self.itens, ps)))
        return (ps, self.antes + self.sinal * mudanca)

    def formatar(self, v):
        return fmt(v, self.casas)

@lru_cache(maxsize=230)
def fonte(tam, forte):
    peso = 'Bold' if forte else 'Regular'
    return ImageFont.truetype(str(ATIVOS / 'fontes' / ('NotoSansDisplay-' + peso + '.ttf')), tam)


class Arte:
    def __init__(self, im):
        self.im = im
        self.s = im.width / 720
        self.d = ImageDraw.Draw(im)

    def xy(self, x, y):
        return (round(x * self.s), round(y * self.s))

    def box(self, b):
        return tuple((round(v * self.s) for v in b))

    def ret(self, b, r, c, cont=None, larg=1):
        self.d.rounded_rectangle(self.box(b), round(r * self.s), fill=c, outline=cont, width=max(1, round(larg * self.s)))

    def el(self, x, y, rx, ry, c, cont=None, larg=1):
        self.d.ellipse(self.box((x - rx, y - ry, x + rx, y + ry)), fill=c, outline=cont, width=max(1, round(larg * self.s)))

    def linha(self, coords, c, w=2):
        self.d.line([self.xy(x, y) for x, y in coords], c, width=max(1, round(w * self.s)), joint='curve')

    def poly(self, coords, c):
        self.d.polygon([self.xy(x, y) for x, y in coords], c)

    def txt(self, x, y, t, sz, c=PAPEL, b=True, anc='la', maxw=None):
        size = max(8, round(sz * self.s))
        f = fonte(size, b)
        if maxw:
            w = f.getlength(t)
            limit = maxw * self.s
            if w > limit:
                size = max(8, math.floor(size * limit / w))
                f = fonte(size, b)
        self.d.text(self.xy(x, y), t, fill=c, font=f, anchor=anc)


def subir(t, inicio, duracao):
    """Retorna a visibilidade e a distância vertical de uma entrada."""
    p = fase(t, inicio, inicio + duracao)
    return p, 20 * (1 - p)


class Filme:
    MODAL = (42, 287, 650, 960)

    def __init__(self, episodio, largura, cenario='bancada'):
        self.ep = episodio
        self.w = largura
        self.h = largura * 16 // 9
        self.pico = Pico(ATIVOS / 'pico')
        segundo = 'central' if cenario == 'bancada' else 'bancada'
        self.fundos = [
            Image.open(ATIVOS / 'cenarios' / (nome + '.jpg')).convert('RGB')
            .resize((self.w, self.h), Image.Resampling.LANCZOS)
            for nome in (cenario, segundo)
        ]
        self.escuro = ImageEnhance.Brightness(self.fundos[0]).enhance(0.62)
        self.central = ImageEnhance.Brightness(self.fundos[1]).enhance(0.78)

    def quantidade(self, valor):
        return self.ep.formatar(valor) + ' ' + self.ep.unidade

    def telefone(self, c, t):
        e = self.ep
        c.ret((71,313,422,946),35,"#0b1b1b")
        c.ret((52,292,412,926),36,"#192c2c", "#8dafa2", 2)
        c.ret((70,311,394,903),24,"#234a41")
        c.ret((182,326,277,334),4,"#81a398")
        c.ret((91,380,373,602),20,"#10362e")
        c.txt(110, 406, e.metrica, 25, NEVOA, maxw=243)
        p, desloc = subir(t, 0.21, 0.34)
        if p > 0:
            c.txt(104, 473 + desloc, self.quantidade(e.antes), 68, PAPEL, maxw=251)
        c.ret((112,557,352,569),6,"#385c50")
        if p > .01:
            c.ret((112,557,112+240*p,569),min(6,120*p), AMBAR)
        for i, (bg, ink) in enumerate(CATEGORIAS[:len(e.itens)]):
            x = 100 + i * 66
            _, dy = subir(t, 0.30 + i * 0.08, 0.30)
            c.ret((x,643+dy,x+55,698+dy),13,bg)
            if i % 2:
                c.el(x+27,670+dy,10,10,None,ink,3)
                c.el(x+27,670+dy,2,2,ink)
            else:
                c.ret((x+13,663+dy,x+42,681+dy),3,ink)
                c.ret((x+13,657+dy,x+26,667+dy),2,ink)
        pressionado = pico(t, e.abre - 0.05, e.abre, e.abre + 0.12, e.abre + 0.23)
        c.ret((100,798+4*pressionado,391,858),13,MENTA if pressionado < 0.3 else AMBAR)
        c.txt(242, 828 + pressionado * 2, 'Ver detalhes', 27, TINTA, True, 'mm')
        impacto = pico(t, e.abre - .02, e.abre + .07, e.abre + .10, e.abre + .24)
        if impacto > 0.03:
            raio = 5 + impacto * 24
            c.el(386,831,raio,raio,None,AMBAR,3)

    def cabecalho(self, c, t, fim):
        e = self.ep
        etapa = fase(t, e.abre, e.abre + 0.24)
        titulo_ = e.abertura if etapa < .5 else (e.encerramento if fim > .5 else e.analise)
        cor = AMBAR if etapa < .5 else MENTA
        origem = 'Simulação' if 'simul' in e.origem.casefold() else e.origem
        c.txt(46, 70, e.nome.upper(), 20, NEVOA, maxw=335)
        c.ret((410,54,648,94),15,"#214339","#3e6c5b")
        c.el(428,74,4,4,AMBAR)
        c.txt(446, 74, origem, 19, PAPEL, True, 'lm', 177)
        intro = fase(t, 0, 0.19)
        c.txt(42, 117 + 9*(1-intro), titulo_[0], 62, PAPEL, maxw=606)
        c.txt(42, 188 + 9*(1-intro), titulo_[1], 65, cor, maxw=606)

    def grafico(self, c, ps):
        e = self.ep
        x0, x1, y0, y1 = 133, 601, 554, 663
        teto = max(e.antes, e.depois, Decimal('.01'))

        def altura(valor):
            return y1 - float(valor / teto) * (y1 - y0)

        c.linha([(x0,y0),(x1,y0)],LINHA,1)
        c.linha([(x0,y1),(x1,y1)],LINHA,2)
        c.txt(120, y0, e.formatar(teto), 19, SUBTEXTO, False, 'rm', 52)
        c.txt(120, y1, '0', 19, SUBTEXTO, False, 'rm')
        coord = [(x0, altura(e.antes))]
        acumulado = e.antes
        for i, andamento in enumerate(ps):
            if andamento <= 0:
                break
            valor = acumulado + e.sinal * e.itens[i].valor * Decimal(str(andamento))
            x = mistura(coord[-1][0], x0 + (i+1)*(x1-x0)/len(ps), andamento)
            coord.append((x, altura(valor)))
            acumulado += e.sinal * e.itens[i].valor
        if len(coord) > 1:
            c.poly([(x0,y1), *coord, (coord[-1][0],y1)],"#d7e9d9")
            c.linha(coord, VERDE, 5)
        for x, y in coord[:-1]:
            c.el(x,y,4,4,VERDE)
        x, y = coord[-1]
        c.el(x,y,10,10,CARTAO,VERDE,4)

    def etapa(self, c, t, index):
        e = self.ep
        if index < 0:
            c.ret((70,710,620,827),17,"#ebeee0")
            c.txt(91, 747, 'Ponto de partida', 31, TINTA)
            c.txt(92, 789, 'Cada item altera este valor.', 23, SUBTEXTO, False)
            return

        p, dy = subir(t, e.batidas[index], 0.19)
        cor, tinta = CATEGORIAS[index % len(CATEGORIAS)]
        c.ret((70+24*(1-p),710+dy,620,827+dy),17,cor)
        item = e.itens[index]
        sinal = '–' if e.sinal < 0 else '+'
        c.txt(92, 739+dy, item.nome, 31, tinta, maxw=301)
        etiqueta = f'Item {index+1} de {len(e.itens)}'
        c.txt(94, 790+dy, etiqueta, 22, tinta, False)
        c.txt(601, 769+dy, sinal+self.quantidade(item.valor), 36, tinta, True, 'rm', 178)

    def resumo(self, c, t):
        e = self.ep
        d = t - e.revela
        p, dy = subir(d, 0.12, 0.25)
        if p > 0:
            c.txt(71, 424+dy, e.resultado, 27, SUBTEXTO, maxw=530)
            c.txt(65, 465+dy, self.quantidade(e.total), 104, VERDE, maxw=548)
        if e.percentual is not None and d > .47:
            _, dy = subir(d, .47, .27)
            sinal = '–' if e.sinal < 0 else '+'
            c.ret((74,600+dy,616,662+dy),14,"#d5ecda")
            c.txt(91, 631+dy, sinal+fmt(e.percentual,1)+'% sobre o valor inicial', 26, VERDE, True, 'lm', 510)
        teto = max(e.antes, e.depois, Decimal('.01'))
        for i, (rotulo, valor, cor) in enumerate((
            ('Antes',e.antes,"#b76c37"), ('Depois',e.depois,VERDE)
        )):
            entrada = .41 + .42*i
            if d <= entrada:
                continue
            y = 705 + 104*i
            c.txt(75,y,rotulo,25,TINTA)
            c.txt(617,y+13,self.quantidade(valor),29,TINTA,True,'rm',301)
            c.ret((76,y+44,617,y+61),7,"#dce5d7")
            largura = 540*float(valor/teto)*fase(d,entrada,entrada+.39)
            if largura > 0.6:
                c.ret((76,y+44,76+largura,y+61),min(7,largura/2),cor)

    def modal(self, im, t, abertura, ps, atual):
        e = self.ep
        cartao = Image.new('RGBA', im.size)
        c = Arte(cartao)
        x0,y0,x1,y1 = self.MODAL
        c.ret(self.MODAL,32,CARTAO,"#c4d9ca",2)
        final = t >= e.revela
        rotulo = 'Resumo da medição' if final else 'Detalhes da medição'
        cor = "#d5ecda" if final else "#dde9e2"
        c.ret((68,311,622,391),18,cor)
        c.el(95,351,9,9,VERDE)
        c.txt(117,351,rotulo,26,TINTA,True,'lm',435)
        if final:
            self.resumo(c,t)
        else:
            c.txt(71, 417, e.metrica, 24, SUBTEXTO, maxw=410)
            c.txt(68, 453, self.quantidade(atual), 65, TINTA, maxw=558)
            self.grafico(c, ps)
            index = sum(t >= batida for batida in e.batidas) - 1
            self.etapa(c, t, index)
            c.txt(73,865,'Variação acumulada',23,SUBTEXTO)
            c.txt(618,876,self.quantidade(abs(atual-e.antes)),28,VERDE,True,'rm',230)
            for i, andamento in enumerate(ps):
                passo = 546 / len(ps)
                x = 73 + passo*i
                c.ret((x,921,x+passo-8,931),5,"#dee8dc")
                progresso = (passo-8)*andamento
                if progresso > .5:
                    c.ret((x,921,x+progresso,931),min(5,progresso/2),VERDE)
        crop = cartao.crop(c.box(self.MODAL))
        escala = .88 + .12*abertura + .018*math.sin(math.pi*abertura)
        largura, altura = (round(d*escala) for d in crop.size)
        if escala != 1:
            crop = crop.resize((largura, altura), Image.Resampling.LANCZOS)
        cx = round((x0+x1)*c.s/2 - largura/2)
        cy = round((y0+y1)*c.s/2 - altura/2 + 30*(1-abertura)*c.s)
        if abertura < 1:
            crop.putalpha(crop.getchannel('A').point(lambda a: round(a*abertura)))
        sombra = Image.new('RGBA', crop.size)
        ImageDraw.Draw(sombra).rounded_rectangle(
            (0, 0, largura-1, altura-1), radius=round(30*c.s), fill=(8, 24, 23, round(170*abertura))
        )
        pos_sombra = (cx + round(8*c.s), cy + round(15*c.s))
        im.paste(sombra, pos_sombra, sombra)
        im.paste(crop,(cx,cy),crop)

    def quadro(self, t):
        e = self.ep
        abertura = fase(t, e.abre, e.abre + .31)
        troca = fase(t, e.abre + .23, e.abre + .65)
        fim = fase(t, e.revela, e.revela + .24)
        fundo = self.fundos[0] if abertura == 0 else Image.blend(self.fundos[0], self.escuro, abertura)
        im = Image.blend(fundo, self.central, troca*.82)
        c = Arte(im)
        base_telefone = im if abertura == 0 else im.copy()
        self.telefone(Arte(base_telefone), t)
        if abertura > 0:
            im = Image.blend(im, base_telefone, 1 - .82*abertura)
            c = Arte(im)
        self.cabecalho(c, t, fim)
        ps, atual = e.estados(t)
        # A pata aciona o botão e o mascote recua para o canto inferior.
        escala = mistura(.98,.69,abertura)
        ox, oy = mistura(327,425,abertura), mistura(582,894,abertura)
        toque = pico(t, e.abre-.50, e.abre-.03, e.abre+.06, e.abre+.32)
        batida = max(pico(t,a-.08,a+.10,a+.29,a+.62) for a in e.batidas)
        aponta = batida*abertura
        alegria = pico(t,e.revela+.95,e.revela+1.21,e.revela+1.46,e.revela+2.10)
        salto = math.sin(math.pi*limitar((t-e.revela-.94)/.47))*16
        c.el(ox+190*escala,oy+356*escala,58*escala,5*escala,"#143330")
        olhar = toque + aponta*(.65-.42*sum(ps)/len(ps))
        self.pico.desenhar(im,t,complex(ox*c.s,oy*c.s),escala*c.s,
                           toque,aponta,alegria,olhar,salto)
        if abertura > 0:
            self.modal(im,t,abertura,ps,atual)
        return im
