# Resultados dos testes

27/12/2026.

Perguntas e cálculo da versão 0.2.0, iguais até a 0.3.5 em folha toda no Brasil. A 0.3.1 só mudou a ordem do ranking, os avisos e a segurança; a 0.3.2 e a 0.3.3, a janela e a Caixa de Ferramentas; a 0.3.4, as folhas de fronteira; a 0.3.5, a janela durante o processamento.

## Como foi feito

- **Cartas:** três folhas 1:25.000 da região de Palmas (TO), todas com vetores de 2025, e as duas folhas 1:50.000 generalizadas delas.
- **Imagem:** CBERS-4A de 07/09/2025, 2 m (INPE). Em Barreiras, Google Satélite, de data desconhecida.
- **Erros plantados:** um programa sorteia feições e as apaga, desloca, deforma, inventa ou troca de tipo, até cerca de 10% ou 30% do tamanho de cada conjunto. A mesma folha é avaliada certa e com erros, com nomes sorteados.
- **Quem respondeu como IA:** agentes do Claude, um por carta, sem contexto do projeto. Eles não sabiam a idade da carta, se havia erros nem a nota esperada. **A API de verdade ainda não foi usada.** Os agentes ampliaram trechos das imagens por conta própria, o que a API não faz.
- **Nota esperada:** calculada por geometria, comparando a carta com erros com a carta certa.

## Resultado principal

Nota da carta:

| Folha 1:25.000 | Papel no teste | Certa | 10% de erros | 30% de erros |
|---|---|---|---|---|
| 1644-1-SE Palmas | usada para ajustar as perguntas | 0,96 | 0,88 | 0,68 |
| 1644-3-SE São João | folha nova, plugin congelado | **0,92** | não feito | **0,74** |
| 1644-1-SO Luzimangues | folha nova; o cálculo mudou depois | 0,92 | não feito | 0,69 |

São João é a prova limpa: as perguntas e o cálculo foram fechados antes, e a nota é a mesma com o cálculo final.

Em Luzimangues, o plugin congelado deu 0,86 na carta certa e 0,64 na errada. A IA apontava como área edificada que falta um loteamento ralo que a carta já mostra casa a casa. O cálculo passou a descontar isso, com as mesmas respostas. Por isso Luzimangues não conta como prova da correção: ela precisa ser confirmada em outra folha.

## Nota por conjunto, medida e esperada

Folhas com 30% de erros:

| | Palmas, medida | esperada | São João, medida | esperada | Luzimangues, medida | esperada |
|---|---|---|---|---|---|---|
| Estradas | 0,62 | 0,74 | 0,71 | 0,69 | 0,76 | 0,72 |
| Ruas | 0,85 | 0,77 | 0,80 | 0,82 | 0,69 | 0,79 |
| Drenagem | 0,78 | 0,75 | 0,82 | 0,73 | 0,81 | 0,66 |
| Massa d'água | 0,82 | 0,79 | 0,67 | 0,67 | 0,70 | 0,70 |
| Área edificada | 0,68 | 0,58 | não há | | 0,70 | 0,66 |
| Edificação | 0,65 | cerca de 0,70 | 0,88 | sem erros | 0,69 | cerca de 0,70 |
| Vegetação | 0,65 | 0,68 | 0,69 | 0,68 | 0,69 | 0,66 |

- **Edificação em São João** não recebeu erros plantados e segura a média: só com os conjuntos que receberam erros, a folha teria 0,69, e não 0,74.
- **A coincidência com o esperado não é precisão.** Parte dela vem de alarmes a mais que compensam erros não vistos. Exemplo: as estradas de São João já perdem 0,09 na folha certa.

Folhas certas, em que o esperado seria perto de 1:

| | Palmas | São João | Luzimangues |
|---|---|---|---|
| Estradas | 0,96 | 0,91 | 0,95 |
| Ruas | 0,99 | 0,95 | 0,94 |
| Drenagem | 0,98 | 0,98 | 1,00 |
| Massa d'água | 1,00 | 0,94 | 1,00 |
| Área edificada | 0,99 | não há | 0,83 |
| Edificação | 0,90 | 0,89 | 1,00 |
| Vegetação | 0,98 | 0,96 | 0,83 |

