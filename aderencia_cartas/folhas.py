"""Folhas do mapeamento sistemático: posição, nomes (INOM e MI) e o GeoJSON das notas.

Não depende da janela nem da IA. Só de_resultado usa o QGIS, para levar a moldura a graus.
"""
import datetime
import json
import math
import os
import re
import unicodedata

LADO = {25000: (0.125, 0.125), 50000: (0.25, 0.25), 100000: (0.5, 0.5), 250000: (1.5, 1.0)}  # graus (x, y)
ESCALAS = list(LADO)
FORMATO = "aderencia-cartas"
VERSAO_FORMATO = 1
FOLGA_MOLDURA = 0.05  # parte do lado da folha que a moldura lida pode divergir da folha padrão
CENTRO_100K = ["I", "II", "III", "IV", "V", "VI"]
QUADRANTE_25K = ["NO", "NE", "SO", "SE"]


FALTA_CONJUNTO = "falta conjunto inteiro"  # situação da nota geral: a carta não tem algo grande que a imagem mostra


class ErroFolha(Exception):
    """Problema no arquivo ou na folha, com texto para o operador."""


# ------------------------------------------------------------------ posição e nomes

def celula(escala, lon, lat):
    """(coluna, linha) da folha que contém o ponto; coluna 0 em 180° O, linha 0 no polo norte."""
    lx, ly = LADO[escala]
    return math.floor((lon + 180) / lx + 1e-9), math.floor((90 - lat) / ly + 1e-9)


def limites(escala, col, lin):
    """(oeste, sul, leste, norte) em graus. As divisões são exatas em ponto flutuante."""
    lx, ly = LADO[escala]
    return -180 + col * lx, 90 - (lin + 1) * ly, -180 + (col + 1) * lx, 90 - lin * ly


def centro(escala, col, lin):
    x0, y0, x1, y1 = limites(escala, col, lin)
    return (x0 + x1) / 2, (y0 + y1) / 2


