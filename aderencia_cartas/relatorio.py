"""Relatório do lote: ranking das cartas, o que atualizar em cada uma e as contas que levaram à nota."""
import base64
import csv
import html
import os
import re

from qgis.core import QgsGeometry, QgsVectorLayer
from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice, QPointF
from qgis.PyQt.QtGui import QColor, QImage, QPainter, QPen

from . import classes as K
from . import nota
from .motor import _le
from .quadros import _caminho, _suaviza

ANOS_CARTA_RECENTE = 5  # carta até este número de anos mais velha que a imagem, com nota baixa: investigar
CORES = {"em dia": "#cfe8cf", "olhar com calma": "#fbe7a8", "atualizar": "#f4b9ae",
         "não avaliável": "#dddddd", "não há": "#f6f6f6",
         "só na imagem": "#ddd0f0"}
COR_MARCA = {"confere": "#2e8b3d", "mudou_em_parte": "#e0a100", "mudou_de_tipo": "#c8321e",
             "nao_existe": "#c8321e", "nao_da_para_ver": "#9a9a9a", "nova": "#7a2fd0"}
NOME_MARCA = {"confere": "confere", "mudou_em_parte": "mudou em parte", "mudou_de_tipo": "mudou de tipo",
              "nao_existe": "não existe mais", "nao_da_para_ver": "não dá para ver"}
CSS = """body{font:15px/1.5 system-ui,Segoe UI,Arial,sans-serif;color:#1c1c1c;max-width:1100px;margin:24px auto;
padding:0 16px}h1{font-size:24px}h2{font-size:19px;margin-top:36px;border-top:1px solid #ccc;padding-top:18px}
h3{font-size:15px;margin:18px 0 6px}table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border:1px solid #cfcfcf;padding:6px 8px;text-align:left;vertical-align:top}th{background:#f1f1f1}
td.n{text-align:right;white-space:nowrap}.g{font-weight:700;font-size:16px}.s{color:#555;font-size:13px}
.rolar{overflow-x:auto}img{max-width:560px;width:100%;border:1px solid #ccc}.leg{background:#f7f7f7;border:1px solid #ddd;padding:8px 10px}"""


def pct(v):
    return "–" if v is None else f"{100 * v:.0f}%"


def nt(v):
    """Nota de 0 a 1, com vírgula."""
    return "–" if v is None else f"{v:.2f}".replace(".", ",")


def _virgula(v):
    return f"{v:.1f}".replace(".", ",")


def legenda(lim):
    """[(cor, texto)] do sentido da nota, igual na janela e no relatório."""
    return [(CORES["em dia"], f"{nt(lim[0])} a 1: em dia"),
            (CORES["olhar com calma"], f"{nt(lim[1])} a {nt(lim[0])}: olhar com calma"),
            (CORES["atualizar"], f"0 a {nt(lim[1])}: atualizar"),
            (CORES["só na imagem"], "falta na carta, só na imagem (▲ ao lado da nota: conjunto inteiro e grande)"),
            (CORES["não avaliável"], "sem nota: não avaliável")]


def legenda_marcas():
    return [(COR_MARCA["confere"], "confere"), (COR_MARCA["mudou_em_parte"], "mudou em parte"),
            (COR_MARCA["nao_existe"], "não existe ou mudou de tipo"), (COR_MARCA["nao_da_para_ver"], "não dá para ver"),
            (COR_MARCA["nova"], "novo na imagem, falta na carta")]


def itens_legenda(itens):
    """HTML simples, que serve no relatório e em um QLabel."""
    return " &nbsp; ".join(f"<span style='background-color:{c};color:{c}'>&nbsp;■&nbsp;</span> {html.escape(t)}"
                           for c, t in itens)


def legenda_html(lim):
    return f"<p class=leg><b>Legenda da nota:</b> {itens_legenda(legenda(lim))}</p>"


def ano(texto):
    """Aceita 03/1978, 1978-03 ou 1978. Devolve o ano com fração, ou None."""
    m = re.search(r"(1[89]\d\d|20\d\d)", texto or "")
    if not m:
        return None
    mes = re.search(r"\b(0?[1-9]|1[0-2])\b", (texto[:m.start()] + " " + texto[m.end():]))
    return int(m.group(1)) + ((int(mes.group(1)) - 1) / 12 if mes else 0)


