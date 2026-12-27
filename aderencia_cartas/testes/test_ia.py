"""python3 -m unittest, na pasta testes. Não precisa do QGIS."""
import os
import sys
import types
import unittest

_raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_pacote = types.ModuleType("aderencia_teste")
_pacote.__path__ = [_raiz]
sys.modules["aderencia_teste"] = _pacote
from aderencia_teste import ia  # noqa: E402

QUADRO = {"nome": "Q01", "tipo": "quadro", "pedacos": [{"etiqueta": "V1", "comp": "via"}]}


def resposta(faltas):
    return {"feicoes": [{"etiqueta": "V1", "marca": "confere", "parte_que_confere": 100, "observacao": ""}],
            "faltas": faltas, "deslocamento": {"dx": 0, "dy": 0}}


def falta(celula, conjunto, quanto):
    return {"celula": celula, "conjunto": conjunto, "quanto": quanto, "observacao": ""}


class Valida(unittest.TestCase):
    def test_arredonda_para_opcao_fechada(self):
        r = ia.valida(QUADRO, resposta([falta("b2", "area_edificada", 60), falta("C3", "via", 7)]))
        self.assertEqual([(f["celula"], f["quanto"]) for f in r["faltas"]], [("B2", 50), ("C3", 1)])

    def test_celula_repetida_vale_a_maior(self):
        r = ia.valida(QUADRO, resposta([falta("A1", "massa_dagua", 10), falta("A1", "massa_dagua", 75)]))
        self.assertEqual([f["quanto"] for f in r["faltas"]], [75])

    def test_celula_fora_do_quadro_vira_aviso(self):
        r = ia.valida(QUADRO, resposta([falta("G1", "via", 1), falta("A7", "via", 1)]))
        self.assertEqual(r["faltas"], [])
        self.assertEqual(len(r["avisos"]), 2)

    def test_conjunto_desconhecido_e_recusado(self):
        with self.assertRaises(ia.RespostaInvalida):
            ia.valida(QUADRO, resposta([falta("A1", "ponte", 1)]))


if __name__ == "__main__":
    unittest.main()
