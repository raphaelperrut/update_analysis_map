"""O que se pergunta à IA, a conferência do que ela responde e a chamada à API da Anthropic.

A IA só marca opções fechadas e contorna o que falta na carta. Quem calcula a nota é nota.py.
Há dois caminhos: a API (chave do usuário) ou um agente já conectado ao computador (Claude, Codex ou
outro que leia imagens), que lê a pasta de tarefas e grava as respostas em arquivos.
"""
import base64
import json
import os

from . import classes as K
from .nota import MARCAS

URL = "https://api.anthropic.com/v1/messages"
VERSAO_API = "2026-10-21"
MODELOS = ["claude-opus-5-6", "claude-sonnet-5-6"]
TIPOS_NOVOS = {
    "via": ("linha",), "ferrovia": ("linha",), "drenagem": ("linha",),
    "malha_de_ruas": ("area",), "massa_dagua": ("area",), "area_edificada": ("area",),
    "vegetacao": ("area",), "edificacao": ("ponto",),
}
TIPOS_VEGETACAO = ["floresta", "reflorestamento", "mangue", "brejo ou pântano", "restinga", "cerrado",
                   "caatinga", "campo", "cultivo", "terreno exposto", "não se aplica"]

REGRAS = """Você confere se uma carta topográfica ainda bate com uma imagem atual. É uma triagem: \
olhe o conjunto, não procure erros de desenho. Você não calcula nota; só responde o que vê.

Em cada quadro há duas imagens do mesmo lugar, do mesmo tamanho:
1. só a imagem;
2. a mesma imagem com os vetores da carta por cima e uma etiqueta em cada um.
O retângulo branco tracejado é o quadro. O que está fora dele é só contexto: não responda sobre isso.

PARTE 1 - para cada etiqueta da lista, escolha uma marca:
- confere: a feição existe na imagem, no mesmo lugar e com o mesmo tipo. Aceite diferença de traçado até a \
tolerância informada, contornos simplificados e falhas pequenas.
- mudou_em_parte: só uma parte ainda confere. Informe em parte_que_confere quanto confere: 25, 50 ou 75.
- mudou_de_tipo: o contorno ainda faz sentido, mas virou outra coisa, como floresta que virou campo, ou \
cultivo que virou área construída.
- nao_existe: não há nada na imagem que corresponda, ou está longe do lugar.
- nao_da_para_ver: nuvem, sombra, mata fechada, falta de imagem ou resolução insuficiente impedem dizer.
Use confere com parte_que_confere 100, e as outras marcas, menos mudou_em_parte, com 0.

Como julgar cada conjunto:
- V (estrada) e F (ferrovia): siga a linha inteira na imagem 1. Tem de haver uma via no lugar dela.
- R1 (malha de ruas): julgue a malha toda junta. Quanto das ruas da carta ainda existe?
- D (drenagem): vale o canal, o fundo de vale ou a faixa de mata ciliar no lugar da linha. Se a mata ou a \
resolução escondem o curso, use nao_da_para_ver. Curso sob mata não é curso que sumiu.
- M (massa d'água): nível mais alto ou mais baixo da mesma represa não é mudança, a não ser que a área mude \
de forma clara.
- U (área edificada): continua ocupada por construções?
- C (cobertura do solo): compare o tipo informado com o que se vê. Tipos parecidos que a imagem não separa, \
como cerrado e floresta rala, ou campo e pasto, contam como confere. Solo preparado, colhido ou em pousio \
continua sendo cultivo. Campo seco ou com solo aparente continua sendo campo.
Na dúvida entre confere e uma mudança que você não consegue apontar na imagem, use confere.

PARTE 2 - novas: o que se vê na imagem 1, dentro do quadro, e falta na carta. Só o que for claro e grande:
- via, ferrovia, drenagem: trace a linha com poucos pontos. Mínimo de {min_linha} pixels. Via só se for \
estrada ou avenida bem visível, não acesso a uma casa.
- malha_de_ruas: contorne o loteamento ou bairro cujas ruas não estão na carta.
- area_edificada: contorne o que foi ocupado por construções e não está em nenhuma área U.
- massa_dagua: contorne represa, lago ou canal largo que falta.
- vegetacao: contorne mancha de cobertura que falta, só onde não há nenhuma etiqueta C, e informe o tipo.
- edificacao: um ponto em cada construção grande e isolada, com pelo menos {min_predio} pixels de lado, fora de \
áreas edificadas, que não esteja na carta.
Um bairro novo pede area_edificada e malha_de_ruas. Áreas: mínimo de cerca de {min_area} x {min_area} pixels. \
Se nada novo aparece, devolva a lista vazia. Não invente para preencher.
As coordenadas são pixels da imagem, com origem no canto superior esquerdo: [x, y].

PARTE 3 - deslocamento: se todos os vetores aparecem deslocados para o mesmo lado em relação à imagem, informe \
quanto, em pixels, é preciso mover os vetores (dx para a direita, dy para baixo). Se não, use 0 e 0.

Em observacao, escreva em português, em poucas palavras, o que você viu; deixe vazio quando confere."""

