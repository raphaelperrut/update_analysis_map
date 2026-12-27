# Limites conhecidos

## Problemas graves da 0.1.0

Achados em revisão no dia da entrega. A correção está em andamento.

### 1. Uma feição nova pequena pode zerar um conjunto

Se a carta não tem nenhuma feição principal de um componente e a imagem mostra uma, a nota do componente é 0. Como vias e hidrografia ficam com a menor nota entre seus componentes, o conjunto inteiro vai a 0.

Exemplo: 300 km de drenagem conferindo, mais uma represa nova de 1 ha, dão **hidrografia 0,00, "atualizar"**. Com os outros quatro conjuntos em 1,00, a nota da carta cai de 1,00 para 0,80.

**Até a correção:** quando um conjunto der 0, abra o relatório e veja se a coluna "Na carta (T)" está em zero.

### 2. Em 1:100.000 a IA vê pouca resolução

Cada quadro tem 1.512 pixels de lado, o que dá cerca de 10,2 m por pixel em 1:100.000. Uma estrada de terra de 5 m ocupa meio pixel, e a IA pode dizer que ela não existe quando só não dá para vê-la. Isso aconteceu no teste: de 18 pontos marcados "não existe" e revistos com zoom maior, a estrada estava bem visível em 3 e com traço fraco em outros 4.

**Até a correção:** não confie na nota de vias em 1:100.000 sem rever as marcas "não existe" no mapa.

## Limites do método

- Estrada que falta na carta é pouco percebida, o que tende a deixar a nota de vias alta demais. Veja os [resultados](resultados.md#a-ia-percebe-erros).
- Estradas e caminhos sob mata ficam "não dá para ver" e saem da conta. Se faltarem na carta, a IA não tem como notar.
- Se a carta não tem um conjunto, por exemplo vegetação, ele em geral não é avaliado e não entra na média.
- Área edificada menor que 25 mm² não conta como existente.
- Ruas novas só entram se a carta tiver malha de ruas para estimar o comprimento.
- A nota depende da imagem: resolução baixa ou imagem velha pioram a resposta.
- Os limites 0,75 e 0,90 são provisórios, sem calibração.
- A nota não é convertida em anos até a próxima atualização.

## Ainda não testado

- Windows
- API da Anthropic de verdade (só um servidor que a imita)
- WMS real
- Zip EDGV 3.0 Topo saído da produção
- Nota de uma carta 1:25.000 (com ela só foi testada a janela, com respostas simuladas)
