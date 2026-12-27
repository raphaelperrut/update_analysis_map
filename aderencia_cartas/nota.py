"""Cálculo da nota. Só aritmética: não depende do QGIS nem da IA.

Para cada componente (estradas, ruas, ferrovia, drenagem, massa d'água, área edificada, edificação, vegetação):

    T  tamanho das feições principais na carta (m, m² ou quantidade)
    V  parte de T que a IA conferiu e conseguiu ver
    X  parte de T que a IA conferiu e não conseguiu ver (nuvem, sombra, mata)
    C  soma de tamanho x fração que confere, em V
    N  tamanho do que é novo na imagem e falta na carta

    p  = C / V                       proporção que confere
    T' = T x V / (V + X)             tamanho da carta que dá para avaliar
    nota = p x T' / (T' + N)         de 0 a 1

Quando tudo foi conferido e visto, a nota é C / (T + N): o que coincide dividido por tudo o que existe
na carta ou na imagem. É o índice de Jaccard, a mesma interseção sobre união (IoU) usada para áreas.
1 = carta em dia; 0 = nada mais coincide.
"""
FRACAO = {"confere": 1.0, "mudou_de_tipo": 0.0, "nao_existe": 0.0}
MARCAS = ("confere", "mudou_em_parte", "mudou_de_tipo", "nao_existe", "nao_da_para_ver")


def fracao(marca, parte):
    """Fração do pedaço que confere; None se não deu para ver."""
    if marca == "nao_da_para_ver":
        return None
    if marca == "mudou_em_parte":
        return min(max(float(parte), 0.0), 100.0) / 100.0
    return FRACAO[marca]


def nota_componente(total, conferidas, novo):
    """conferidas: lista de (tamanho, marca, parte)."""
    v = x = c = 0.0
    for tam, marca, parte in conferidas:
        f = fracao(marca, parte)
        if f is None:
            x += tam
        else:
            v += tam
            c += tam * f
    r = {"T": total, "V": v, "X": x, "C": c, "N": novo, "p": None, "nota": None, "situacao": "",
         "conferido": (v + x) / total if total else 0.0}
    if total <= 0:
        r["situacao"] = "só na imagem" if novo > 0 else "não há"
        r["nota"] = 0.0 if novo > 0 else None
        return r
    if v <= 0:
        r["situacao"] = "não avaliável"
        return r
    p = c / v
    t = total * v / (v + x)
    r["p"], r["nota"], r["situacao"] = p, p * t / (t + novo), "avaliado"
    return r


def parecer(nota, nao_atualizar, atualizar):
    if nota is None:
        return "não avaliável"
    if nota >= nao_atualizar:
        return "em dia"
    if nota < atualizar:
        return "atualizar"
    return "olhar com calma"


def resume_carta(componentes, conjuntos_de, nao_atualizar, atualizar):
    """componentes: {componente: resultado}. conjuntos_de: {componente: conjunto}.

    A nota do conjunto é a menor entre as dos seus componentes (vias: estradas e ruas; hidrografia:
    drenagem e massa d'água).
    A nota da carta é a média simples das notas dos conjuntos avaliados.
    """
    conj = {}
    for comp, r in componentes.items():
        c = conj.setdefault(conjuntos_de[comp], {"nota": None, "componente": None, "situacao": r["situacao"]})
        if r["nota"] is not None and (c["nota"] is None or r["nota"] < c["nota"]):
            c.update(nota=r["nota"], componente=comp, situacao=r["situacao"])
        elif c["nota"] is None and r["situacao"] == "não avaliável":
            c["situacao"] = "não avaliável"
    for c in conj.values():
        c["parecer"] = parecer(c["nota"], nao_atualizar, atualizar) if c["situacao"] != "não há" else "não há"
    notas = [c["nota"] for c in conj.values() if c["nota"] is not None]
    return {"conjuntos": conj, "nota": sum(notas) / len(notas) if notas else None}
