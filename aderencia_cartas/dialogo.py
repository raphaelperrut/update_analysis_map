"""Janela do plugin: cartas, imagem, IA e resultado."""
import html
import os

from qgis.core import QgsMapLayerProxyModel, QgsProject, QgsRasterLayer, QgsSettings, QgsVectorLayer
from qgis.gui import QgsFileWidget, QgsMapLayerComboBox, QgsPasswordLineEdit
from qgis.PyQt.QtCore import QEvent, QObject, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QColor, QDesktopServices
from qgis.PyQt.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
                                 QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                                 QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QScrollArea, QTableWidget, QTableWidgetItem,
                                 QTabWidget, QVBoxLayout, QWidget)

from . import classes as K
from . import envio, folhas, ia, leitura, mapa_brasil, motor, nota, relatorio

GUARDA = "aderencia_cartas/"
ESCALAS = [25000, 50000, 100000, 250000]
COL_CARTA, COL_ESCALA, COL_DATA, COL_ESTADO = range(4)


class _RodaNaoMuda(QObject):
    """A roda do mouse rola a aba em vez de trocar, sem querer, a escala ou um limite."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and not obj.hasFocus():
            ev.ignore()
            return True
        return False


def _rolavel(w):
    """Aba com barra de rolagem, para a janela caber em qualquer tela."""
    r = QScrollArea()
    r.setWidgetResizable(True)
    r.setFrameShape(QScrollArea.Shape.NoFrame)
    r.setWidget(w)
    return r


class Pedido(QDialog):
    """O texto que o operador cola no Claude Code ou no Codex."""

    def __init__(self, pai, texto, pasta, n):
        super().__init__(pai)
        self.setWindowTitle("Quadros prontos: agora é com o Claude")
        v = QVBoxLayout(self)
        t = QLabel(f"<b>{n} quadros esperam resposta.</b><br><br>1. Abra o Claude Code nesta pasta, para ele poder ler e "
                   f"gravar nela:<br><code>{html.escape(os.path.normpath(pasta))}</code><br><br>"
                   "2. Copie o pedido abaixo e cole no Claude Code:")
        t.setWordWrap(True)
        t.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(t)
        self.texto = QPlainTextEdit(texto)
        self.texto.setReadOnly(True)
        v.addWidget(self.texto, 1)
        t = QLabel("3. Quando ele terminar, volte ao plugin e clique em <b>Calcular notas</b>.")
        t.setWordWrap(True)
        v.addWidget(t)
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_copia = QPushButton("Copiar pedido")
        self.b_copia.clicked.connect(self._copia)
        b = QPushButton("Fechar")
        b.clicked.connect(self.accept)
        h.addWidget(self.b_copia)
        h.addWidget(b)
        v.addLayout(h)
        self.resize(560, 330)

    def _copia(self):
        QApplication.clipboard().setText(self.texto.toPlainText())
        self.b_copia.setText("Copiado")


class Janela(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow() if iface else None)
        self.iface = iface
        self.fila = None
        self.cancelar = self.ocupada = self.ja_abriu = False
        self.resultados = []
        self.setWindowTitle("Aderência de Cartas")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setSizeGripEnabled(True)
        self.resize(900, 700)
        self.roda = _RodaNaoMuda(self)
        self.abas = QTabWidget()
        self.abas.addTab(_rolavel(self._aba_dados()), "1. Cartas e imagem")
        self.abas.addTab(_rolavel(self._aba_resultado()), "2. Resultado")
        self.abas.addTab(_rolavel(mapa_brasil.Aba(self)), "3. Mapa do Brasil")
        self.barra = QProgressBar()
        self.barra.setValue(0)
        self.estado = QLabel()
        self.estado.setWordWrap(True)
        self.b_avaliar = QPushButton("Avaliar cartas")
        self.b_avaliar.setDefault(True)
        self.b_avaliar.clicked.connect(self.avalia)
        self.b_notas = QPushButton("Calcular notas")
        self.b_notas.setToolTip("Usa as respostas já gravadas na pasta de saída, também se faltar alguma.")
        self.b_notas.clicked.connect(self.calcula)
        self.b_parar = QPushButton("Parar")
        self.b_parar.setEnabled(False)
        self.b_parar.clicked.connect(self._para)
        linha = QHBoxLayout()
        linha.addWidget(self.barra, 1)
        for b in (self.b_avaliar, self.b_notas, self.b_parar):
            linha.addWidget(b)
        v = QVBoxLayout(self)
        v.addWidget(self.abas, 1)
        v.addWidget(self.estado)
        v.addLayout(linha)
        for w in (self.escala, self.imagem, self.modelo, self.lim_dia, self.lim_atu):
            self._sem_roda(w)
        self._modo()

    def _sem_roda(self, w):
        w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        w.installEventFilter(self.roda)

    def showEvent(self, ev):
        super().showEvent(ev)
        if not ev.spontaneous():
            # o tamanho da moldura só é conhecido depois que o sistema desenha a janela
            QTimer.singleShot(0, self._cabe_na_tela)

    def _cabe_na_tela(self):
        """Encolhe e move a janela até ela aparecer inteira, com a barra de título, na tela em que está."""
        if self.isMaximized() or self.isFullScreen():
            return
        pai = self.parentWidget()
        tela = (pai or self).screen().availableGeometry()
        moldura = self.frameGeometry().size() - self.size()
        limite = tela.size() - moldura
        if not self.ja_abriu:  # na primeira vez deixa uma folga, para dar para arrastar
            self.ja_abriu, limite = True, limite * 0.9
        self.resize(self.size().boundedTo(limite))
        q = self.frameGeometry()
        x = max(tela.left(), min(q.left(), tela.right() + 1 - q.width()))
        y = max(tela.top(), min(q.top(), tela.bottom() + 1 - q.height()))
        if (x, y) != (q.left(), q.top()):
            self.move(x, y)

    # ------------------------------------------------------------- montagem

    def _aba_dados(self):
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Cartas (vetores antigos)")
        gv = QVBoxLayout(g)
        self.tab = QTableWidget(0, 4)
        self.tab.setHorizontalHeaderLabels(["Carta", "Escala", "Mês/ano dos vetores", "Situação"])
        cab = self.tab.horizontalHeader()
        cab.setSectionResizeMode(COL_CARTA, QHeaderView.ResizeMode.Stretch)
        cab.setSectionResizeMode(COL_ESTADO, QHeaderView.ResizeMode.Stretch)
        self.tab.setColumnWidth(COL_DATA, 150)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tab.setMinimumHeight(130)
        gv.addWidget(self.tab)
        h = QHBoxLayout()
        self.escala = QComboBox()
        for e in ESCALAS:
            self.escala.addItem(f"1:{e:,}".replace(",", "."), e)
        self.escala.setCurrentIndex(1)
        self.travas = [self.escala]  # o que fica desabilitado durante o processamento
        for texto, f in (("Adicionar cartas…", self._add_arquivos), ("Adicionar pasta…", self._add_pasta),
                         ("Remover", self._remove)):
            b = QPushButton(texto)
            b.setAutoDefault(False)
            b.clicked.connect(f)
            h.addWidget(b)
            self.travas.append(b)
        h.addStretch(1)
        h.addWidget(QLabel("Escala das próximas:"))
        h.addWidget(self.escala)
        gv.addLayout(h)
        dica = QLabel("Zip, GeoPackage ou pasta com shapefiles, na EDGV 3.0 (Topo, Orto) ou 2.1.3. Em “Adicionar "
                      "pasta”, cada zip vira uma carta. A data aparece no relatório e não muda a nota.")
        dica.setWordWrap(True)
        gv.addWidget(dica)
        v.addWidget(g, 1)

        g = QGroupBox("Imagem atual")
        fo = QFormLayout(g)
        self.imagem = QgsMapLayerComboBox()
        self.imagem.setFilters(getattr(QgsMapLayerProxyModel, "Filter", QgsMapLayerProxyModel).RasterLayer)
        self.imagem.setAllowEmptyLayer(True)
        self.imagem.setCurrentIndex(0)
        h = QHBoxLayout()
        h.addWidget(self.imagem, 1)
        for texto, f in (("Arquivo local…", self._img_arquivo), ("WMS ou XYZ…", self._img_wms)):
            b = QPushButton(texto)
            b.setAutoDefault(False)
            b.clicked.connect(f)
            h.addWidget(b)
        fo.addRow("Camada do QGIS:", h)
        self.data_img = QLineEdit()
        self.data_img.setPlaceholderText("mm/aaaa, se souber")
        fo.addRow("Mês/ano da imagem:", self.data_img)
        v.addWidget(g)
        self.travas.append(g)

        g = QGroupBox("Quem confere")
        gv = QVBoxLayout(g)
        s = QgsSettings()
        agente = s.value(GUARDA + "modo", "agente") == "agente"
        self.r_agente = QRadioButton("Claude Code ou Codex, aberto por mim (sem chave de API)")
        self.r_api = QRadioButton("API da Anthropic, com a minha chave (o plugin envia sozinho)")
        self.r_agente.setChecked(agente)
        self.r_api.setChecked(not agente)
        self.r_api.toggled.connect(self._modo)
        self.passos = QLabel("O plugin não abre o Claude: ele prepara as imagens e você cola um pedido.<br>"
                             "<b>1.</b> Clique em <b>Preparar quadros</b>. <b>2.</b> Cole no Claude Code o pedido que vai aparecer e "
                             "espere ele terminar. <b>3.</b> Volte aqui e clique em <b>Calcular notas</b>.<br>"
                             "Os recortes da imagem com os vetores são lidos pela IA e saem do computador.")
        self.passos.setWordWrap(True)
        self.passos.setIndent(22)
        self.campos_api = QWidget()
        fo = QFormLayout(self.campos_api)
        fo.setContentsMargins(22, 0, 0, 0)
        self.chave = QgsPasswordLineEdit()
        self.chave.setPlaceholderText("em branco: usa a chave já guardada no cofre do QGIS")
        self.modelo = QComboBox()
        self.modelo.addItems(ia.MODELOS)
        self.aceite = QCheckBox("Sei que os recortes da imagem com os vetores saem do computador e autorizo o envio")
        fo.addRow("Chave:", self.chave)
        fo.addRow("Modelo:", self.modelo)
        fo.addRow(self.aceite)
        for x in (self.r_agente, self.passos, self.r_api, self.campos_api):
            gv.addWidget(x)
        v.addWidget(g)
        self.travas.append(g)

        g = QGroupBox("Pasta de saída")
        gv = QVBoxLayout(g)
        self.saida = QgsFileWidget()
        self.saida.setStorageMode(QgsFileWidget.StorageMode.GetDirectory)
        self.saida.setFilePath(s.value(GUARDA + "saida", ""))
        gv.addWidget(self.saida)
        v.addWidget(g)
        self.travas.append(g)
        return w

    def _aba_resultado(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.res = QTableWidget(0, 3 + len(K.CONJUNTOS))
        self.res.setHorizontalHeaderLabels(["Carta", "Nota"] + K.CONJUNTOS + ["O que fazer"])
        self.res.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.res.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.res.setMinimumHeight(130)
        v.addWidget(self.res, 1)
        self.legenda = QLabel()
        self.legenda.setWordWrap(True)
        v.addWidget(self.legenda)
        s = QgsSettings()
        self.lim_dia, self.lim_atu = QDoubleSpinBox(), QDoubleSpinBox()
        h = QHBoxLayout()
        for texto, sp, nome, padrao in (("Em dia a partir de:", self.lim_dia, "lim_dia", K.LIMITE_NAO_ATUALIZAR),
                                        ("Atualizar abaixo de:", self.lim_atu, "lim_atu", K.LIMITE_ATUALIZAR)):
            sp.setRange(0.0, 1.0)
            sp.setSingleStep(0.05)
            sp.setDecimals(2)
            sp.setValue(float(s.value(GUARDA + nome, padrao)))
            sp.valueChanged.connect(self._legenda)
            h.addWidget(QLabel(texto))
            h.addWidget(sp)
        h.addWidget(QLabel("(provisórios; clique em Recalcular para aplicar)"))
        h.addStretch(1)
        v.addLayout(h)
        self._legenda()
        dica = QLabel("Para corrigir a IA: carregue as marcas, edite o campo “marca” (confere, mudou_em_parte com "
                      "“parte” 25, 50 ou 75, mudou_de_tipo, nao_existe, nao_da_para_ver) ou apague feições das "
                      "camadas “novas”, salve e clique em Recalcular.")
        dica.setWordWrap(True)
        v.addWidget(dica)
        h = QHBoxLayout()
        for texto, f in (("Abrir relatório", self._abre_relatorio), ("Carregar marcas no mapa", self._carrega_marcas),
                         ("Recalcular após revisão", self.recalcula)):
            b = QPushButton(texto)
            b.setAutoDefault(False)
            b.clicked.connect(f)
            h.addWidget(b)
            self.travas.append(b)
        h.addStretch(1)
        v.addLayout(h)
        return w

    def _limites(self):
        dia, atu = self.lim_dia.value(), self.lim_atu.value()
        return max(dia, atu), min(dia, atu)

    def _legenda(self, *_):
        self.legenda.setText("<b>Nota de 0 a 1: 1 é carta em dia, 0 é nada mais coincide.</b><br>"
                             + relatorio.itens_legenda(relatorio.legenda(self._limites())) + "<br>Nas marcas do mapa: "
                             + relatorio.itens_legenda(relatorio.legenda_marcas()))

    def _modo(self):
        api = self.r_api.isChecked()
        self.campos_api.setVisible(api)
        self.passos.setVisible(not api)
        self.b_avaliar.setText("Avaliar cartas" if api else "Preparar quadros")
        self.estado.setText("Inclua as cartas, escolha a imagem e a pasta de saída e clique em "
                            + self.b_avaliar.text() + ".")

    # ------------------------------------------------------------- cartas e imagem

    def adiciona(self, caminhos, escala=None, data=""):
        ja = {self.tab.item(i, COL_CARTA).data(Qt.ItemDataRole.UserRole) for i in range(self.tab.rowCount())}
        for c in caminhos:
            if c in ja:
                continue
            i = self.tab.rowCount()
            self.tab.insertRow(i)
            it = QTableWidgetItem(leitura.nome_da_carta(c))
            it.setData(Qt.ItemDataRole.UserRole, c)
            it.setToolTip(c)
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tab.setItem(i, COL_CARTA, it)
            cb = QComboBox()
            for e in ESCALAS:
                cb.addItem(f"1:{e:,}".replace(",", "."), e)
            cb.setCurrentIndex(ESCALAS.index(escala or self.escala.currentData()))
            self._sem_roda(cb)
            self.tab.setCellWidget(i, COL_ESCALA, cb)
            self.tab.setItem(i, COL_DATA, QTableWidgetItem(data))
            st = QTableWidgetItem("")
            st.setFlags(st.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tab.setItem(i, COL_ESTADO, st)

    def _add_arquivos(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Cartas", QgsSettings().value(GUARDA + "ultima", ""),
                                             "Cartas (*.zip *.gpkg *.shp)")
        # vários shapefiles da mesma pasta são uma carta só
        cs = list(dict.fromkeys(os.path.dirname(f) if f.lower().endswith(".shp") else f for f in fs))
        if cs:
            QgsSettings().setValue(GUARDA + "ultima", os.path.dirname(fs[0]))
            self.adiciona(cs)

    def _add_pasta(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta com as cartas", QgsSettings().value(GUARDA + "ultima", ""))
        if not p:
            return
        QgsSettings().setValue(GUARDA + "ultima", p)
        cs = leitura.cartas_da_pasta(p)
        if cs:
            self.adiciona(cs)
        else:
            self._avisa("Não achei zip, GeoPackage nem shapefile nessa pasta.")

    def _remove(self):
        for i in sorted({x.row() for x in self.tab.selectedIndexes()}, reverse=True):
            self.tab.removeRow(i)

    def _img_arquivo(self):
        f, _ = QFileDialog.getOpenFileName(self, "Imagem atual", "",
                                           "Imagens (*.tif *.tiff *.vrt *.jp2 *.img *.ecw *.gpkg);;Todos (*)")
        if not f:
            return
        c = QgsRasterLayer(f, os.path.splitext(os.path.basename(f))[0])
        if not c.isValid() or not c.crs().isValid():
            self._avisa("A imagem não abriu ou não tem sistema de coordenadas.")
            return
        QgsProject.instance().addMapLayer(c)
        self.imagem.setLayer(c)

    def _img_wms(self):
        """Usa a janela do próprio QGIS, com as conexões e senhas que o operador já tem."""
        antes = set(QgsProject.instance().mapLayers())

        def nova(camadas):
            for c in camadas:
                if c.id() not in antes and isinstance(c, QgsRasterLayer):
                    self.imagem.setLayer(c)
                    QgsProject.instance().layersAdded.disconnect(nova)
                    return
        QgsProject.instance().layersAdded.connect(nova)
        self.iface.openDataSourceManagerPage("wms")

    # ------------------------------------------------------------- execução

    def _avisa(self, t):
        QMessageBox.warning(self, "Aderência de Cartas", t)

    def _ocupa(self, sim):
        self.ocupada = sim
        self.cancelar = False
        self.b_parar.setEnabled(sim)
        for b in (self.b_avaliar, self.b_notas, *self.travas):
            b.setEnabled(not sim)
        # a tabela continua rolando durante a preparação; só não dá para mudar o que está nela
        gatilho = QAbstractItemView.EditTrigger
        self.tab.setEditTriggers(gatilho.NoEditTriggers if sim else
                                 gatilho.DoubleClicked | gatilho.EditKeyPressed | gatilho.AnyKeyPressed)
        for i in range(self.tab.rowCount()):
            self.tab.cellWidget(i, COL_ESCALA).setEnabled(not sim)

    def _para(self):
        self.cancelar = True
        if self.fila:
            self.fila.cancela()

    def reject(self):
        if self.ocupada:
            self._para()
        super().reject()

    def _linhas(self):
        for i in range(self.tab.rowCount()):
            it = self.tab.item(i, COL_CARTA)
            yield (i, it.data(Qt.ItemDataRole.UserRole), it.text(), self.tab.cellWidget(i, COL_ESCALA).currentData(),
                   self.tab.item(i, COL_DATA).text().strip())

    def _situacao(self, i, t):
        self.tab.item(i, COL_ESTADO).setText(t)
        self.tab.item(i, COL_ESTADO).setToolTip(t)
        QApplication.processEvents()

    def _nomes_repetidos(self):
        n = [motor.nome_seguro(x[2]).lower() for x in self._linhas()]
        return sorted({x for x in n if n.count(x) > 1})

    def avalia(self):
        camada, saida = self.imagem.currentLayer(), self.saida.filePath()
        if not self.tab.rowCount():
            return self._avisa("Inclua pelo menos uma carta.")
        if self._nomes_repetidos():
            return self._avisa("Há cartas com o mesmo nome: " + ", ".join(self._nomes_repetidos())
                               + ". Renomeie os arquivos ou remova as repetidas.")
        if camada is None:
            return self._avisa("Escolha a imagem atual: uma camada já aberta, um arquivo local ou um WMS.")
        if not saida:
            return self._avisa("Escolha a pasta de saída.")
        api = self.r_api.isChecked()
        chave = ""
        if api:
            if not self.aceite.isChecked():
                return self._avisa("Para usar a API, marque a autorização de envio. Sem ela, use o Claude Code ou o Codex.")
            if self.chave.text().strip():
                envio.grava_chave(self.chave.text().strip())
            chave = self.chave.text().strip() or envio.le_chave()
            if not chave:
                return self._avisa("Falta a chave da API da Anthropic.")
        s = QgsSettings()
        s.setValue(GUARDA + "modo", "api" if api else "agente")
        s.setValue(GUARDA + "saida", saida)
        os.makedirs(saida, exist_ok=True)
        self._ocupa(True)
        itens, instrucoes = [], []
        linhas = list(self._linhas())
        for n, (i, caminho, nome, escala, data) in enumerate(linhas):
            self._situacao(i, "lendo vetores")

            def avanco(feito, total):
                self.barra.setMaximum(len(linhas) * 100)
                self.barra.setValue(n * 100 + 100 * feito // total)
                self._situacao(i, f"desenhando quadro {feito + 1} de {total}")
                return not self.cancelar
            try:
                t = motor.prepara(caminho, nome, escala, data, camada, self.data_img.text().strip(), saida, avanco)
            except (leitura.ErroCarta, OSError) as e:
                self._situacao(i, f"não foi avaliada: {e}")
                continue
            if t is None:
                self.estado.setText("Parado. O que ficou pronto será aproveitado na próxima vez.")
                return self._ocupa(False)
            pasta = motor.pasta_da_carta(saida, nome)
            falta = motor.pendentes(pasta, t)
            self._situacao(i, f"{t['modelagem']}; {len(falta)} quadros para a IA" if falta else "todas as respostas prontas")
            itens += [(pasta, escala, q) for q in falta]
            if falta:
                instrucoes.append(os.path.basename(pasta) + "/INSTRUCOES.md")
        self.barra.setValue(self.barra.maximum())
        if not itens:
            self._ocupa(False)
            return self.calcula()
        if not api:
            self._ocupa(False)
            arq = motor.escreve_roteiro(saida, instrucoes)
            self.estado.setText(f"{len(itens)} quadros prontos. Cole o pedido no Claude Code e, quando ele terminar, "
                                "clique em Calcular notas.")
            self.pedido = Pedido(self, motor.pedido(arq), saida, len(itens))
            self.pedido.open()
            return
        custo = envio.custo_estimado(itens, self.modelo.currentText())
        if QMessageBox.question(self, "Aderência de Cartas", f"Serão {len(itens)} perguntas à IA, custo estimado de "
                                f"US$ {custo:.2f} (o valor real sai no fim). Enviar?") != QMessageBox.StandardButton.Yes:
            return self._ocupa(False)
        self.barra.setMaximum(len(itens))
        self.barra.setValue(0)
        self.estado.setText("Enviando à IA.")
        self.erros = []
        self.fila = envio.Fila(itens, chave, self.modelo.currentText(), self)
        self.fila.andou.connect(lambda a, b: (self.barra.setValue(a), self.estado.setText(f"Conferidos {a} de {b} quadros.")))
        self.fila.erro.connect(self.erros.append)
        self.fila.acabou.connect(self._fim_do_envio)
        self.fila.comeca()

    def _fim_do_envio(self):
        self.fila = None
        self._ocupa(False)
        if self.erros:
            self._avisa("Nem todos os quadros foram conferidos:\n" + "\n".join(self.erros[:8])
                        + "\n\nClique em Avaliar cartas de novo para tentar só os que faltam.")
        self.calcula()

    def calcula(self):
        saida = self.saida.filePath()
        if not saida:
            return self._avisa("Escolha a pasta de saída.")
        lim = self._limites()
        self._junta(lambda p: motor.calcula(p, lim))

    def recalcula(self):
        editando = [c.name() for c in QgsProject.instance().mapLayers().values()
                    if isinstance(c, QgsVectorLayer) and c.isEditable() and "marcas.gpkg" in c.source()]
        if editando:
            return self._avisa("Salve a edição destas camadas antes: " + ", ".join(editando))
        lim, s = self._limites(), QgsSettings()
        s.setValue(GUARDA + "lim_dia", lim[0])
        s.setValue(GUARDA + "lim_atu", lim[1])
        self._junta(lambda p: motor.recalcula(p, lim) if os.path.exists(os.path.join(p, "resultado.json"))
                    else motor.calcula(p, lim))

    def _junta(self, conta):
        """Calcula as cartas da lista, mostra a tabela e grava relatório e planilha."""
        saida, rs = self.saida.filePath(), []
        for i, _, nome, _, _ in list(self._linhas()):
            p = motor.pasta_da_carta(saida, nome)
            if not os.path.exists(os.path.join(p, "tarefa.json")):
                continue
            try:
                r = conta(p)
            except (leitura.ErroCarta, OSError) as e:
                self._situacao(i, f"nota não calculada: {e}")
                continue
            if len(r["faltam"]) and all(v["V"] + v["X"] == 0 for v in r["componentes"].values()):
                self._situacao(i, f"sem nenhuma resposta da IA; faltam {len(r['faltam'])} quadros")
                continue
            self._situacao(i, relatorio.frase(r) + (f" (faltam {len(r['faltam'])} quadros)" if r["faltam"] else ""))
            rs.append(r)
        if not rs:
            return self._avisa("Ainda não há respostas da IA para calcular. Se você usa o Claude Code ou o Codex, cole "
                               "nele o pedido e espere terminar.")
        self.resultados = relatorio.ordena(rs)
        relatorio.grava_html(rs, os.path.join(saida, "relatorio.html"))
        relatorio.grava_csv(rs, os.path.join(saida, "ranking.csv"))
        fora = folhas.grava(rs, os.path.join(saida, "folhas.geojson"), K.CONJUNTOS)
        self._mostra()
        pe, ps = envio.PRECO[self.modelo.currentText()]
        us = sum((r["uso"]["input_tokens"] * pe + r["uso"]["output_tokens"] * ps) / 1e6 for r in rs)
        self.estado.setText(f"Cartas avaliadas: {len(rs)}. Relatório em {os.path.join(saida, 'relatorio.html')}."
                            + (f" Custo na API: cerca de US$ {us:.2f}." if us else "")
                            + " Para pôr no mapa do Brasil, importe folhas.geojson na aba 3."
                            + "".join(f" {n} não vai para o mapa: {m}." for n, m in fora))
        self.abas.setCurrentIndex(1)

    def _mostra(self):
        self.res.setRowCount(0)
        for r in self.resultados:
            i = self.res.rowCount()
            self.res.insertRow(i)
            vals = [(r["nome"], None), (relatorio.nota_marcada(r), relatorio.cor_da_nota(r))]
            for c in K.CONJUNTOS:
                v = r["conjuntos"][c]
                vals.append((relatorio.nt(v["nota"]) if v["nota"] is not None else v["situacao"],
                             relatorio.CORES[v["parecer"]]))
            vals.append((relatorio.frase(r) + (". Investigar: carta recente" if relatorio.investigar(r) else ""), None))
            for j, (t, cor) in enumerate(vals):
                it = QTableWidgetItem(t)
                if cor:
                    it.setBackground(QColor(cor))
                    it.setForeground(QColor("#1c1c1c"))
                self.res.setItem(i, j, it)
        self.res.resizeColumnsToContents()

    # ------------------------------------------------------------- resultado

    def _abre_relatorio(self):
        arq = os.path.join(self.saida.filePath(), "relatorio.html")
        if os.path.exists(arq):
            QDesktopServices.openUrl(QUrl.fromLocalFile(arq))
        else:
            self._avisa("Ainda não há relatório nesta pasta.")

    def _carrega_marcas(self):
        linhas = sorted({x.row() for x in self.res.selectedIndexes()})
        if not linhas:
            return self._avisa("Selecione na tabela as cartas que quer ver no mapa.")
        for i in linhas:
            r = self.resultados[i]
            grupo = QgsProject.instance().layerTreeRoot().insertGroup(0, "Aderência: " + r["nome"])
            for c in camadas_de_marcas(r["pasta"]):
                QgsProject.instance().addMapLayer(c, False)
                grupo.addLayer(c)


def camadas_de_marcas(pasta):
    """Camadas de marcas.gpkg que têm feições, coloridas pela marca."""
    from qgis.core import (QgsCategorizedSymbolRenderer, QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol,
                           QgsRendererCategory)
    saida = []
    for pre, titulo in (("novas_", "novas"), ("conferidas_", "conferidas")):
        for s, forma in (("p", "pontos"), ("l", "linhas"), ("a", "áreas")):
            c = QgsVectorLayer(f"{os.path.join(pasta, 'marcas.gpkg')}|layername={pre}{s}", f"{titulo} ({forma})", "ogr")
            if not c.isValid() or c.featureCount() == 0:
                continue
            campo, valores = ("conta", [(1, "novo", relatorio.COR_MARCA["nova"]), (0, "não entra na nota", "#b9a6cf")]) \
                if pre == "novas_" else ("marca", [(m, relatorio.NOME_MARCA[m], relatorio.COR_MARCA[m])
                                                   for m in relatorio.NOME_MARCA])
            cats = []
            for v, rotulo, cor in valores:
                if s == "l":
                    sim = QgsLineSymbol.createSimple({"color": cor, "width": "0.7"})
                elif s == "a":
                    sim = QgsFillSymbol.createSimple({"color": cor, "outline_color": "#333333"})
                    sim.setOpacity(0.45)
                else:
                    sim = QgsMarkerSymbol.createSimple({"color": cor, "size": "2.5"})
                cats.append(QgsRendererCategory(v, sim, rotulo))
            c.setRenderer(QgsCategorizedSymbolRenderer(campo, cats))
            saida.append(c)
    return saida
