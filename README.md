# Aderência de Cartas

Plugin do QGIS que compara os vetores de uma ou mais cartas topográficas com uma imagem atual e diz **quais cartas, e quais conjuntos de feições de cada uma, precisam ser atualizados**.

A nota vai de 0 a 1: **1 é carta em dia, 0 é nada mais coincide**.

> **Versão 0.3.3, experimental.** A nota serve para triagem: os limites não foram calibrados, e o operador deve conferir as marcas antes de decidir. Veja os [limites conhecidos](docs/limites.md).

![Janela do plugin com as duas folhas de Palmas em ordem de nota: MI 1644-1 com 0,93 e MI 1644-3 com 0,98](docs/figuras/janela_resultado.png)

*Resultado das folhas 1:50.000 MI 1644-1 e MI 1644-3, em Palmas (TO), comparadas com imagem CBERS-4A de 07/09/2025. São cartas de 2025, sem erros plantados.*

## O que ele faz

1. Você inclui as cartas (EDGV 3.0, 3.0 Topo, 3.0 Orto ou 2.1.3): arquivos soltos ou uma pasta com vários zips.
2. Escolhe a imagem atual: arquivo local, WMS/XYZ ou camada já aberta no QGIS.
3. O plugin divide cada folha em quadros e desenha os vetores sobre a imagem.
4. Uma IA olha cada quadro e responde perguntas fechadas: cada feição confere, mudou ou sumiu? Em qual célula falta algo na carta? **Ela não dá nota, não desenha e não extrai nada.**
5. O plugin mede o que foi marcado, calcula a nota de cada conjunto e ordena as cartas, da que mais precisa de atualização para a que menos precisa.
6. As notas podem ir para um mapa do Brasil, folha a folha, que se exporta como GeoJSON ou como página interativa.

| O que a IA vê primeiro: só a imagem | Depois: a imagem com os vetores e as etiquetas |
|---|---|
| ![Quadro Q11 só com a imagem CBERS-4A e a grade de células](docs/figuras/Q11_imagem.jpg) | ![O mesmo quadro com estradas, drenagem, água, área edificada e vegetação desenhadas e etiquetadas](docs/figuras/Q11_vetores.jpg) |

*Quadro Q11 da folha MI 1644-1.*

São avaliados seis conjuntos: vias de deslocamento, ferrovia, hidrografia, área edificada, edificação e vegetação. É uma triagem: só entram as feições principais, e nada é extraído para uso na carta.

| Nota | Cor | O que fazer |
|---|---|---|
| 0,90 a 1 | verde | em dia |
| 0,75 a 0,90 | amarelo | olhar com calma |
| 0 a 0,75 | vermelho | atualizar |
| sem nota | lilás | a carta não tem o conjunto, mas ele aparece na imagem; se for grande, a carta ganha o sinal ▲ e sobe no ranking |
| sem nota | cinza | não deu para avaliar |

Os limites são provisórios: não foram calibrados e podem ser mudados na janela.

## A fórmula, em uma linha

```
nota = o que ainda confere ÷ (o que está na carta + o que é novo na imagem)
```

Linhas são medidas em metros, áreas em metros quadrados e edificações por quantidade. O caso com partes não visíveis, um exemplo resolvido e as referências estão em [docs/metodo.md](docs/metodo.md).

## Instalar