REGRAS_EDIF = """Você confere se as edificações de uma carta topográfica ainda existem em uma imagem \
atual. A imagem é um mosaico de recortes. Cada recorte está centrado em uma edificação da carta, com um \
círculo amarelo em volta do lugar dela, e o contorno quando a carta o tem.

Para cada etiqueta, escolha uma marca:
- confere: há uma construção dentro do círculo ou encostada nele. Não julgue o uso: basta existir.
- nao_existe: o lugar está livre de construções e isso se vê com clareza.
- nao_da_para_ver: árvore, sombra, nuvem, falta de imagem ou resolução insuficiente impedem dizer.
Use parte_que_confere 100 em confere e 0 nas outras. Não use mudou_em_parte nem mudou_de_tipo. Deixe novas \
vazia e o deslocamento em 0 e 0. Em observacao, escreva poucas palavras, só quando não confere."""


def esquema():
    return {
        "type": "object", "additionalProperties": False, "required": ["feicoes", "novas", "deslocamento"],
        "properties": {
            "feicoes": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["etiqueta", "marca", "parte_que_confere", "observacao"],
                "properties": {
                    "etiqueta": {"type": "string"},
                    "marca": {"type": "string", "enum": list(MARCAS)},
                    "parte_que_confere": {"type": "integer", "enum": [0, 25, 50, 75, 100]},
                    "observacao": {"type": "string"}}}},
            "novas": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["conjunto", "tipo_vegetacao", "pontos", "observacao"],
                "properties": {
                    "conjunto": {"type": "string", "enum": list(TIPOS_NOVOS)},
                    "tipo_vegetacao": {"type": "string", "enum": TIPOS_VEGETACAO},
                    "pontos": {"type": "array", "items": {"type": "array", "items": {"type": "integer"}}},
                    "observacao": {"type": "string"}}}},
            "deslocamento": {
                "type": "object", "additionalProperties": False, "required": ["dx", "dy"],
                "properties": {"dx": {"type": "integer"}, "dy": {"type": "integer"}}}}}


def _tamanho(p):
    if p["comp"] == "edificacao":
        return ""
    if K.COMPONENTES[p["comp"]][1] == "linha":
        return f"{p['medida'] / 1000:.1f} km"
    return f"{p['medida'] / 1e4:.1f} ha"


def pergunta(q, escala):
    """Devolve (regras, texto do quadro, arquivos de imagem)."""
    lista = [p for p in q["pedacos"] if not p.get("sem_imagem")]
    if q["tipo"] == "edificacoes":
        linhas = [p["etiqueta"] for p in lista]
        return REGRAS_EDIF, "Etiquetas: " + ", ".join(linhas), [q["nome"] + "_recortes.jpg"]
    mm = escala / 1000.0 / q["res"]
    regras = REGRAS.format(min_linha=round(10 * mm), min_area=round(5 * mm), min_predio=max(4, round(mm)))
    texto = [f"Quadro {q['nome']}. Escala da carta 1:{escala}. Cada pixel vale {q['res']:.1f} m.",
             f"Tolerância: {round(mm)} pixels para vias, ferrovia e contornos; {round(2 * mm)} para drenagem.",
             "Etiquetas (nome, tipo na carta, tamanho dentro do quadro):"]
    texto += [f"- {p['etiqueta']}: {p['tipo']}, {_tamanho(p)}" for p in lista] or ["- nenhuma"]
    if not q["tem_vegetacao"]:
        texto.append("Esta carta não traz vegetação: não aponte vegetação nova.")
    return regras, "\n".join(texto), [q["nome"] + "_imagem.jpg", q["nome"] + "_vetores.jpg"]


class RespostaInvalida(Exception):
    pass


def valida(q, r):
    """Confere a resposta. Etiqueta que não veio fica sem conferência; valor fora da lista derruba a resposta."""
    if not isinstance(r, dict) or not isinstance(r.get("feicoes"), list):
        raise RespostaInvalida("falta a lista de feições")
    validas = {p["etiqueta"] for p in q["pedacos"]}
    feicoes, avisos = {}, []
    for f in r["feicoes"]:
        try:
            e, m, parte = str(f["etiqueta"]).strip(), f["marca"], int(f["parte_que_confere"])
        except (KeyError, TypeError, ValueError) as err:
            raise RespostaInvalida(f"feição incompleta: {f}") from err
        if m not in MARCAS:
            raise RespostaInvalida(f"marca desconhecida: {m}")
        if e not in validas:
            avisos.append(f"etiqueta {e} não existe no quadro {q['nome']}")
            continue
        if e in feicoes:
            avisos.append(f"etiqueta {e} repetida no quadro {q['nome']}; valeu a primeira")
            continue
        if m == "mudou_em_parte" and parte not in (25, 50, 75):
            parte = min((25, 50, 75), key=lambda v: abs(v - parte))
        feicoes[e] = {"marca": m, "parte": {"confere": 100, "mudou_em_parte": parte}.get(m, 0),
                      "observacao": str(f.get("observacao", ""))[:300]}
    novas = []
    for v in r.get("novas") or []:
        try:
            pts = [(float(a[0]), float(a[1])) for a in v["pontos"]]
            c = v["conjunto"]
        except (KeyError, TypeError, ValueError, IndexError) as err:
            raise RespostaInvalida(f"feição nova incompleta: {v}") from err
        if c not in TIPOS_NOVOS:
            raise RespostaInvalida(f"conjunto desconhecido: {c}")
        minimo = {"linha": 2, "area": 3, "ponto": 1}[TIPOS_NOVOS[c][0]]
        if len(pts) < minimo:
            avisos.append(f"feição nova de {c} com pontos de menos no quadro {q['nome']}")
            continue
        novas.append({"conjunto": c, "tipo_vegetacao": v.get("tipo_vegetacao", ""), "pontos": pts,
                      "observacao": str(v.get("observacao", ""))[:300]})
    d = r.get("deslocamento") or {}
    faltou = [p["etiqueta"] for p in q["pedacos"] if p["etiqueta"] not in feicoes and not p.get("sem_imagem")]
    if faltou:
        avisos.append(f"sem resposta no quadro {q['nome']}: {', '.join(faltou)}")
    return {"feicoes": feicoes, "novas": novas, "dx": int(d.get("dx") or 0), "dy": int(d.get("dy") or 0),
            "avisos": avisos}


