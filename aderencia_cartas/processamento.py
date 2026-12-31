"""O plugin na Caixa de Ferramentas de Processamento: um item só, que abre a janela com as três abas."""
import os

from qgis.core import QgsProcessingAlgorithm, QgsProcessingException, QgsProcessingProvider
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIcon

ICONE = os.path.join(os.path.dirname(__file__), "icone.svg")


class Provedor(QgsProcessingProvider):
    def __init__(self, abre=None):
        """abre: função que mostra a janela do plugin; None quando o QGIS roda sem janela."""
        super().__init__()
        self.abre = abre

    def id(self):
        return "aderencia"

    def name(self):
        return "Aderência de Cartas"

    def icon(self):
        return QIcon(ICONE)

    def loadAlgorithms(self):
        self.addAlgorithm(AbrirJanela(self.abre))


class AbrirJanela(QgsProcessingAlgorithm):
    """Sem parâmetros, o QGIS executa direto no duplo clique, sem mostrar outra janela antes."""

    def __init__(self, abre=None):
        super().__init__()
        self.abre = abre

    def createInstance(self):
        return AbrirJanela(self.abre)

    def name(self):
        return "aderencia_de_cartas"

    def displayName(self):
        return "Aderência de Cartas"

    def icon(self):
        return QIcon(ICONE)

    def shortHelpString(self):
        return "Abre a janela do plugin, com as abas Cartas e imagem, Resultado e Mapa do Brasil."

    def flags(self):
        # abre uma janela: só na linha principal, e não serve para modelo nem para lote
        f = QgsProcessingAlgorithm
        return f.FlagNoThreading | f.FlagHideFromModeler

    def initAlgorithm(self, config=None):
        pass

    def processAlgorithm(self, parametros, contexto, feedback):
        if self.abre is None:
            raise QgsProcessingException("Este item abre a janela do plugin e só funciona com o QGIS aberto.")
        QTimer.singleShot(0, self.abre)  # depois que o Processamento terminar
        return {}