As cartas certas não chegam a 1 porque a IA também aponta diferenças onde nada foi plantado. Não foi verificado em campo se são falhas da carta, mudanças entre a produção e a imagem, ou erros da IA. Uma carta em dia pode receber amarelo em algum conjunto, como Luzimangues em área edificada e vegetação (0,83).

## O que mudou em relação à primeira rodada

Na primeira rodada, a IA tinha de contornar o que faltava na carta. Agora ela só responde perguntas fechadas. Os erros foram sorteados de novo.

| Erro que passava despercebido | Antes (Palmas, 10% e 30%) | Agora (Palmas, 10% e 30%) | São João, 30% | Luzimangues, 30% |
|---|---|---|---|---|
| Vegetação apagada | 0 de 15 | 14 de 18 | 14 de 16 | 9 de 16 |
| Vegetação com pedaço cortado | 1 de 15 | 9 de 15 | 13 de 14 | 8 de 16 |
| Grupo de ruas deslocado | 0 de 22 | 9 de 9 mostrados (20 plantados) | 1 de 1 | 8 de 10 mostrados (11 plantados) |
| Grupo de ruas apagado | 5 de 22 | 7 de 18 | 0 de 1 | 6 de 10 |
| Estrada apagada | 2 de 8 | 2 de 6 | 6 de 6 | 3 de 4 |
| Drenagem apagada | 1 de 3 | 0 de 4 | 0 de 2 | 0 de 2 |

"Mostrados" são os que caíram em algum recorte da amostra. Um erro apagado conta como percebido quando pelo menos 40% dele cai em célula ou vão apontado no conjunto certo.

**Por que a vegetação com 30% de erros tinha nota maior (0,92) que com 10% (0,90)?** A versão antiga não perguntava por vegetação apagada nem cortada. Na folha com 10%, os erros que pesavam eram trocas de tipo e cortes que a IA viu. Na folha com 30%, pesavam mais os que ninguém perguntava. Agora o próprio plugin acha os vãos por geometria e pergunta o que há ali. As notas ficam na ordem certa: 0,98, 0,85 e 0,65.

**Continuam fracos:** drenagem apagada (nenhuma das 8 percebida) e ruas apagadas dentro do bairro.

## Folhas 1:50.000 generalizadas de Palmas, sem erros plantados

| Carta | Nota | Vias | Hidrografia | Área edificada | Edificação | Vegetação |
|---|---|---|---|---|---|---|
| MI 1644-1 | **0,93** | 0,87 | 0,98 | 0,96 | 0,90 | 0,96 |
| MI 1644-3 | **0,98** | 0,98 | 1,00 | 0,95 | 0,97 | 0,99 |

![Mapa das marcas e contas da folha MI 1644-1](figuras/relatorio_1644-1.png)

![Mapa das marcas e contas da folha MI 1644-3](figuras/relatorio_1644-3.png)

- **MI 1644-1:** vias ficaram em 0,87 porque a IA não viu traço de estrada em trechos de cerrado e campo no chapadão. Pode ser estrada pouco visível a 5,2 m por pixel ou falha da carta: não foi verificado em campo. Ela também apontou loteamentos novos.
- **MI 1644-3:** as maiores diferenças são loteamentos sobre áreas de vegetação.
- Ruas e edificações são amostra: 13% e 3% na MI 1644-1, 22% e 4% na MI 1644-3.

O relatório completo está em [exemplo/relatorio.html](exemplo/relatorio.html).

## Carta antiga: Barreiras (MI 1891), 1:100.000, 1978

**Nota 0,40 ▲**, medida às cegas com as mesmas perguntas das outras folhas, por três agentes que dividiram os 70 quadros.

| Conjunto | Nota | O que pesou |
|---|---|---|
| Vias de deslocamento | 0,21 | metade dos 811 km confere; 1.060 km de estradas que a carta não tem |
| Hidrografia | 0,55 | drenagem 0,93; massa d'água 0,55, com 573 ha de represas e reservatórios que faltam |
| Edificação | 0,45 | 36 de 65 vistas ainda existem; 48 construções grandes que faltam |
| Área edificada | falta na carta | 1.542 ha na imagem |
| Ferrovia | falta na carta | 10,3 km na imagem, **a confirmar**: um agente viu ferrovia e outro achou que pode ser rodovia ou obra |
| Vegetação | não há na carta | |