def por_parecer(r, parecer):
    return [c for c, v in r["conjuntos"].items() if v["parecer"] == parecer]


def frase(r):
    """'atualizar X e Y' em uma linha."""
    def junta(lst):
        lst = [x.lower() for x in lst]
        return lst[0] if len(lst) == 1 else ", ".join(lst[:-1]) + " e " + lst[-1]
    at, olhar = por_parecer(r, "atualizar"), por_parecer(r, "olhar com calma")
    grandes = [f"{K.NOME_COMPONENTE[x['componente']]} ({_medida(x['componente'], x['medida'])} na imagem)"
               for x in r["surgiu"] if x["grande"]]
    novos = [K.NOME_COMPONENTE[x["componente"]] for x in r["surgiu"] if not x["grande"]]
    if not at and not olhar and not novos and not grandes:
        t = "nada a atualizar agora" if r["nota"] is not None else "não foi possível avaliar"
    else:
        t = "; ".join(([f"a carta não tem {junta(grandes)}"] if grandes else []) + ([f"atualizar {junta(at)}"] if at else []) + ([f"olhar com calma {junta(olhar)}"] if olhar else [])
                      + ([f"ver o que surgiu e a carta não tinha: {junta(novos)}"] if novos else []))
    return t[0].upper() + t[1:]


def investigar(r):
    a, b = ano(r["data_vetores"]), ano(r["data_imagem"])
    return (a is not None and b is not None and r["nota"] is not None and b - a <= ANOS_CARTA_RECENTE
            and r["nota"] < r["limites"][1])


def _medida(comp, v):
    forma = K.COMPONENTES[comp][1]
    if forma == "linha":
        s = f"{v / 1000:,.1f} km"
    elif forma == "area":
        s = f"{v / 1e4:,.0f} ha"
    else:
        s = f"{v:,.0f}"
    return s.replace(",", "x").replace(".", ",").replace("x", ".")


def _conferido(comp, v):
    """Proporção olhada; na edificação e nas ruas, o tamanho da amostra."""
    if comp == "arruamento" and v["conferido"] < 0.999:
        return f"amostra de {_medida(comp, v['V'] + v['X'])} ({pct(v['conferido'])})"
    if comp == "edificacao" and v["conferido"] < 0.999:
        return f"amostra de {v['V'] + v['X']:.0f} ({pct(v['conferido'])})"
    return pct(v["conferido"])


