"""O que o plugin confere em cada modelagem e os parâmetros fixos da triagem.

Reconhece os nomes de tabela da EDGV 2.1.3, da EDGV 3.0, da EDGV 3.0 Topo e da EDGV 3.0 Orto.
Fonte dos nomes: arquivos de modelo publicados pela DSG (github.com/dsgoficial/modelagens).
"""
import re
import unicodedata

# componente -> (conjunto, forma de medir). O conjunto segue as subfases da extração.
COMPONENTES = {
    "via": ("Vias de deslocamento", "linha"),
    "arruamento": ("Vias de deslocamento", "linha"),
    "ferrovia": ("Ferrovia", "linha"),
    "drenagem": ("Hidrografia", "linha"),
    "massa_dagua": ("Hidrografia", "area"),
    "area_edificada": ("Área edificada", "area"),
    "edificacao": ("Edificação", "ponto"),
    "vegetacao": ("Vegetação", "area"),
}
CONJUNTOS = list(dict.fromkeys(c for c, _ in COMPONENTES.values()))
NOME_COMPONENTE = {
    "via": "estradas",
    "arruamento": "ruas",
    "ferrovia": "ferrovia",
    "drenagem": "drenagem",
    "massa_dagua": "massa d'água",
    "area_edificada": "área edificada",
    "edificacao": "edificação",
    "vegetacao": "vegetação",
}
LETRA = {
    "via": "V",
    "arruamento": "R",
    "ferrovia": "F",
    "drenagem": "D",
    "massa_dagua": "M",
    "area_edificada": "U",
    "vegetacao": "C",
    "edificacao": "B",
}
COR = {
    "via": "#ffe600",
    "arruamento": "#ffb000",
    "ferrovia": "#ff3df2",
    "drenagem": "#00b7ff",
    "massa_dagua": "#00f0ff",
    "area_edificada": "#ff5a36",
    "edificacao": "#ffffff",
    "vegetacao": "#7dff5a",
}

# ---- regra fixa do que é "principal", em milímetros na carta (1 mm = 25 m em 1:25.000) ----
MIN_MM = {
    "via": 40.0,  # estradas e rodovias, continuidade inteira na folha
    "ferrovia": 10.0,  # mínimo da ET-ADGV
    "drenagem": 80.0,  # ou 10 mm, se o curso tiver nome
    "massa_dagua": 16.0,  # mm²
    "area_edificada": 25.0,  # mm², mínimo da ET-ADGV
    "vegetacao": 40.0,  # mm²
}
MIN_DRENAGEM_COM_NOME_MM = 10.0
MIN_MALHA_MM = 40.0  # malha de ruas somada na folha
MIN_PEDACO_MM = 6.0  # pedaço menor que isto, dentro de um quadro, não recebe etiqueta
MAX_POR_QUADRO = {
    "via": 10,
    "ferrovia": 4,
    "drenagem": 8,
    "massa_dagua": 6,
    "area_edificada": 6,
    "vegetacao": 10,
}
MAX_EDIFICACOES = 96  # por carta

# ---- o que falta na carta ----
CELULAS = 6  # o quadro é dividido em 6 x 6 células, de A1 a F6
FRACOES_CELULA = (10, 25, 50, 75, 100)  # parte da célula ocupada pelo que falta
RAIO_CASA_MM = 2.0  # terreno em volta de cada edificação da carta que já conta como ocupação representada
MAX_VAOS = 10  # vãos sem cobertura do solo perguntados por quadro
MAX_VAO_NA_FOLHA = 0.5  # acima disto a carta não fecha o terreno com vegetação, e os vãos não são falta

# ---- quadros ----
MARGEM = 0.06  # faixa de contexto em volta do quadro
PIXELS = 1512  # lado da imagem: cabe sem redução nos modelos atuais (54 x 54 blocos de 28 px)
LADO_QUADRO_MM = 145.0  # tamanho-alvo do quadro; dá 4 x 4 em uma folha padrão
LADO_QUADRO_MENOR_MM = 72.5  # em escalas menores que 1:50.000; dá 8 x 8, para a estrada de terra aparecer
RESOLUCAO_BOA = 6.0  # metros por pixel; acima disso o relatório avisa
MOSAICO = 4  # 4 x 4 recortes de edificação por imagem
LADO_RECORTE_MM = 6.0  # 150 m em 1:25.000
MAX_RECORTES_RUA = 48  # por carta, a distâncias iguais ao longo das ruas
LADO_RECORTE_RUA_MM = 10.0  # 250 m em 1:25.000