- A cidade não entra na média, porque a carta não tem área edificada de tamanho comparável. Por isso o sinal ▲: ele põe a carta no primeiro grupo do ranking.
- Foi usado o Google Satélite, só para o teste. Nenhuma imagem dele nem o relatório desta carta estão neste repositório.
- Boa parte dos 1.060 km pode ser estrada de fazenda, e não via pública. O limite entre estrada e caminho entre talhões é subjetivo.
- **A IA erra em carta antiga também.** Em uma revisão com zoom da primeira versão, de 18 pontos de estrada marcados "não existe", 3 tinham estrada bem visível, 4 tinham traço fraco e 1 estava sob mata. Essa revisão não foi repetida nesta versão.
- Com perguntas anteriores, a nota foi 0,38 na versão 0.1.0 e 0,52 em uma versão intermediária. A diferença mostra que a nota depende das perguntas: só compare cartas avaliadas com a mesma versão.

## Tempo e custo por carta

| Etapa | Valor | Como foi obtido |
|---|---|---|
| Preparar os quadros | 6 a 14 s | medido com imagem local; 23 s em Barreiras, com 70 quadros e imagem da internet |
| Responder, um agente do Claude por carta | 4 a 8 min, média de 6 | medido em 9 cartas, de 3 a 6 agentes ao mesmo tempo |
| Responder Barreiras, 1:100.000, 70 quadros | 15 min somados, 5 min com três agentes ao mesmo tempo | medido |
| Tokens do agente por carta | 158 a 200 mil | medido |
| Perguntas e imagens por carta | 24 ou 25 perguntas, 40 ou 41 imagens | contado |
| Primeira versão, para comparar | 4 a 6 min | medido em 5 cartas |
| Custo na API, Claude Opus 5.6 | cerca de US$ 2,30 | **estimado**, supondo 3 mil tokens por resposta |

## Limites deste teste

- As três folhas são da mesma região, do mesmo bioma, da mesma produção e da mesma imagem. O teste não prova que funciona em outros lugares.
- Erro plantado não é carta velha. Em uma carta desatualizada de verdade, a vegetação que mudou raramente deixa um vão: ela muda de tipo.
- Os vetores 1:25.000 passaram por edição automática, que pode deslocar símbolos em até cerca de 35 m.
- Barreiras não tem gabarito: não se sabe qual seria a nota certa.
- É uma avaliação por versão de folha. Não foi medido quanto a nota varia quando a mesma carta é avaliada duas vezes.
- Os limites 0,90 e 0,75 não estão calibrados.

## Teste do programa

A janela foi percorrida do começo ao fim no QGIS 3.34.4 (Qt 5) e no QGIS 4.4.1 (Qt 6), em Linux, com uma folha IBGE 1:25.000 (EDGV 2.1.3) e um servidor que imita a API: chave errada, limite de envio, resposta cortada, resposta lenta, cancelamento, revisão de marca e recálculo. As funções para agente foram testadas nos dois. A 0.3.1 também foi testada com pasta de saída que já tinha arquivos do usuário, retomada depois de cancelar, GeoPackage falso e texto estranho no tipo de vegetação. Na 0.3.2, a janela foi aberta em telas simuladas de 800 × 600 a 1920 × 1040. Na 0.3.3, o item da Caixa de Ferramentas abriu a janela com as três abas, nos dois QGIS. Na 0.3.4, oito cartas de teste internas deram a mesma nota da 0.3.3, e o recorte foi testado em folhas 1:100.000 de Ponta Porã e Foz do Iguaçu. Na de Ponta Porã, com 31% da área no Brasil, os quadros caíram de 56 para 23. Ainda não há aqui a nota de uma folha de fronteira. No Windows, a 0.3.2 instalou e abriu. Falta testar a avaliação completa no Windows, com um WMS real, com a API real, pelo complemento MCP e com um zip EDGV 3.0 Topo saído da produção.

## Origem dos dados

- Palmas, São João e Luzimangues: cartas da Diretoria de Serviço Geográfico (DSG), com imagem de 07/2025, licença CC BY-SA 4.0; as 1:50.000 são generalização das 1:25.000. Os vetores, certos ou com erros plantados, não são distribuídos aqui.
- Imagem CBERS-4A, cena CBERS_4A_WPM_20250907_208_126_L4 (INPE), CC BY-SA 3.0. Fusão de 2 m feita neste projeto.
- Barreiras: IBGE, conversão digital da carta da SUDENE, 1ª edição, 1978.
