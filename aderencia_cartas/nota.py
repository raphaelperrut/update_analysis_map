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
ORDEM = ["não há", "não avaliável", "só na imagem", "avaliado"]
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
         "conferido": min(1.0, (v + x) / total) if total else 0.0}
    if total <= 0:
        # sem nada na carta para comparar não há aderência a medir: avisa o que surgiu e não dá nota
        r["situacao"] = "só na imagem" if novo > 0 else "não há"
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
    nota = float(f"{nota:.2f}")  # o parecer segue o número que aparece na tela
    if nota >= nao_atualizar:
        return "em dia"
    if nota < atualizar:
        return "atualizar"
    return "olhar com calma"


def surgiu(componentes, escala, formas, grande):
    """O que a imagem mostra e a carta não tem: [{componente, medida, grande}], do que mais pesa para o que menos pesa.

    formas: {componente: linha, area ou ponto}. grande: {componente: tamanho em mm, mm² ou quantidade}.
    """
    mm = escala / 1000.0
    lista = []
    for c, r in componentes.items():
        if r["situacao"] == "só na imagem":
            vezes = r["N"] / {"linha": mm, "area": mm * mm}.get(formas[c], 1.0) / grande[c]
            lista.append((vezes, {"componente": c, "medida": r["N"], "grande": vezes >= 1}))
    return [x for _, x in sorted(lista, key=lambda t: -t[0])]


def resume_carta(componentes, conjuntos_de, nao_atualizar, atualizar):
    """componentes: {componente: resultado}. conjuntos_de: {componente: conjunto}.

    A nota do conjunto é a menor entre as dos seus componentes (vias: estradas e ruas; hidrografia:
    drenagem e massa d'água).
    Componente que a carta não tem e a imagem mostra fica sem nota, em so_na_imagem.
    A nota da carta é a média simples das notas dos conjuntos avaliados.
    """
    conj = {}
    for comp, r in componentes.items():
        c = conj.setdefault(conjuntos_de[comp], {"nota": None, "componente": None, "situacao": r["situacao"],
                                               "so_na_imagem": []})
        if r["situacao"] == "só na imagem":
            c["so_na_imagem"].append(comp)
        if r["nota"] is not None and (c["nota"] is None or r["nota"] < c["nota"]):
            c.update(nota=r["nota"], componente=comp, situacao=r["situacao"])
        elif c["nota"] is None and ORDEM.index(r["situacao"]) > ORDEM.index(c["situacao"]):
            c["situacao"] = r["situacao"]
    for c in conj.values():
        c["parecer"] = c["situacao"] if c["nota"] is None else parecer(c["nota"], nao_atualizar, atualizar)
    notas = [c["nota"] for c in conj.values() if c["nota"] is not None]
    return {"conjuntos": conj, "nota": sum(notas) / len(notas) if notas else None}