# ---- parecer: valores iniciais, a calibrar com cartas da DSG ----
LIMITE_NAO_ATUALIZAR = 0.90
LIMITE_ATUALIZAR = 0.75

# ---- conjunto que a carta não tem e a imagem mostra ----
# a partir deste tamanho (mm, mm² ou quantidade) a carta sobe no ranking, mesmo com nota alta
SURGIU_GRANDE = {
    "via": 100.0,
    "arruamento": 100.0,
    "ferrovia": 100.0,
    "drenagem": 100.0,
    "massa_dagua": 160.0,
    "area_edificada": 250.0,
    "edificacao": 10.0,
    "vegetacao": 400.0,
}

NAO_DEFINIDO = {None, "", " ", "NULL", "Desconhecido", "Desconhecida"}


def sem_acento(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower().strip()


_VEG_CLASSE = {
    "floresta": "floresta",
    "reflorestamento": "reflorestamento",
    "mangue": "mangue",
    "brejo_pantano": "brejo ou pântano",
    "veg_restinga": "restinga",
    "campinarana": "campinarana",
    "cerrado": "cerrado",
    "cerrado_cerradao": "cerrado",
    "caatinga": "caatinga",
    "campo": "campo",
    "macega_chavascal": "macega ou chavascal",
    "estepe": "estepe",
    "veg_area_contato": "vegetação de contato",
    "veg_cultivada": "cultivo",
    "terreno_exposto": "terreno exposto",
    "vegetacao": "vegetação",
}
_VEG_CODIGO = {
    2: "mangue",
    3: "brejo ou pântano",
    4: "restinga",
    5: "campinarana",
    6: "floresta",
    7: "cerrado",
    8: "caatinga",
    9: "campo",
    10: "terreno exposto",
}
# superclasse da EDGV 3.0 -> classes que repetem as mesmas feições
SUPERCLASSE = {
    "rod_via_deslocamento": ("rod_trecho_rodoviario", "cbge_trecho_arruamento"),
    "veg_vegetacao": ("veg_floresta", "veg_campo", "veg_veg_cultivada", "veg_mangue",
                      "veg_cerrado", "veg_caatinga", "veg_brejo_pantano", "veg_veg_restinga"),
    "veg_veg_natural": ("veg_floresta", "veg_campo", "veg_mangue", "veg_cerrado",
                        "veg_caatinga", "veg_brejo_pantano", "veg_veg_restinga"),
}


def nome_tabela(nome):
    """'edgv.TRA_Trecho_Rodoviario_L' -> ('tra_trecho_rodoviario', 'l')."""
    n = sem_acento(nome).split(".")[-1]
    m = re.match(r"^(.*)_([alp])$", n)
    return (m.group(1), m.group(2)) if m else (n, "")


def componente(tabela):
    """Diz a que componente uma tabela pertence; None se não é conferida em imagem."""
    n = tabela
    curto = n.split("_", 1)[1] if "_" in n else n
    if curto in ("trecho_rodoviario", "via_deslocamento", "arruamento", "trecho_arruamento",
                 "caminho_carrocavel"):
        return "via"
    if curto in ("trecho_ferroviario", "ferrovia"):
        return "ferrovia"
    if curto in ("trecho_drenagem", "canal"):
        return "drenagem"
    if curto in ("massa_dagua", "trecho_massa_dagua"):
        return "massa_dagua"
    if curto in ("area_edificada", "area_densamente_edificada"):
        return "area_edificada"
    if curto.startswith("edif_") or curto in ("edificacao", "deposito", "deposito_geral",
                                              "posto_fiscal", "posto_combustivel", "posto_pol_rod",
                                              "posto_policia_militar", "posto_policia_rod_federal"):
        return "edificacao"
    if curto in _VEG_CLASSE and (n.startswith(("veg_", "cobter_")) or curto == "terreno_exposto"):
        return "vegetacao"
    return None


def modelagem(tabelas):
    t = set(tabelas)
    if any(n.startswith(("cobter_", "infra_", "elemnat_", "constr_")) for n in t):
        return "EDGV 3.0 Topo" if any(n.startswith("cobter_vegetacao") or n == "constr_edificacao"
                                       or n == "cobter_area_edificada" for n in t) else "EDGV 3.0 Topo ou Orto"
    if t & {"rod_trecho_rodoviario", "rod_via_deslocamento", "fer_trecho_ferroviario",
            "lml_area_densamente_edificada", "edf_edificacao", "cbge_trecho_arruamento"}:
        return "EDGV 3.0"
    if t & {"tra_trecho_rodoviario", "tra_arruamento", "tra_trecho_ferroviario",
            "loc_area_edificada", "loc_edificacao", "hid_trecho_massa_dagua"}:
        return "EDGV 2.1.3"
    return "não identificada"


def _codigo(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


_VEG_TEXTO = {sem_acento(t): t for t in (*_VEG_CLASSE.values(), *_VEG_CODIGO.values())}
_VEG_TEXTO.update({"cerradao": "cerrado", "campo cerrado": "cerrado", "restinga": "restinga",
                   "vegetacao cultivada": "cultivo", "cultura": "cultivo", "lavoura": "cultivo"})


def interpreta(tabela, atributos):
    """Lê os atributos de uma feição. Devolve None se ela não entra na conferência."""
    comp = componente(tabela)
    a = {sem_acento(k): v for k, v in atributos.items()}
    curto = tabela.split("_", 1)[1] if "_" in tabela else tabela
    r = {"componente": comp, "tipo": "", "malha": False, "generica": False}
    nome = a.get("nome")
    r["nome"] = "" if nome is None or str(nome).strip() in NAO_DEFINIDO else str(nome).strip()
    # os arquivos shapefile da EDGV 3.0 abreviam o nome dos atributos
    posicao = sem_acento(a.get("posicao_relativa", a.get("posicaorelativa", a.get("posicrel", ""))))
    if posicao in ("6", "5", "subterraneo", "subterranea", "submerso"):
        return None  # não aparece na imagem
    if comp == "via":
        cod = _codigo(a.get("tipo"))
        if tabela == "infra_via_deslocamento":
            if cod == 6 or sem_acento(a.get("tipo", "")).startswith("trilha"):
                return None
            r["malha"] = cod == 5 or sem_acento(a.get("tipo", "")).startswith("arruamento")
            r["tipo"] = {2: "estrada ou rodovia", 3: "caminho carroçável",
                         4: "autoestrada"}.get(cod, "arruamento" if r["malha"] else "via")
        else:
            r["malha"] = "arruamento" in curto
            trecho = sem_acento(a.get("tipotrechorod", a.get("tipotrecho", "")))
            if trecho.startswith("trilha"):
                return None
            carrocavel = curto == "caminho_carrocavel" or trecho.startswith("caminho")
            r["tipo"] = "arruamento" if r["malha"] else (
                "caminho carroçável" if carrocavel else "estrada ou rodovia")
    elif comp == "ferrovia":
        r["tipo"] = "ferrovia"
    elif comp == "drenagem":
        enc = sem_acento(a.get("encoberto", ""))
        if enc == "sim" or (tabela.startswith("elemnat_") and _codigo(a.get("tipo")) == 4):
            return None
        r["tipo"] = "rio ou canal"
    elif comp == "massa_dagua":
        t = a.get("tipo", a.get("tipomassadagua", a.get("tipotrechomassa", a.get("tipomassa", ""))))
        if tabela.startswith("cobter_"):
            if _codigo(t) in (3, 4, 5):
                return None
        elif sem_acento(t).startswith(("oceano", "baia", "enseada")):
            return None  # o mar ocuparia quase toda a conta
        r["tipo"] = "corpo d'água"
    elif comp == "area_edificada":
        r["tipo"] = "área edificada"
    elif comp == "vegetacao":
        if tabela == "cobter_vegetacao":
            cod = _codigo(a.get("tipo"))
            if cod == 1296:
                r["tipo"] = "reflorestamento"
            elif cod is None:
                # só tipos conhecidos: este texto vai para a pergunta feita à IA
                r["tipo"] = _VEG_TEXTO.get(sem_acento(a.get("tipo", "")), "vegetação")
            else:
                r["tipo"] = "cultivo" if 100 <= cod < 200 else _VEG_CODIGO.get(cod // 100, "vegetação")
        else:
            r["tipo"] = _VEG_CLASSE[curto]
    elif comp == "edificacao":
        r["generica"] = curto in ("edificacao", "edif_habitacional", "edif_residencial") and (
            tabela != "constr_edificacao" or _codigo(a.get("tipo")) in (0, None))
        r["tipo"] = "edificação genérica" if r["generica"] else (
            "depósito" if curto.startswith("deposito") else "edificação identificada")
    return r