def inom(escala, col, lin):
    """Índice de nomenclatura, como SC-22-Z-B-III-1-SE."""
    lon, lat = centro(escala, col, lin)
    fuso = math.floor((lon + 180) / 6) + 1
    faixa = math.floor(abs(lat) / 4)
    x = lon + 180 - (fuso - 1) * 6                                       # a partir do oeste da folha 1:1.000.000
    y = (faixa + 1) * 4 - lat if lat >= 0 else -faixa * 4 - lat          # a partir do norte dela
    s = f"{'N' if lat >= 0 else 'S'}{chr(65 + faixa)}-{fuso}-{'VXYZ'[int(y // 2) * 2 + int(x // 3)]}"
    x, y = x % 3, y % 2
    s += "-" + "ABCD"[int(y) * 2 + int(x // 1.5)]
    if escala == 250000:
        return s
    x, y = x % 1.5, y % 1
    s += "-" + CENTRO_100K[int(y // 0.5) * 3 + int(x // 0.5)]
    if escala == 100000:
        return s
    return s + _parte(escala, col, lin)


def _parte(escala, col, lin):
    """-1 a -4 em 1:50.000; -1-NO a -4-SE em 1:25.000."""
    if escala == 50000:
        return f"-{(lin % 2) * 2 + col % 2 + 1}"
    return f"-{(lin // 2 % 2) * 2 + col // 2 % 2 + 1}-{QUADRANTE_25K[(lin % 2) * 2 + col % 2]}"


_grade = None


def grade():
    """Articulação do Brasil: faixas de folhas por escala, MI e contorno das UFs."""
    global _grade
    if _grade is None:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados", "grade_brasil.json"),
                  encoding="utf-8") as f:
            _grade = json.load(f)
    return _grade


def mi(escala, col, lin):
    """Número do mapa índice, como 1644-1-SE; vazio quando as fontes públicas não o dizem."""
    if escala == 250000:
        return grade()["mi250"].get(f"{col}_{lin}", "")
    n = LADO[100000][0] / LADO[escala][0]
    base = grade()["mi100"].get(f"{int(col // n)}_{int(lin // n)}", "")
    return base + _parte(escala, col, lin) if base and escala != 100000 else base


def na_grade(escala, col, lin):
    return any(f[0] == lin and f[1] <= col <= f[2] for f in grade()["grade"][str(escala)])


def nome(escala, col, lin):
    m = mi(escala, col, lin)
    return (f"MI {m} · " if m else "") + inom(escala, col, lin)


def rotulo(escala):
    return f"1:{escala:,}".replace(",", ".")


def folha_da_moldura(escala, x0, y0, x1, y1):
    """Célula cuja folha padrão coincide com o retângulo em graus; ErroFolha se nenhuma coincide."""
    for e in [escala] + [e for e in ESCALAS if e != escala]:
        lx, ly = LADO[e]
        c = celula(e, (x0 + x1) / 2, (y0 + y1) / 2)
        p = limites(e, *c)
        if all(abs(a - b) <= FOLGA_MOLDURA * lado for a, b, lado in zip((x0, y0, x1, y1), p, (lx, ly, lx, ly))):
            if e == escala:
                return c
            raise ErroFolha(f"a moldura é de {rotulo(e)}, mas a carta foi avaliada como {rotulo(escala)}")
    raise ErroFolha(f"o enquadramento não é o de uma folha padrão {rotulo(escala)}")


# ------------------------------------------------------------------ registro de uma folha

def chave(conjunto):
    """'Área edificada' -> 'area_edificada'"""
    s = unicodedata.normalize("NFD", conjunto.lower())
    return re.sub(r"[^a-z0-9]+", "_", "".join(c for c in s if not unicodedata.combining(c))).strip("_")


def de_resultado(r):
    """Registro da folha a partir do resultado de motor.calcula."""
    from qgis.core import QgsCoordinateReferenceSystem, QgsGeometry

    from . import leitura
    from .classes import NOME_COMPONENTE
    with open(os.path.join(r["pasta"], "tarefa.json"), encoding="utf-8") as f:
        t = json.load(f)
    g = QgsGeometry.fromWkt(t["folha"])
    g.transform(leitura.transforma(QgsCoordinateReferenceSystem(t["src"]), leitura.SIRGAS))
    b = g.boundingBox()
    col, lin = folha_da_moldura(r["escala"], b.xMinimum(), b.yMinimum(), b.xMaximum(), b.yMaximum())
    quando = os.path.getmtime(os.path.join(r["pasta"], "resultado.json"))
    return {"escala": r["escala"], "col": col, "lin": lin, "carta": r["nome"], "data_vetores": r["data_vetores"] or "",
            "data_imagem": r["data_imagem"] or "", "imagem": r["imagem"] or "",
            "avaliada_em": datetime.date.fromtimestamp(quando).isoformat(), "quadros_sem_resposta": len(r["faltam"]),
            "revisada": bool(r["revisado"]), "versao_calculo": r["versao"], "nota": r["nota"],
            "surgiu": ", ".join(NOME_COMPONENTE[c] for v in r["conjuntos"].values() for c in v["so_na_imagem"]),
            "falta_conjunto": r["falta_conjunto"],
            "conjuntos": {c: {"nota": v["nota"], "situacao": v["situacao"]} for c, v in r["conjuntos"].items()}}


def parecer(nota, situacao, lim):
    """Mesmas palavras e limites da tabela de resultado."""
    from .nota import parecer as p
    if nota is None:
        return {"não há": "não há na carta", "só na imagem": "só na imagem"}.get(situacao, "sem nota")
    if situacao == FALTA_CONJUNTO and p(nota, *lim) != "atualizar":
        return FALTA_CONJUNTO
    return p(nota, *lim)


def situacao_geral(reg):
    return FALTA_CONJUNTO if reg["falta_conjunto"] else ""


def o_que_atualizar(reg, lim, qual="atualizar"):
    return [c for c, v in reg["conjuntos"].items() if parecer(v["nota"], v["situacao"], lim) == qual]


def _n(v):
    return None if v is None else round(v, 4)


def feicao(reg, lim):
    e, col, lin = reg["escala"], reg["col"], reg["lin"]
    x0, y0, x1, y1 = limites(e, col, lin)
    p = {"folha_mi": mi(e, col, lin) or None, "folha_inom": inom(e, col, lin), "escala": rotulo(e),
         "escala_denominador": e, "carta": reg["carta"], "data_dos_vetores": reg["data_vetores"] or None,
         "data_da_imagem": reg["data_imagem"] or None, "imagem": reg["imagem"] or None,
         "avaliada_em": reg["avaliada_em"], "nota_geral": _n(reg["nota"]),
         "parecer_geral": parecer(reg["nota"], situacao_geral(reg), lim),
         "conjuntos_a_atualizar": ", ".join(o_que_atualizar(reg, lim)) or None,
         "conjuntos_a_olhar_com_calma": ", ".join(o_que_atualizar(reg, lim, "olhar com calma")) or None,
         "surgiu_e_a_carta_nao_tinha": reg["surgiu"] or None,
         "falta_conjunto_inteiro": reg["falta_conjunto"]}
    for c, v in reg["conjuntos"].items():
        p["nota_" + chave(c)] = _n(v["nota"])
        p["parecer_" + chave(c)] = parecer(v["nota"], v["situacao"], lim)
        p["situacao_" + chave(c)] = v["situacao"]
    p.update(avaliacao_completa=not reg["quadros_sem_resposta"], quadros_sem_resposta=reg["quadros_sem_resposta"],
             revisada_por_operador=reg["revisada"], limite_em_dia=lim[0], limite_atualizar=lim[1],
             versao_do_calculo=reg["versao_calculo"])
    return {"type": "Feature", "properties": p, "geometry": {
        "type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}


def geojson(regs, lim, conjuntos):
    regs = sorted(regs, key=lambda r: (r["escala"], r["lin"], r["col"]))
    por = {rotulo(e): n for e in ESCALAS if (n := sum(r["escala"] == e for r in regs))}
    return {"type": "FeatureCollection", "name": "aderencia_das_cartas",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4674"}},
            "formato": FORMATO, "versao_formato": VERSAO_FORMATO,
            "gerado_em": datetime.datetime.now().isoformat(timespec="minutes"),
            "folhas_avaliadas": por, "conjuntos": conjuntos,
            "como_ler": f"Nota de 0 a 1 por folha e por conjunto de feições: 1 é carta em dia com a imagem, 0 é nada "
                        f"mais coincide. A partir de {_virgula(lim[0])}: em dia. De {_virgula(lim[1])} a {_virgula(lim[0])}: "
                        f"olhar com calma. Abaixo de {_virgula(lim[1])}: atualizar. Os limites são provisórios. Folhas "
                        "que não aparecem aqui não foram avaliadas. A data dos vetores é informativa e não muda a nota.",
            "features": [feicao(r, lim) for r in regs]}


def _virgula(v):
    return f"{v:.2f}".replace(".", ",")


def grava_json(caminho, obj):
    """Grava em arquivo temporário e troca, para uma queda no meio não perder o que já havia."""
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


def grava(resultados, caminho, conjuntos):
    """GeoJSON do lote avaliado. Devolve [(carta, motivo)] das que não têm folha padrão."""
    regs, fora = [], []
    for r in resultados:
        try:
            regs.append(de_resultado(r))
        except (ErroFolha, OSError) as e:
            fora.append((r["nome"], str(e)))
    lim = resultados[0]["limites"]
    grava_json(caminho, geojson(regs, lim, conjuntos))
    return fora


# ------------------------------------------------------------------ leitura

def le(caminho, conjuntos):
    """Registros de um GeoJSON do plugin. Confere tudo: o arquivo pode vir de outra pessoa."""
    try:
        with open(caminho, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise ErroFolha("o arquivo não é um GeoJSON legível") from e
    if not isinstance(d, dict) or d.get("formato") != FORMATO or not isinstance(d.get("features"), list):
        raise ErroFolha("não é o GeoJSON de notas deste plugin (folhas.geojson, ou o compilado que a aba do mapa exporta)")
    if d.get("versao_formato") != VERSAO_FORMATO:
        raise ErroFolha("o arquivo foi gerado por outra versão do plugin, com formato diferente")
    regs = []
    for i, f in enumerate(d["features"], 1):
        try:
            regs.append(_registro(f, conjuntos))
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError) as e:
            raise ErroFolha(f"a folha número {i} do arquivo está com dados inválidos ({e})") from e
    return regs


def _registro(f, conjuntos):
    p = f["properties"]
    e = p["escala_denominador"]
    if e not in LADO:
        raise ValueError("escala desconhecida")
    pts = f["geometry"]["coordinates"][0]
    xs, ys = [float(q[0]) for q in pts], [float(q[1]) for q in pts]
    col, lin = celula(e, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    if inom(e, col, lin) != p["folha_inom"]:
        raise ValueError("o INOM não corresponde à posição")

    def texto(k):
        v = p.get(k)
        return "" if v is None else str(v)[:200]

    def valor(k):
        v = p.get(k)
        if v is None:
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1:
            raise ValueError(f"{k} fora de 0 a 1")
        return float(v)
    conj = {}
    for c in conjuntos:
        conj[c] = {"nota": valor("nota_" + chave(c)), "situacao": texto("situacao_" + chave(c))}
    return {"escala": e, "col": col, "lin": lin, "carta": texto("carta"), "data_vetores": texto("data_dos_vetores"),
            "data_imagem": texto("data_da_imagem"), "imagem": texto("imagem"), "avaliada_em": texto("avaliada_em"),
            "quadros_sem_resposta": int(p.get("quadros_sem_resposta") or 0), "revisada": p.get("revisada_por_operador") is True,
            "versao_calculo": texto("versao_do_calculo"), "surgiu": texto("surgiu_e_a_carta_nao_tinha"),
            "falta_conjunto": p.get("falta_conjunto_inteiro") is True, "nota": valor("nota_geral"), "conjuntos": conj}


# ------------------------------------------------------------------ mapa acumulado

class Acervo:
    """Folhas já postas no mapa, uma por enquadramento e escala, guardadas em um GeoJSON do próprio plugin."""

    def __init__(self, caminho, conjuntos):
        self.caminho, self.conjuntos = caminho, conjuntos
        self.folhas = {}
        if os.path.exists(caminho):
            self.folhas = {self.id(r): r for r in le(caminho, conjuntos)}

    @staticmethod
    def id(r):
        return r["escala"], r["col"], r["lin"]

    def da_escala(self, e):
        return [r for r in self.folhas.values() if r["escala"] == e]

    def importa(self, regs, pergunta):
        """pergunta(atual, nova) devolve True para substituir. Devolve contagens.

        Folha vazia entra direto; igual à que já está não pergunta. Nada é gravado se pergunta lançar exceção.
        """
        novo, n = dict(self.folhas), {"novas": 0, "substituidas": 0, "mantidas": 0, "iguais": 0}
        for r in regs:
            a = novo.get(self.id(r))
            if a == r:
                n["iguais"] += 1
                continue
            if a is None:
                n["novas"] += 1
            elif pergunta(a, r):
                n["substituidas"] += 1
            else:
                n["mantidas"] += 1
                continue
            novo[self.id(r)] = r
        self._troca(novo)
        return n

    def remove(self, ident):
        self._troca({k: v for k, v in self.folhas.items() if k != ident})

    def _troca(self, novo):
        from .classes import LIMITE_ATUALIZAR, LIMITE_NAO_ATUALIZAR
        os.makedirs(os.path.dirname(self.caminho), exist_ok=True)
        grava_json(self.caminho, geojson(novo.values(), (LIMITE_NAO_ATUALIZAR, LIMITE_ATUALIZAR), self.conjuntos))
        self.folhas = novo
