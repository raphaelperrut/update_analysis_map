# Dados e privacidade

## O que sai do computador

| Caminho | O que é enviado | Para onde |
|---|---|---|
| API da Anthropic | recortes da imagem, com e sem os vetores desenhados; etiqueta, tipo e tamanho de cada feição; escala | `api.anthropic.com` |
| Agente já conectado | o plugin não envia nada; o que sai depende do agente que você usa | verifique com o fornecedor dele |

Pela API **não** são enviados o arquivo da carta, o nome dela, as coordenadas, a data dos vetores nem os atributos além do tipo. Ainda assim, a imagem pode permitir reconhecer o lugar.

Se a imagem atual for um WMS ou XYZ, o servidor dela também recebe os pedidos das áreas das cartas.

**O modelo padrão, Claude Opus 5.6, exige que a Anthropic retenha os dados por 30 dias.** Não use material restrito ou não público sem autorização. O envio só começa depois de marcar a autorização na janela e confirmar o número de perguntas e o custo.

## Chave da API

A chave digitada é guardada cifrada no cofre de senhas do QGIS. Não é gravada na pasta de saída nem no projeto. Nunca ponha uma chave em arquivo deste repositório.

## Direitos sobre a imagem

Confira se a licença da imagem permite enviá-la a um serviço de IA e guardar os recortes. Os recortes ficam na pasta de saída, em `quadros/`. O `relatorio.html` traz só o desenho das marcas, sem a imagem de fundo.

## O que não entra neste repositório

Vetores de cartas, imagens originais, saídas do plugin e chaves. O `.gitignore` bloqueia os formatos mais comuns.