1. Baixe o arquivo `aderencia_cartas_<versão>.zip` na página da **[versão mais recente](https://github.com/raphaelperrut/update_analysis_map/releases/latest)**, em *Assets*. Não descompacte.
2. No QGIS, vá em **Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP** e escolha esse arquivo.

> **Não use o botão "Download ZIP" do GitHub nem os arquivos "Source code" da release.** Eles trazem o repositório inteiro, e o QGIS responde `No module named 'update_analysis_map-main/aderencia_cartas'`.

O plugin abre pelo ícone na barra, pelo menu Complementos ou pelo item **Aderência de Cartas** na Caixa de Ferramentas de Processamento. Os três levam à mesma janela, com as abas Cartas e imagem, Resultado e Mapa do Brasil.

Toda versão nova sai na mesma página. O passo a passo, a atualização e o que fazer se esse erro já apareceu estão em [docs/instalacao-e-uso.md](docs/instalacao-e-uso.md#instalar).

## Usar com o Claude Code, sem chave de API

![Aba Cartas e imagem, com as duas folhas de Palmas, a imagem CBERS-4A e o Claude Code escolhido em "Quem confere"](docs/figuras/janela_cartas_e_imagem.png)

1. Inclua as cartas, escolha a imagem e a pasta de saída e clique em **Preparar quadros**.
2. Abra o Claude Code na pasta de saída e cole o pedido que o plugin mostra. O plugin não abre o Claude sozinho.
3. Quando ele terminar, volte ao plugin e clique em **Calcular notas**.

Esse caminho não precisa de MCP. Quem tem chave da API da Anthropic pode deixar o plugin enviar os quadros sozinho.

## Exemplo: Palmas, 1:50.000

| Carta | Nota | Vias | Hidrografia | Área edificada | Edificação | Vegetação | O que fazer |
|---|---|---|---|---|---|---|---|
| MI 1644-1 | **0,93** | 0,87 | 0,98 | 0,96 | 0,90 | 0,96 | olhar com calma vias de deslocamento |
| MI 1644-3 | **0,98** | 0,98 | 1,00 | 0,95 | 0,97 | 0,99 | nada a atualizar agora |

Nenhuma das duas tem ferrovia. O relatório mostra, para cada folha, o mapa das marcas e as contas:

![Relatório da folha MI 1644-1, com o mapa das marcas e a tabela de contas](docs/figuras/relatorio_1644-1.png)

![Relatório da folha MI 1644-3, com o mapa das marcas e a tabela de contas](docs/figuras/relatorio_1644-3.png)

Verde confere, amarelo mudou em parte, vermelho não existe ou mudou de tipo, e roxo é a célula em que falta algo na carta. As diferenças não foram verificadas em campo.

As mesmas notas no mapa do Brasil:

![Mapa do Brasil do plugin, com as folhas 1644-1 e 1644-3 em verde e as notas da 1644-1 no painel ao lado](docs/figuras/mapa_do_brasil.png)

Arquivos: [relatorio.html](docs/exemplo/relatorio.html) e [mapa_do_brasil.html](docs/exemplo/mapa_do_brasil.html) (baixe e abra no navegador), [ranking.csv](docs/exemplo/ranking.csv) e [folhas.geojson](docs/exemplo/folhas.geojson).

## O que já foi testado

Folhas 1:25.000 da região de Palmas, avaliadas certas e com erros plantados. Quem respondeu como IA não sabia quais tinham erros:

| Folha | Certa | 10% de erros | 30% de erros |
|---|---|---|---|
| Palmas, usada para ajustar as perguntas | 0,96 | 0,88 | 0,68 |
| **São João, folha nova, com o plugin congelado** | **0,92** | não feito | **0,74** |
| Luzimangues, folha nova, mas o cálculo mudou depois | 0,92 | não feito | 0,69 |

A nota caiu quando a carta piorou. **Isso vale para uma região, uma produção e uma imagem**, e erro plantado não é carta velha. Drenagem que falta na carta passou despercebida nos 8 casos.

Uma carta antiga, Barreiras (BA), 1:100.000, de 1978, teve **0,40 ▲**, sem gabarito para dizer qual seria a nota certa. Detalhes em [docs/resultados.md](docs/resultados.md).

Falta testar uma avaliação completa no Windows, com a API de verdade, com um WMS real e pelo caminho do agente via MCP.

## Antes de usar com dados não públicos

Os recortes da imagem com os vetores **saem do seu computador**, pela API ou pelo agente de IA que você usar. Leia [docs/dados-e-privacidade.md](docs/dados-e-privacidade.md).

## Documentação

| Documento | Conteúdo |
|---|---|
| [Instalação e uso](docs/instalacao-e-uso.md) | da instalação ao relatório, com revisão das marcas |
| [Método](docs/metodo.md) | fórmula, exemplo, o que entra na conta e referências |
| [Resultados dos testes](docs/resultados.md) | notas, erros plantados, tempo, custo e ressalvas |
| [Limites conhecidos](docs/limites.md) | problemas da versão atual e limites do método |
| [Dados e privacidade](docs/dados-e-privacidade.md) | o que é enviado, para onde, e onde fica a chave |
| [Agente avaliador](agente/avaliador-de-cartas/LEIA-ME.md) | uso sem cliques, com o Claude ligado ao QGIS |
| [Código](docs/codigo.md) | módulos, arquivos gerados e testes |
| [Histórico de versões](CHANGELOG.md) | o que mudou em cada versão |

## Licença

O repositório está sob a [GPL-3.0](LICENSE). O código do plugin declara GPL-2.0 ou posterior, compatível com ela ([aderencia_cartas/LICENSE](aderencia_cartas/LICENSE)).

As figuras e o relatório de exemplo não são código e têm licença própria:

- **Vetores:** folhas MI 1644-1 e MI 1644-3, 1:50.000, generalizadas de cartas 1:25.000 da Diretoria de Serviço Geográfico (DSG), com imagem de 07/2025. CC BY-SA 4.0.
- **Imagem:** CBERS-4A, sensor WPM, cena CBERS_4A_WPM_20250907_208_126_L4, de 07/09/2025. Crédito: INPE. [CC BY-SA 3.0](https://registry.opendata.aws/cbers/). Fusão de 2 m e ajuste de cores feitos neste projeto.
- **Figuras que combinam os dois** (`docs/figuras/`) e o **relatório de exemplo** (`docs/exemplo/`): CC BY-SA 4.0.
- **Grade e limites do mapa do Brasil** (`aderencia_cartas/dados/grade_brasil.json`): articulação 1:100.000 da ANA; Mapa Índice Digital 2021 e malhas territoriais do IBGE. Gerada por `ferramentas/gera_grade_brasil.py`.

Nenhum arquivo de vetor das cartas e nenhuma imagem original são distribuídos aqui.
