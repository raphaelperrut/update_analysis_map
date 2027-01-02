# Instalação e uso

## Requisitos

- QGIS 3.28 ou mais novo. Testado no 3.34.4 e no 4.4.1, em Linux. No Windows, com o 4.2.3, a versão 0.3.2 instala e abre; **uma avaliação completa ainda não foi testada lá.**
- Nenhum pacote Python além dos que vêm com o QGIS.
- O Claude Code no seu computador, sem chave de API, **ou** uma chave da API da Anthropic. A janela também cita o Codex, que ainda não foi testado.

## Instalar

1. Baixe o arquivo `aderencia_cartas_<versão>.zip` na página da [versão mais recente](https://github.com/raphaelperrut/update_analysis_map/releases/latest), em *Assets*. Não descompacte.
2. No QGIS: **Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP**, e escolha o arquivo.
3. Abra o plugin, que é marcado como experimental, por um destes caminhos. Todos levam à mesma janela, com três abas:
   - o ícone na barra de ferramentas;
   - o menu **Complementos > Aderência de Cartas**;
   - o item **Aderência de Cartas** na Caixa de Ferramentas de Processamento, com duplo clique.

![Caixa de Ferramentas de Processamento com o item Aderência de Cartas](figuras/caixa_de_ferramentas.png)

### Atualizar

Baixe o zip da versão nova na mesma página e instale do mesmo jeito, por cima da anterior. Depois reinicie o QGIS. O que mudou em cada versão está no [histórico](../CHANGELOG.md).

### Erro "No module named 'update_analysis_map-main/aderencia_cartas'"

Aparece quando se instala o "Download ZIP" do GitHub ou um dos arquivos "Source code" da release. Eles trazem o repositório inteiro, com o plugin numa subpasta, e o QGIS não o encontra. Para resolver:

1. No QGIS, abra **Configurações > Perfis do usuário > Abrir a pasta do perfil ativo** e feche o QGIS.
2. Em `python/plugins`, apague a pasta `update_analysis_map-main`.
3. Abra o QGIS e instale o zip certo, como acima.

A lista completa, com a função de cada botão e campo, está no [README](../README.md#para-que-serve-cada-opção).

## Aba 1: Cartas e imagem

![Aba Cartas e imagem com as duas folhas de Palmas, a camada CBERS-4A e o Claude Code escolhido](figuras/janela_cartas_e_imagem.png)

**Cartas.** Use *Adicionar cartas* para escolher arquivos (`.zip`, `.gpkg`, `.shp`) ou *Adicionar pasta* para incluir um lote. Em uma pasta, cada zip ou GeoPackage vira uma carta, e cada subpasta com shapefiles também. Vários `.shp` da mesma pasta são uma carta só.

Confira a **escala** de cada linha: ela define os tamanhos mínimos. As opções são 1:25.000, 1:50.000, 1:100.000 e 1:250.000. O **mês/ano dos vetores** é só informativo e não muda a nota.

**Imagem atual.** Escolha uma camada raster já aberta, um arquivo local ou um WMS/XYZ. Confira se a imagem cobre as cartas e está bem posicionada.

**Quem confere.** Há dois caminhos:

| | Claude Code ou Codex, aberto por você | API da Anthropic |
|---|---|---|
| Precisa de | o programa aberto na pasta de saída; não usa chave nem MCP | chave da API e autorização marcada na janela |
| Botão | **Preparar quadros** | **Avaliar cartas** |
| O que acontece | o plugin grava os quadros e mostra um pedido; você cola o pedido, e a IA grava as respostas | o plugin mostra o número de perguntas e o custo estimado, pede confirmação e envia sozinho |
| Depois | clique em **Calcular notas** | a nota sai sozinha |

No primeiro caminho, o Claude Code vê o nome das pastas. **Não ponha o ano no nome do arquivo da carta**, para não influenciar a resposta. Nos dois, os recortes da imagem [saem do computador](dados-e-privacidade.md).

**Pasta de saída.** Guarda tudo o que é gerado. Escolha uma pasta só para isso. Se já existir nela uma pasta com o nome da carta que o plugin não criou, ele para e pede outra. Se você parar no meio, clique de novo no mesmo botão: só o que falta é refeito. Trocar a imagem, a escala, o arquivo da carta ou a versão das perguntas refaz os quadros e **apaga as respostas e o resultado anteriores** daquela carta. O mesmo acontece, sem pergunta, com [folha de fronteira](metodo.md#folhas-de-fronteira) preparada antes da 0.3.4: para guardar o resultado antigo, use outra pasta.

Durante o processamento, os botões e campos que mexem na avaliação ficam desabilitados. A tabela continua rolando, para acompanhar a coluna **Situação**, e **Parar** continua ativo.

## Aba 2: Resultado

![Aba Resultado com o ranking, a legenda e os limites](figuras/janela_resultado.png)

A tabela traz primeiro as cartas a atualizar e as com o sinal ▲, depois as de olhar com calma e as em dia. Em cada grupo, da menor nota para a maior. O sinal ▲ quer dizer que falta na carta [um conjunto inteiro](metodo.md#quando-falta-um-conjunto-inteiro). Na pasta de saída ficam:

- `relatorio.html`: o ranking e, para cada carta, um mapa das marcas, as contas e as maiores diferenças;
- `ranking.csv`: a mesma tabela para planilha, com ponto e vírgula e vírgula decimal;
- `folhas.geojson`: uma folha por carta, para a aba do mapa.

Uma carta até 5 anos mais velha que a imagem, com nota abaixo do limite de atualizar, sai marcada como **investigar**. Para isso é preciso informar as duas datas.

## Corrigir a IA

A decisão é do operador. Para revisar, na janela do plugin:

1. Selecione a carta na tabela e clique em **Carregar marcas no mapa**.
2. Nas camadas "conferidas", edite o campo `marca`: `confere`, `mudou_em_parte` (com `parte` 25, 50 ou 75), `mudou_de_tipo`, `nao_existe` ou `nao_da_para_ver`.
3. Nas camadas "novas", apague o que não for mudança real.
4. Salve a edição e clique em **Recalcular após revisão**.

Os limites de 0,90 e 0,75 também são mudados nesta aba e valem depois de recalcular.

> Clicar em **Calcular notas** ou **Avaliar cartas** na janela, depois da revisão, refaz as marcas a partir das respostas da IA e descarta as suas correções.

## Aba 3: Mapa do Brasil

![Página exportada do mapa, com as duas folhas de Palmas](figuras/mapa_do_brasil.png)

*Página interativa gerada pelo plugin com as duas folhas de Palmas.*

1. Clique em **Importar GeoJSON** e escolha um ou mais `folhas.geojson`. Se a folha já tem dados naquela escala, o plugin mostra os atuais e os novos e pergunta se deve substituir.
2. Escolha a escala e o que mostrar: a nota geral ou um conjunto de feições. Passe o mouse para ver as notas da folha; clique para fixá-la no painel.
3. **Exportar GeoJSON compilado** grava um arquivo por escala, que pode ser importado em outro computador.
4. **Exportar HTML interativo** grava uma página só, que abre em qualquer navegador, sem internet.

O mapa fica guardado no perfil do QGIS. **Folha sem cor não foi avaliada, o que não quer dizer que esteja em dia.** Só entram cartas no enquadramento padrão da escala. Duas folhas 1:100.000, com as partes delas nas escalas maiores, e 107 das 559 folhas 1:250.000 aparecem só com o INOM, porque as fontes públicas não confirmam o número MI.

## Sem cliques, com um agente

O módulo `aderencia_cartas.api` tem as funções `preparar`, `pendentes`, `pergunta`, `responder` e `calcular`. Um agente de IA ligado ao QGIS por MCP pode usá-las para fazer a avaliação inteira. A pasta [`agente/avaliador-de-cartas`](../agente/avaliador-de-cartas/LEIA-ME.md) traz o roteiro pronto para o Claude. O caminho inteiro por MCP ainda não foi testado.

## Mensagens comuns

| Mensagem | O que fazer |
|---|---|
| nenhuma camada conhecida da EDGV 3.0 ou 2.1.3 | confira a modelagem e o nome das camadas |
| a imagem escolhida não cobre esta carta | escolha outra imagem ou confira o sistema de coordenadas |
| os vetores parecem deslocados cerca de N m | confira o sistema de coordenadas antes de usar a nota |
| a moldura indica outra escala | corrija a escala na tabela e avalie de novo |
| Há cartas com o mesmo nome | renomeie os arquivos |
| a pasta já existe e não foi criada pelo plugin | escolha outra pasta de saída |
| folha de fronteira: só a parte dentro do Brasil entra | é só um aviso; a nota vale para a parte brasileira |
| a folha fica toda fora do Brasil | confira o sistema de coordenadas e a moldura da carta |
| nenhuma feição conferível dentro do Brasil | confira o sistema de coordenadas da carta |
| não é um GeoPackage, ou não é um shapefile | o arquivo está danificado ou tem a extensão errada |
| cada pixel enviado à IA vale N m | estradas estreitas podem não aparecer; reveja as marcas de vias |
| mais da metade da folha não tem cobertura do solo na carta | a vegetação que falta não foi avaliada |
