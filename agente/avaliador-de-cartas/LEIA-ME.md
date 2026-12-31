# Avaliador de cartas: guia do operador

São duas peças. O **plugin** Aderência de Cartas fica no QGIS, desenha os quadros e calcula a nota. O **agente** é esta pasta: aberta no Claude, ela ensina o Claude a olhar os quadros e responder. Não precisa de chave da API.

## Instalar, uma vez só

1. **Plugin:** baixe `aderencia_cartas_X.Y.Z.zip` em https://github.com/raphaelperrut/update_analysis_map/releases/latest (o "Download ZIP" da página do código não instala). No QGIS, Complementos > Gerenciar e instalar complementos > Instalar a partir do ZIP, e escolha esse arquivo.
2. **Ligação entre o Claude e o QGIS:** um complemento MCP do QGIS com uma ferramenta que execute código Python, com o servidor ligado. Um que serve é o QGIS MCP, de nkarasiak. A versão 0.16.4 foi lida em 27/12/2026, sem indício de código malicioso encontrado. Ela executa código Python no QGIS: ligue o servidor só durante o uso. Baixe pela tag: https://github.com/nkarasiak/qgis-mcp/archive/refs/tags/v0.16.4.zip. Não use `pip install qgis-mcp` nem `uvx qgis-mcp`: no PyPI esse nome é de outro autor.
3. **Agente:** descompacte esta pasta. No Claude Code, abra a pasta ou copie-a para `.claude/skills/`.

## Usar

1. Abra o QGIS com a imagem atual carregada e ligue o servidor do MCP.
2. No Claude, escreva, por exemplo: *Avalie as cartas da pasta C:\cartas, escala 1:50.000, com a camada "imagem 2026", e grave em C:\saida.*
3. Acompanhe. Nos testes, um agente levou de 4 a 8 minutos por carta 1:25.000 ou 1:50.000. Se parar no meio, peça para continuar: ele retoma do que falta.
4. No fim, abra `relatorio.html`. Para pôr as notas no mapa do Brasil, importe `folhas.geojson` na aba 3 do plugin. Para corrigir uma marca, abra o plugin com as mesmas cartas e a mesma pasta de saída, clique em Calcular notas, carregue as marcas no mapa, edite, salve e clique em Recalcular.

## Cuidados

- Não diga ao Claude a idade da carta nem a nota que você espera. Tire o ano do nome do arquivo: isso pode influenciar as respostas.
- Os recortes da imagem com os vetores são lidos pelo Claude e, portanto, **saem do computador**. Verifique se isso é permitido antes de usar material não público.
- O agente não altera a carta.

## O que foi testado

As funções que o agente chama foram testadas no QGIS 3.34.4 e no 4.4.1, em Linux, e os quadros foram respondidos por agentes do Claude em 9 avaliações. **Ainda não foi testado o caminho inteiro pelo complemento MCP**, nem no Windows.

Licença: GPL-2.0 ou posterior, a mesma do plugin.
