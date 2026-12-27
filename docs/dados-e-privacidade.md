# Dados e privacidade

## O que sai do computador

| Caminho | O que é enviado | Para onde |
|---|---|---|
| API da Anthropic | recortes da imagem, com e sem os vetores desenhados; etiqueta, tipo e tamanho de cada feição; escala | `api.anthropic.com` |
| Agente já conectado ou ligado por MCP | o plugin não envia nada, mas o agente lê os recortes; em um agente na nuvem, como o Claude, eles saem do computador | verifique com o fornecedor dele |

Pela API **não** são enviados o arquivo da carta, o nome dela, as coordenadas, a data dos vetores nem os atributos além do tipo. Ainda assim, a imagem pode permitir reconhecer o lugar.

Se a imagem atual for um WMS ou XYZ, o servidor dela também recebe os pedidos das áreas das cartas.

**O modelo padrão, Claude Opus 5.6, exige que a Anthropic retenha os dados por 30 dias.** Não use material restrito ou não público sem autorização. O envio só começa depois de marcar a autorização na janela e confirmar o número de perguntas e o custo.

## Chave da API

A chave digitada é guardada cifrada no cofre de senhas do QGIS. Não é gravada na pasta de saída nem no projeto. Nunca ponha uma chave em arquivo deste repositório.

## O que o código faz no computador

Leitura do código da 0.2.0 em 27/12/2026 (feita com IA, em sessão separada da que o escreveu). Não foi encontrado indício de código malicioso:

- o único endereço de rede no código é `api.anthropic.com`, e o envio só parte do botão **Avaliar cartas**;
- não há execução de comandos do sistema nem de código recebido de fora;
- grava e apaga arquivos só dentro da pasta de saída escolhida;
- do zip da carta, extrai só GeoPackage e shapefile.

Isso não é garantia de segurança. **No caminho por MCP**, o complemento do QGIS precisa permitir que o agente execute código Python, o que dá a ele o mesmo acesso que o QGIS tem ao computador. Esse complemento é de terceiros e não foi analisado.

## Direitos sobre a imagem

Confira se a licença da imagem permite enviá-la a um serviço de IA e guardar os recortes. Os recortes ficam na pasta de saída, em `quadros/`. O `relatorio.html` traz só o desenho das marcas, sem a imagem de fundo.

## O que não entra neste repositório

Arquivos de vetor das cartas, imagens originais e chaves. Há um relatório de exemplo e figuras, com a [origem e a licença no README](../README.md#licença). O `.gitignore` bloqueia os formatos mais comuns.
