"""Entrada do plugin no QGIS."""
import os

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction


class Plugin:
    def __init__(self, iface):
        self.iface = iface
        self.acao = self.janela = None

    def initGui(self):
        self.acao = QAction(QIcon(os.path.join(os.path.dirname(__file__), "icone.svg")), "Aderência de Cartas",
                            self.iface.mainWindow())
        self.acao.triggered.connect(self.abre)
        self.iface.addToolBarIcon(self.acao)
        self.iface.addPluginToMenu("Aderência de Cartas", self.acao)

    def unload(self):
        self.iface.removeToolBarIcon(self.acao)
        self.iface.removePluginMenu("Aderência de Cartas", self.acao)
        if self.janela:
            self.janela.close()
            self.janela.deleteLater()
            self.janela = None

    def abre(self):
        if self.janela is None:
            from .dialogo import Janela
            self.janela = Janela(self.iface)
        self.janela.show()
        self.janela.raise_()
        self.janela.activateWindow()
