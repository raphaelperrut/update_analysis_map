"""HTML interativo do panorama: um arquivo só, sem internet, com as quatro escalas e todos os conjuntos."""
import datetime
import json
import os

from . import folhas

COR = {"mar": "#ffffff", "terra": "#eef0f2", "grade": "#c9ced4", "divisa": "#7d8791", "borda": "#ffffff",
       "selecao": "#10243e", "em dia": "#2e8b3d", "olhar com calma": "#f2b630", "pior": "#6d0f0f", "melhor": "#e8674f",
       "sem nota": "#a9afb6", "não há": "#c5cedb", "só na imagem": "#8a6bbf", folhas.FALTA_CONJUNTO: "#8a6bbf", "risco": "#6b727a"}


def _mistura(a, b, t):
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{int(x + (y - x) * t + 0.5):02x}" for x, y in zip(a, b))


def cor(nota, situacao, lim):
    """Verde e amarelo fixos; abaixo do limite de atualizar, vermelho mais escuro quanto pior a nota."""
    p = folhas.parecer(nota, situacao, lim)
    if p == "atualizar":
        return _mistura(COR["pior"], COR["melhor"], min(1, nota / lim[1]))
    return COR["não há" if p == "não há na carta" else p]


def tinta(fundo):
    """Preto ou branco, o que se lê melhor sobre o fundo."""
    r, g, b = (int(fundo[i:i + 2], 16) for i in (1, 3, 5))
    return "#ffffff" if 0.299 * r + 0.587 * g + 0.114 * b < 140 else "#1c1c1c"


def legenda(lim):
    d, a = (f"{v:.2f}".replace(".", ",") for v in lim)
    return [((COR["pior"], COR["melhor"]), f"0 a {a}: atualizar (mais escuro, pior)"), ((COR["olhar com calma"],), f"{a} a {d}: olhar com calma"),
            ((COR["em dia"],), f"{d} a 1: em dia"), ((COR["só na imagem"],), "falta na carta, só na imagem"),
            ((COR["sem nota"],), "avaliada, sem nota"),
            ((COR["não há"],), "a carta não tem essas feições"), ((COR["terra"],), "não avaliada")]


def grava(arquivo, regs, lim, conjuntos, escala, conjunto=None):
    g = folhas.grade()
    dados = {"lim": lim, "cor": COR, "conjuntos": conjuntos, "escala": escala, "conjunto": conjunto,
             "lado": folhas.LADO, "gerado": datetime.datetime.now().strftime("%d/%m/%Y"),
             "legenda": legenda(lim), "grade": g["grade"], "ufs": g["ufs"], "mi100": g["mi100"], "mi250": g["mi250"],
             "fontes": g["fontes"], "folhas": [_folha(r, conjuntos) for r in regs]}
    # "<" escapado: nenhum nome de carta consegue fechar o script
    js = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados", "panorama.html"), encoding="utf-8") as f:
        modelo = f.read()
    tmp = arquivo + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(modelo.replace("/*DADOS*/null", js))
    os.replace(tmp, arquivo)


def _folha(r, conjuntos):
    e, c, li = r["escala"], r["col"], r["lin"]
    return {"e": e, "c": c, "l": li, "mi": folhas.mi(e, c, li), "inom": folhas.inom(e, c, li), "carta": r["carta"],
            "dv": r["data_vetores"], "di": r["data_imagem"], "em": "/".join(reversed(r["avaliada_em"].split("-"))),
            "falta": r["quadros_sem_resposta"], "rev": r["revisada"],
            "surgiu": r["surgiu"], "n": [_duas(r["nota"])] + [_duas(r["conjuntos"][x]["nota"]) for x in conjuntos],
            "s": [folhas.situacao_geral(r)] + [r["conjuntos"][x]["situacao"] for x in conjuntos]}


def _duas(v):
    """Duas casas, como na tela: a página compara com os limites o mesmo número que nota.parecer compara."""
    return None if v is None else float(f"{v:.2f}")
