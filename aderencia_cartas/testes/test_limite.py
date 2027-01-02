"""python3 -m unittest, na pasta testes. Confere o arquivo do limite, sem o QGIS."""
import json
import os
import unittest

ARQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados", "limite_brasil.json")


def linha():
    with open(ARQ, encoding="utf-8") as f:
        d = json.load(f)["terra"]
    x = y = 0
    pts = []
    for i in range(0, len(d), 2):
        x, y = x + d[i], y + d[i + 1]
        pts.append((x / 1e5, y / 1e5))
    return pts + [(-48.0, 8.6), (-20.0, 8.6), (-20.0, -37.64), (-47.4, -37.64)]


def dentro(p, x, y):
    r = False
    for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            r = not r
    return r


class Limite(unittest.TestCase):
    def test_cidades_dos_dois_lados(self):
        p = linha()
        for nome, x, y, certo in (("Brasília", -47.9, -15.8, True), ("Tabatinga", -69.93, -4.25, True),
                                  ("Letícia", -69.945, -4.205, False), ("Uruguaiana", -57.08, -29.76, True),
                                  ("Paso de los Libres", -57.1, -29.71, False), ("Santos, no mar", -46.3, -24.0, True),
                                  ("Montevidéu", -56.1, -34.9, False), ("Caiena", -52.3, 4.9, False)):
            self.assertEqual(dentro(p, x, y), certo, nome)


if __name__ == "__main__":
    unittest.main()
