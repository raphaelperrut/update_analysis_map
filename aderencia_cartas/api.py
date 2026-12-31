"""Funções para um agente usar o plugin sem cliques, por exemplo com a ferramenta execute_code do QGIS MCP.

    from aderencia_cartas import api
    api.preparar(["C:/cartas/1644-1.zip"], 50000, "nome da camada de imagem", "C:/saida")
    api.pendentes("C:/saida")
    api.pergunta("C:/saida", "1644-1", "Q01")
    api.responder("C:/saida", "1644-1", "Q01", {...})
    api.calcular("C:/saida")

Tudo fica gravado na pasta de saída, então as chamadas podem ser independentes. Nenhuma função altera a carta.
As funções não devolvem as datas da carta e da imagem, para não influenciar quem responde.
"""
import os

from qgis.core import QgsProject, QgsRasterLayer

from . import classes as K
from . import folhas, ia, leitura, motor, relatorio


def _pastas(saida):
    if not os.path.isdir(saida):
        raise leitura.ErroCarta(f"a pasta de saída não existe: {saida}")
    return [os.path.join(saida, n) for n in sorted(os.listdir(saida))
            if os.path.exists(os.path.join(saida, n, "tarefa.json"))]


def _quadro(saida, carta, nome):
    pasta = motor.pasta_da_carta(saida, carta)
    if not os.path.exists(os.path.join(pasta, "tarefa.json")):
        raise leitura.ErroCarta(f"a carta {carta} ainda não foi preparada nesta pasta")
    t = motor._le(os.path.join(pasta, "tarefa.json"))
    q = next((q for q in t["quadros"] if q["nome"] == nome), None)
    if q is None:
        raise leitura.ErroCarta(f"a carta {carta} não tem o quadro {nome}")
    return pasta, t, q


def _imagem(nome):
    if os.path.exists(nome):
        camada = QgsRasterLayer(nome, os.path.basename(nome))
        if not camada.isValid():
            raise leitura.ErroCarta(f"não consegui abrir a imagem {nome}")
        return camada
    achadas = [c for c in QgsProject.instance().mapLayersByName(nome) if isinstance(c, QgsRasterLayer)]
    if len(achadas) != 1:
        raise leitura.ErroCarta(f"há {len(achadas)} camadas de imagem com o nome {nome} no projeto; preciso de uma só")
    return achadas[0]


def preparar(cartas, escala, imagem, saida, data_vetores="", data_imagem=""):
    """Desenha os quadros. cartas: caminhos; escala: 25000, 50000...; imagem: camada aberta no QGIS ou arquivo.

    As datas são só informação para o relatório.
    """
    if isinstance(cartas, str):
        cartas = [cartas]
    camada = _imagem(imagem)
    os.makedirs(saida, exist_ok=True)
    r = []
    for c in cartas:
        nome = leitura.nome_da_carta(c)
        try:
            t = motor.prepara(c, nome, int(escala), data_vetores, camada, data_imagem, saida)
        except (leitura.ErroCarta, OSError) as e:
            r.append({"carta": nome, "erro": str(e)})
            continue
        faltam = motor.pendentes(motor.pasta_da_carta(saida, nome), t)
        r.append({"carta": nome, "quadros_a_responder": len(faltam), "avisos": t["avisos"]})
    return r


def pendentes(saida):
    """{carta: [quadros sem resposta]}, só das cartas em que falta algo."""
    r = {}
    for p in _pastas(saida):
        t = motor._le(os.path.join(p, "tarefa.json"))
        faltam = [q["nome"] for q in motor.pendentes(p, t)]
        if faltam:
            r[t["nome"]] = faltam
    return r


def pergunta(saida, carta, quadro):
    """Regras, texto e caminhos das imagens de um quadro, iguais aos que vão para a API."""
    pasta, t, q = _quadro(saida, carta, quadro)
    regras, texto, imagens = ia.pergunta(q, t["escala"])
    return {"regras": regras, "pergunta": texto, "imagens": [os.path.join(pasta, "quadros", i) for i in imagens]}


def responder(saida, carta, quadro, resposta):
    """Confere e grava a resposta. Resposta fora do formato não é gravada e volta com o motivo."""
    pasta, _, q = _quadro(saida, carta, quadro)
    try:
        r = ia.valida(q, resposta)
        faltam = [p["etiqueta"] for p in q["pedacos"] if p["etiqueta"] not in r["feicoes"]]
        if faltam:
            return {"gravada": False, "motivo": "faltam as etiquetas " + ", ".join(faltam)}
        motor.guarda_resposta(pasta, q, resposta)
    except ia.RespostaInvalida as e:
        return {"gravada": False, "motivo": str(e)}
    return {"gravada": True, "avisos": r["avisos"]}


def calcular(saida, em_dia=K.LIMITE_NAO_ATUALIZAR, atualizar=K.LIMITE_ATUALIZAR, corrigidas=False):
    """Calcula as notas e grava relatorio.html, ranking.csv e folhas.geojson, que a aba do mapa importa. Devolve o ranking.

    A carta que o operador já revisou e recalculou mantém as correções dele. Com corrigidas=True, a nota de todas sai
    das marcas que estão em marcas.gpkg, com o que foi editado no mapa.
    """
    lim = (em_dia, atualizar)
    rs = [motor.recalcula(p, lim) if motor.tem_revisao(p, corrigidas) else motor.calcula(p, lim) for p in _pastas(saida)]
    rs = [r for r in rs if any(v["V"] + v["X"] for v in r["componentes"].values())]
    if not rs:
        raise leitura.ErroCarta("ainda não há respostas para calcular")
    relatorio.grava_html(rs, os.path.join(saida, "relatorio.html"))
    relatorio.grava_csv(rs, os.path.join(saida, "ranking.csv"))
    fora = dict(folhas.grava(rs, os.path.join(saida, "folhas.geojson"), K.CONJUNTOS))
    return [{"carta": r["nome"], "nota": r["nota"], "falta_conjunto_inteiro": r["falta_conjunto"], "o_que_fazer": relatorio.frase(r),
             "conjuntos": {c: v["nota"] for c, v in r["conjuntos"].items()}, "faltam": r["faltam"],
             "avisos": r["avisos"] + ([f"não vai para o mapa: {fora[r['nome']]}"] if r["nome"] in fora else [])}
            for r in relatorio.ordena(rs)]
