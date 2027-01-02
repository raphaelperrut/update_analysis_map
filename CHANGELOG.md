# Histórico de versões

> **Não use as versões 0.1.0, 0.2.0 e 0.3.0 com dados reais.** Elas podem apagar pastas suas chamadas `vetores`, `quadros` ou `respostas`, se a pasta de saída for a pasta das cartas, e podem gravar em texto claro, no `tarefa.json`, a senha de um WMS. Se já usou um WMS com senha, apague os `tarefa.json` antes de compartilhar a saída.

## 0.3.5 (02/01/2027)

- **A tabela de cartas rola durante o processamento**, para ver em qual carta o plugin está.
- **Os botões e campos que mexem na avaliação ficam desabilitados durante o processamento**, nas abas Cartas e imagem e Resultado. *Parar* continua ativo.

Imagens, perguntas e cálculo das notas não mudaram: o que foi feito na 0.3.4 continua valendo. O agente continua na 0.1.3.

## 0.3.4 (02/01/2027)

- **A conferência é feita só dentro do Brasil.** Em folha de fronteira, o lado de fora aparece em cinza para a IA e não entra na nota. Quadro todo fora do Brasil não é perguntado.
- As feições da carta são cortadas na divisa, com folga de 2 mm na escala da carta e no mínimo 100 m, para não perder o rio da divisa.
- Falta em célula partida pela divisa conta só na proporção que está no Brasil.
- Limite embutido: IBGE, Malha Municipal Digital 2025, trecho terrestre. No litoral nada muda.

> **Atenção:** folha de fronteira preparada em versão anterior é refeita ao clicar em *Preparar quadros* ou *Avaliar cartas*, e as respostas da IA e a nota antigas dela são apagadas sem pergunta. Para guardá-las, use outra pasta de saída.

Folha toda no Brasil mantém as respostas já gravadas e dá a mesma nota da 0.3.3. A janela e o agente (0.1.3) não mudaram.

## 0.3.3 (31/12/2026)

- **Um item só na Caixa de Ferramentas de Processamento.** "Aderência de Cartas" abre a janela completa, com as três abas: Cartas e imagem, Resultado e Mapa do Brasil. As ferramentas "1. Avaliar cartas" e "2. Calcular notas", da 0.3.2, saíram.
- Agente avaliador 0.1.3: regra nova, nunca usar a opção da API, que gasta dinheiro do operador.

As perguntas à IA e o cálculo das notas são os da 0.2.0.

## 0.3.2 (31/12/2026)

- **A janela cabe na tela.** Na 0.3.1, em telas baixas ou com zoom do Windows, a barra de título ficava acima do topo. Agora as abas têm barra de rolagem, e a janela pode ser arrastada, diminuída e maximizada.
- **O plugin aparece na Caixa de Ferramentas de Processamento**, com "1. Avaliar cartas" e "2. Calcular notas".
- **"Quem confere" ficou mais claro.** O caminho do Claude Code, sem chave de API, vem primeiro, e o plugin mostra o pedido pronto para colar. Nele, o botão passa a se chamar "Preparar quadros".
- Pelo agente, calcular a nota mantém as correções de uma carta já recalculada depois da revisão.
- Ao refazer os quadros por mudança de carta, escala ou imagem, o resultado antigo é descartado.
- A roda do mouse não troca mais, sem querer, a escala ou um limite.
- Shapefile falso é recusado, como já era o GeoPackage falso.
- A instalação passa a ser pela [página de Releases](https://github.com/raphaelperrut/update_analysis_map/releases/latest).

As perguntas à IA e o cálculo das notas são os da 0.2.0. As respostas já gravadas continuam valendo.

## 0.3.1 (27/12/2026)

Primeira versão publicada aqui depois da 0.1.0.

**Segurança**

- O plugin não apaga mais nada em pasta que não criou. Se a pasta já existe e não é dele, para e pede outra.
- O endereço da imagem, que pode ter senha, não vai mais para o disco.
- Texto livre da carta não entra mais na pergunta feita à IA.
- GeoPackage falso, zip grande demais e fórmula na planilha são barrados.
- A chamada à API não segue redirecionamento.

**Ranking**

- Quando falta na carta um conjunto inteiro que ocupa bastante espaço na imagem, como uma cidade nova, ela ganha o sinal ▲ e sobe para o primeiro grupo do ranking. A nota não muda. Na 0.2.0 esse caso passava despercebido.
- A ordem é por grupo: a atualizar, olhar com calma, em dia.

As perguntas à IA e o cálculo das notas são os da 0.2.0.

## 0.3.0 (27/12/2026, não publicada)

- Aba **Mapa do Brasil**: notas por folha em quatro escalas, com importação e exportação de GeoJSON e exportação de uma página interativa.

## 0.2.0 (27/12/2026, não publicada)

- **A IA não contorna mais nada.** Para o que falta na carta, ela diz a célula do quadro e uma opção fechada, e o plugin calcula o tamanho.
- **Conjunto que só aparece na imagem** fica sem nota, como "só na imagem", e fora da média. Corrige o primeiro problema grave da 0.1.0.
- **Quadros menores em 1:100.000 e 1:250.000**, para estradas estreitas aparecerem. Trata o segundo problema grave: em 1:100.000 são 8 × 8 quadros, com cerca de 5 m por pixel em vez de 10. O relatório informa a resolução e avisa quando ela é baixa.
- **Ruas** conferidas em recortes ampliados ao longo da malha. Antes era uma pergunta só para todas as ruas do quadro.
- **Vegetação apagada:** o plugin acha os pedaços da folha sem cobertura e pergunta o que há ali.
- **Carta inteira no desenho:** as feições menores aparecem finas e sem etiqueta.
- **Loteamento ralo** que a carta mostra casa a casa não conta mais como área edificada que falta.
- **Uso sem cliques:** módulo `aderencia_cartas.api` e o agente em `agente/avaliador-de-cartas/`.
- As respostas gravadas com versões anteriores não servem nesta. Os quadros são refeitos.

## 0.1.0 (27/12/2026)

Primeira versão, experimental.

- Lê cartas em GeoPackage, shapefile ou zip, na EDGV 3.0 (Topo e Orto) e 2.1.3, uma a uma ou em lote.
- Aceita como imagem uma camada do QGIS, um arquivo local ou um WMS/XYZ.
- Confere os quadros pela API da Anthropic ou por um agente já conectado ao computador.
- Calcula a nota por conjunto de feições e por carta, e gera `relatorio.html` e `ranking.csv`.
- Permite corrigir as marcas da IA no mapa e recalcular.

Problemas graves, tratados na 0.2.0:

- uma feição nova pequena pode levar um conjunto inteiro a nota 0;
- em 1:100.000 a IA vê a imagem com cerca de 10 m por pixel, pouco para estrada de terra. De 18 pontos marcados "não existe" no teste e revistos com zoom maior, a estrada estava bem visível em 3 e com traço fraco em outros 4.
