# Dados e leitura do painel

O arquivo é JSON UTF-8. Para decimais, um texto como `"1.25"` preserva a precisão. O desenho formata o número para português, como **1,25**. Mantenha todas as medidas na mesma unidade.

| Campo | Como preencher |
| --- | --- |
| titulo | Assunto curto no alto, até 30 caracteres. |
| pergunta, titulo_painel, titulo_resultado | Duas linhas de até 30 caracteres cada. A pergunta é obrigatória. |
| antes | Valor inicial não negativo, com até duas casas decimais. |
| sentido | Use reduzir ou aumentar. O padrão é reduzir. |
| casas | Opcional, de 0 a 2. Por padrão, a precisão vem dos próprios valores. Em contagens inteiras, como pedidos ou apps, o contador e os pontos avançam por unidades inteiras. |
| unidade | GB, ms, itens ou outra unidade curta. |
| metrica e resultado | Nome da grandeza medida e nome da variação total. Por exemplo, “Espaço ocupado” e “Espaço liberado”. |
| origem | Identifique a medição, planilha ou teste informado. Para números fictícios, escreva “Simulação”. O vídeo mostra a origem no alto. |
| itens | Uma lista de 1 a 8 objetos, cada um com nome e variação positiva. |

Para uma redução, depois = antes − soma dos itens. Para um aumento, depois = antes + soma dos itens. A porcentagem usa a magnitude da variação dividida pelo valor inicial. Quando o valor inicial é zero, mostre a mudança absoluta e as duas barras. Preserve o eixo a partir de zero e o mesmo limite em toda a comparação. Expanda o tempo do trecho se houver mais itens. A mudança percentual relativa exige cuidado em métricas que já são percentuais. Use a unidade “p.p.” para ilustrar variação em pontos percentuais e adapte o texto se necessário.

Os quatro valores da demonstração são 1,50, 1,25, 1,00 e 0,75 GB. A soma é 4,50 GB, restam 7,50 GB ocupados e a redução representa 37,5% dos 12 GB iniciais. A capacidade total do aparelho não foi informada. Apresente o espaço recuperado sem inferir a capacidade livre do aparelho.
