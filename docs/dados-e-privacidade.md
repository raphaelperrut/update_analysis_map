# Dados e privacidade

## O que sai do computador

| Caminho | O que é enviado | Para onde |
|---|---|---|
| API da Anthropic | recortes da imagem, com e sem os vetores desenhados; etiqueta, tipo e tamanho de cada feição; escala | `api.anthropic.com` |
| Claude Code, Codex ou agente ligado por MCP | o plugin não envia nada, mas a IA lê os recortes, e eles saem do computador | verifique com o fornecedor dele |

Pela API **não** são enviados o arquivo da carta, o nome dela, as coordenadas, a data dos vetores nem os atributos além do tipo. Ainda assim, a imagem pode permitir reconhecer o lugar.

Se a imagem atual for um WMS ou XYZ, o servidor dela também recebe os pedidos das áreas das cartas.

**O modelo padrão, Claude Opus 5.6, exige que a Anthropic retenha os dados por 30 dias.** Não use material restrito ou não público sem autorização. Pela API, o envio só começa depois de marcar a autorização. Na janela, é preciso ainda confirmar o número de perguntas e o custo; na Caixa de Ferramentas, vale o teto de custo escolhido. O teto é comparado com o custo **estimado**, e o valor cobrado pode passar dele.

O QGIS costuma guardar no histórico os parâmetros das ferramentas de Processamento. Se o endereço do WMS tiver senha, ela pode ficar lá; isso não foi testado. Prefira a autenticação guardada no cofre do QGIS.

## Chave da API

A chave digitada é guardada cifrada no cofre de senhas do QGIS. Não é gravada na pasta de saída nem no projeto. Nunca ponha uma chave em arquivo deste repositório.

## Antes de compartilhar uma pasta de saída

O `tarefa.json` e o `resultado.json` guardam caminhos do seu computador. **Saídas feitas com versões anteriores à 0.3.1** podem ter também, em texto claro, a senha de um WMS: apague os `tarefa.json` antigos. O `relatorio.html`, o `ranking.csv`, o `folhas.geojson` e a página do mapa não levam caminhos nem senha, mas levam o nome da carta e da camada de imagem.

## O que o código faz no computador

O código foi lido com IA, em sessão separada da que o escreveu, sem revisão humana. **Não foi encontrado indício de código malicioso**, o que não é garantia de segurança.

- O único endereço de rede no código é `api.anthropic.com`, e o envio só parte de **Avaliar cartas**, na janela ou na Caixa de Ferramentas, com a autorização marcada.
- Não há execução de comandos do sistema nem de código recebido de fora.
- Só apaga arquivos em pastas que ele mesmo criou.
- Do zip da carta, extrai só GeoPackage e shapefile, com limite de tamanho.

**No caminho por MCP**, o complemento do QGIS precisa permitir que o agente execute código Python, o que dá a ele o mesmo acesso que o QGIS tem ao computador. Ligue o servidor só durante o uso, e avalie só cartas de origem conhecida. A versão indicada está no [guia do agente](../agente/avaliador-de-cartas/LEIA-ME.md).

## Direitos sobre a imagem

Confira se a licença da imagem permite enviá-la a um serviço de IA e guardar os recortes. Os recortes ficam na pasta de saída, em `quadros/`. O `relatorio.html` traz só o desenho das marcas, sem a imagem de fundo.

## O que não entra neste repositório

Arquivos de vetor das cartas, imagens originais e chaves. Há um relatório de exemplo e figuras, com a [origem e a licença no README](../README.md#licença). O `.gitignore` bloqueia os formatos mais comuns.
