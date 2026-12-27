# Instalação e uso

## Requisitos

- QGIS 3.28 ou mais novo. Testado no 3.34.4 e no 4.4.1, em Linux. **Ainda não testado no Windows.**
- Nenhum pacote Python além dos que vêm com o QGIS.
- Uma chave da API da Anthropic **ou** um agente de IA que leia imagens e grave arquivos no seu computador.

## Instalar

1. Gere o zip com `git archive --format=zip -o aderencia_cartas.zip HEAD aderencia_cartas`. O botão "Download ZIP" do GitHub não serve, porque o QGIS espera a pasta do plugin na raiz do arquivo.
2. No QGIS: **Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP**.
3. O plugin aparece no menu Complementos e na barra de ferramentas como **Aderência de Cartas**. Ele é marcado como experimental.

## Aba 1: Cartas e imagem

**Cartas.** Use *Adicionar cartas* para escolher arquivos (`.zip`, `.gpkg`, `.shp`) ou *Adicionar pasta* para incluir um lote. Em uma pasta, cada zip ou GeoPackage vira uma carta, e cada subpasta com shapefiles também. Vários `.shp` da mesma pasta são uma carta só.

Confira a **escala** de cada linha: ela define os tamanhos mínimos. As opções são 1:25.000, 1:50.000, 1:100.000 e 1:250.000. O **mês/ano dos vetores** é só informativo e não muda a nota.

**Imagem atual.** Escolha uma camada raster já aberta, um arquivo local ou um WMS/XYZ. Confira se a imagem cobre as cartas e está bem posicionada.

**IA que confere.** Há dois caminhos:

| | API da Anthropic | Agente já conectado |
|---|---|---|
| Precisa de | chave da API e autorização marcada na janela | um agente que leia imagens e grave arquivos |
| O que acontece | o plugin envia os quadros e recebe as marcas | o plugin prepara os quadros e um `INSTRUCOES.md`; o agente grava as respostas em `respostas/` |
| Depois | a nota sai sozinha | clique em **Calcular notas** |

No caminho do agente, ele vê o nome das pastas. **Não ponha o ano no nome do arquivo da carta**, para não influenciar a resposta.

**Pasta de saída.** Guarda tudo o que é gerado. Se você parar no meio, clique em **Avaliar cartas** de novo: só os quadros que faltam são enviados.

Clique em **Avaliar cartas**. Pela API, a janela mostra o número de perguntas e o custo estimado, e pede confirmação antes de enviar.

## Aba 2: Resultado

A tabela traz as cartas da menor nota para a maior, a nota de cada conjunto e o que fazer. Na pasta de saída ficam:

- `relatorio.html`: o ranking e, para cada carta, um mapa das marcas, as contas e as maiores diferenças;
- `ranking.csv`: a mesma tabela para planilha, com ponto e vírgula e vírgula decimal.

Uma carta até 5 anos mais velha que a imagem, com nota abaixo do limite de atualizar, sai marcada como **investigar**. Para isso é preciso informar as duas datas.

## Corrigir a IA

A decisão é do operador. Para revisar:

1. Selecione a carta na tabela e clique em **Carregar marcas no mapa**.
2. Nas camadas "conferidas", edite o campo `marca`: `confere`, `mudou_em_parte` (com `parte` 25, 50 ou 75), `mudou_de_tipo`, `nao_existe` ou `nao_da_para_ver`.
3. Nas camadas "novas", apague o que não for mudança real.
4. Salve a edição e clique em **Recalcular após revisão**.

Os limites de 0,90 e 0,75 também são mudados nesta aba e valem depois de recalcular.

> Clicar em **Calcular notas** ou **Avaliar cartas** depois da revisão refaz as marcas a partir das respostas da IA e descarta as suas correções.

## Mensagens comuns

| Mensagem | O que fazer |
|---|---|
| nenhuma camada conhecida da EDGV 3.0 ou 2.1.3 | confira a modelagem e o nome das camadas |
| a imagem escolhida não cobre esta carta | escolha outra imagem ou confira o sistema de coordenadas |
| os vetores parecem deslocados cerca de N m | confira o sistema de coordenadas antes de usar a nota |
| a moldura indica outra escala | corrija a escala na tabela e avalie de novo |
| Há cartas com o mesmo nome | renomeie os arquivos |