def mapa(r, largura=900):
    """Desenho da carta colorido pelas marcas. Não leva a imagem de satélite junto."""
    t = _le(os.path.join(r["pasta"], "tarefa.json"))
    folha = QgsGeometry.fromWkt(t["folha"])
    e = folha.boundingBox()
    k = largura / e.width()
    img = QImage(largura, int(e.height() * k) + 1, QImage.Format.Format_RGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    _suaviza(p)

    def px(x, y):
        return QPointF((x - e.xMinimum()) * k, (e.yMaximum() - y) * k)
    arq = os.path.join(r["pasta"], "marcas.gpkg")
    for pre, s in (("conferidas", "a"), ("novas", "a"), ("conferidas", "l"), ("novas", "l"), ("conferidas", "p"),
                   ("novas", "p")):
        for f in QgsVectorLayer(f"{arq}|layername={pre}_{s}", "x", "ogr").getFeatures():
            if pre == "novas" and not f["conta"]:
                continue
            cor = QColor(COR_MARCA["nova" if pre == "novas" else f["marca"]])
            g = f.geometry()
            if s == "p" or (f["componente"] == "edificacao" and pre != "novas"):
                c = g.centroid().asPoint()
                p.setPen(QPen(QColor("#ffffff"), 0.8))
                p.setBrush(cor)
                p.drawEllipse(px(c.x(), c.y()), 4, 4)
                continue
            cam = _caminho(g, px)
            if s == "a":
                meio = QColor(cor)
                meio.setAlpha(70)
                p.fillPath(cam, meio)
            p.strokePath(cam, QPen(cor, 1.0 if s == "a" else 2.2))
    p.strokePath(_caminho(folha, px), QPen(QColor("#333333"), 1.5))
    p.end()
    dados = QByteArray()
    b = QBuffer(dados)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(b, "PNG")
    b.close()
    return base64.b64encode(bytes(dados)).decode("ascii")


def ordena(resultados):
    """Primeiro as cartas a atualizar, depois as de olhar com calma e as em dia; em cada grupo, da menor nota para a maior.

    Carta sem um conjunto que ocupa bastante espaço na imagem vai para o primeiro grupo, seja qual for a nota.
    As que não deu para avaliar ficam no fim.
    """
    grupos = {"atualizar": 0, "olhar com calma": 1, "em dia": 2, "não avaliável": 3}

    def chave(r):
        g = 0 if r["falta_conjunto"] else grupos[nota.parecer(r["nota"], *r["limites"])]
        return g, r["nota"] is None, r["nota"] or 0, r["nome"]
    return sorted(resultados, key=chave)


def cor_da_nota(r):
    p = nota.parecer(r["nota"], *r["limites"])
    return CORES["só na imagem" if r["falta_conjunto"] and p != "atualizar" else p]


def nota_marcada(r):
    """Nota da carta, com um sinal quando falta nela um conjunto inteiro."""
    return nt(r["nota"]) + (" ▲" if r["falta_conjunto"] else "")


def _celula(v):
    """Texto de fora na planilha não pode virar fórmula."""
    v = str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def grava_csv(resultados, arq):
    with open(arq, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["posicao", "carta", "escala", "data_vetores", "data_imagem", "nota_carta", "o_que_fazer",
                    "investigar"] + [f"nota_{c}" for c in K.CONJUNTOS] + ["falta_conjunto_inteiro"])
        for i, r in enumerate(ordena(resultados), 1):
            w.writerow([i, _celula(r["nome"]), r["escala"], _celula(r["data_vetores"]), _celula(r["data_imagem"]), _n(r["nota"]), frase(r), "sim" if investigar(r) else ""]
                       + [_n(r["conjuntos"][c]["nota"]) for c in K.CONJUNTOS]
                       + [", ".join(K.NOME_COMPONENTE[x["componente"]] for x in r["surgiu"] if x["grande"])])


def _n(v):
    return "" if v is None else f"{v:.3f}".replace(".", ",")


def grava_html(resultados, arq):
    e = html.escape
    rs = ordena(resultados)
    lim = rs[0]["limites"]
    h = ["<!doctype html><html lang='pt-br'><meta charset='utf-8'>"
         "<meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>Aderência das cartas</title><style>{CSS}</style>"
         "<h1>Aderência das cartas à imagem atual</h1>",
         f"<p>{len(rs)} {'carta' if len(rs) == 1 else 'cartas'}, da que mais precisa de atualização para a que "
         f"menos precisa. <b>A nota vai de 0 a 1: 1 é carta em dia, 0 é nada mais coincide.</b></p>"
         + legenda_html(lim) + "<p>Estes limites são iniciais e ainda não foram calibrados com cartas da DSG. A data é informativa e "
         "não entra na conta.</p>",
         "<div class='rolar'><table><tr><th>#<th>Carta<th>Vetores<th>Nota"]
    h += [f"<th>{e(c)}" for c in K.CONJUNTOS] + ["<th>O que fazer</tr>"]
    for i, r in enumerate(rs, 1):
        h.append(f"<tr><td class=n>{i}<td><a href='#c{i}'>{e(r['nome'])}</a><br><span class=s>1:{r['escala']:,}</span>"
                 .replace(",", ".") + f"<td>{e(r['data_vetores'] or 'sem data')}<td class='n g'"
                 + (f" style='background:{cor_da_nota(r)}'" if r["falta_conjunto"] else "") + f">{nota_marcada(r)}")
        for c in K.CONJUNTOS:
            v = r["conjuntos"][c]
            txt = nt(v["nota"]) if v["nota"] is not None else e(v["situacao"].replace("não há", "não há na carta"))
            h.append(f"<td class=n style='background:{CORES[v['parecer']]}'>{txt}")
        extra = "<br><b>Investigar:</b> carta recente com nota baixa" if investigar(r) else ""
        falta = f"<br><b>Incompleta:</b> faltam {len(r['faltam'])} quadros" if r["faltam"] else ""
        h.append(f"<td>{e(frase(r))}{extra}{falta}</tr>")
    h.append("</table></div>")
    h.append("<h3>Como a nota é calculada</h3><p>Para cada conjunto: <b>nota = o que ainda confere ÷ (o que está na "
             "carta + o que é novo na imagem)</b>. Linhas são medidas em metros, áreas em m² e edificações por "
             "quantidade. O que não deu para ver fica fora da conta. A IA só marca se cada feição confere; quem "
             "calcula é o plugin. Nas vias vale a menor nota entre estradas e ruas; na hidrografia, entre "
             "drenagem e massa d'água. A nota da carta é a média simples dos conjuntos avaliados. O que a carta não tinha entre as feições "
             "principais e aparece na imagem fica sem nota e sai como aviso. "
             "<b>▲</b>: falta na carta um conjunto inteiro, que ocupa bastante espaço na imagem. A nota não mede essa falta, e "
             "por isso a carta sobe para o grupo das que precisam de atualização.</p>")
    for i, r in enumerate(rs, 1):
        h.append(f"<h2 id='c{i}'>{i}. {e(r['nome'])}: nota {nota_marcada(r)}</h2><p>{e(frase(r))}.</p><p class=s>"
                 f"{e(r['modelagem'])}; vetores: {e(r['data_vetores'] or 'sem data')}; imagem: {e(r['imagem'])}, "
                 f"{e(r['data_imagem'] or 'sem data')}; "
                 f"{_virgula(r['res'])} m por pixel enviado à IA; folha: {e(r['moldura'])}"
                 f"{'; marcas revisadas pelo operador' if r['revisado'] else ''}.</p>")
        h.append(f"<img alt='Carta colorida pelas marcas' src='data:image/png;base64,{mapa(r)}'><p class=s><b>Legenda do mapa:</b> "
                 f"{itens_legenda(legenda_marcas())}</p><div class='rolar'><table><tr><th>Feições<th>Na carta (T)<th>Conferido<th>Não deu para ver (X)"
                 "<th>Confere (C)<th>Novo (N)<th>Nota</tr>")
        for c, v in r["componentes"].items():
            if v["situacao"] == "não há":
                h.append(f"<tr><td>{K.NOME_COMPONENTE[c]}<td colspan=6 class=s>não há feições deste tipo entre as "
                         "principais da carta, nem novas na imagem</tr>")
                continue
            h.append(f"<tr><td>{K.NOME_COMPONENTE[c]}<td class=n>{_medida(c, v['T'])}<td class=n>{_conferido(c, v)}"
                     f"<td class=n>{_medida(c, v['X'])}<td class=n>{_medida(c, v['C'])} de {_medida(c, v['V'])}"
                     f"<td class=n>{_medida(c, v['N'])}<td class='n g'>"
                     f"{nt(v['nota']) if v['nota'] is not None else e(v['situacao'])}</tr>")
        h.append("</table></div>")
        if r["observacoes"]:
            h.append("<h3>Maiores diferenças</h3><ul>")
            for c, lst in r["observacoes"].items():
                itens = [f"{e((q + ' ' + et).strip())}, {_medida(c, m)}: {e(NOME_MARCA.get(marca, marca))}"
                         f"{'. ' + e(o) if o else ''}" for m, q, et, marca, _, o in lst]
                h.append(f"<li><b>{K.NOME_COMPONENTE[c]}</b><ul>" + "".join(f"<li>{x}" for x in itens) + "</ul>")
            h.append("</ul>")
        if r["avisos"] or r["faltam"]:
            h.append("<h3>Avisos</h3><ul>" + "".join(f"<li>{e(a)}" for a in r["avisos"])
                     + (f"<li>quadros sem resposta da IA: {', '.join(r['faltam'])}; a nota é parcial"
                        if r["faltam"] else "") + "</ul>")
    with open(arq, "w", encoding="utf-8") as f:
        f.write("\n".join(h) + "</html>")