# ------------------------------------------------------------------ caminho 1: API

def corpo_da_chamada(q, escala, pasta, modelo):
    regras, texto, imagens = pergunta(q, escala)
    conteudo = []
    for i, arq in enumerate(imagens, 1):
        with open(os.path.join(pasta, arq), "rb") as fh:
            dados = base64.b64encode(fh.read()).decode("ascii")
        conteudo += [{"type": "text", "text": f"Imagem {i}:"},
                     {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": dados}}]
    conteudo.append({"type": "text", "text": texto})
    return {"model": modelo, "max_tokens": 16000, "system": regras,
            "output_config": {"effort": "medium", "format": {"type": "json_schema", "schema": esquema()}},
            "fallbacks": "default",
            "messages": [{"role": "user", "content": conteudo}]}


def cabecalhos(chave):
    return {"Content-Type": "application/json", "x-api-key": chave, "anthropic-version": VERSAO_API,
            "anthropic-beta": "server-side-fallback-2026-07-01"}


def le_resposta_api(codigo, corpo):
    """Devolve (objeto JSON da resposta, uso). Lança RespostaInvalida com texto claro."""
    try:
        j = json.loads(corpo)
    except ValueError as e:
        raise RespostaInvalida(f"o serviço respondeu {codigo or 'sem código'} e não mandou JSON") from e
    if codigo != 200:
        raise RespostaInvalida(f"erro {codigo}: {j.get('error', {}).get('message', 'sem detalhe')}")
    motivo = j.get("stop_reason")
    if motivo != "end_turn":
        raise RespostaInvalida({"refusal": "a IA recusou o pedido", "max_tokens": "a resposta foi cortada",
                                "schema_enforcement_failed": "a resposta saiu fora do formato"}.get(
                                    motivo, f"parada inesperada: {motivo}"))
    txt = "".join(b["text"] for b in j["content"] if b.get("type") == "text")
    try:
        return json.loads(txt), j.get("usage", {})
    except ValueError as e:
        raise RespostaInvalida("a resposta não é JSON") from e


# ------------------------------------------------------------------ caminho 2: agente conectado

def instrucoes_agente(escala, pendentes):
    """Texto do arquivo que o agente conectado lê."""
    ex = {"feicoes": [{"etiqueta": "V1", "marca": "confere", "parte_que_confere": 100, "observacao": ""}],
          "novas": [{"conjunto": "area_edificada", "tipo_vegetacao": "não se aplica",
                     "pontos": [[100, 100], [300, 110], [290, 280], [110, 270]],
                     "observacao": "loteamento novo"}],
          "deslocamento": {"dx": 0, "dy": 0}}
    partes = ["# Conferência da carta com a imagem", "",
              "Para cada quadro abaixo, abra as imagens da pasta `quadros`, responda pelas regras e grave a "
              "resposta em `respostas/NOME.json`, no formato do exemplo. Olhe só as imagens: não consulte os "
              "vetores, a internet nem respostas de outros quadros. Quando terminar, volte ao plugin e use "
              "**Calcular notas**.", "", "```json", json.dumps(ex, ensure_ascii=False, indent=1), "```", ""]
    vistas = []
    for q in pendentes:
        regras, texto, imagens = pergunta(q, escala)
        if regras not in vistas:
            vistas.append(regras)
            partes += ["## Regras" + (" dos recortes de edificação" if q["tipo"] == "edificacoes" else
                                      " dos quadros"), "", regras, ""]
    partes += ["## Quadros a responder", ""]
    for q in pendentes:
        _, texto, imagens = pergunta(q, escala)
        partes += [f"### {q['nome']}", "Imagens: " + ", ".join(f"`quadros/{i}`" for i in imagens),
                   f"Resposta: `respostas/{q['nome']}.json`", "", texto, ""]
    return "\n".join(partes)
