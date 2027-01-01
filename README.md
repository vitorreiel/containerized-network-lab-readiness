# Prontidão funcional e custo de verificação em Containerlab, KNE, netlab e Clabernetes

Este artefato refaz as Tabelas 4, 5 e 6, os resultados R1 a R5 e as duas figuras. O artigo tem seis tabelas. As Tabelas 1 a 3 apresentam trabalhos relacionados, a bancada e os estados planejados do ensaio de defeitos.

## Resumo do artigo

Uma rede emulada, com um contêiner por roteador, permite testar o roteamento sem equipamentos reais. Containerlab, KNE, netlab e Clabernetes criam essa rede com um comando, e ela parece pronta quando ele termina. Este artigo mede quanto ainda falta nesse momento e se a ferramenta que termina primeiro também entrega a rede primeiro. Em 30 pares de máquinas da AWS, uma física e uma virtual, a rede só contou como pronta quando um roteador alcançou o outro. Em todas as ferramentas, o comando terminou segundos antes disso. O Clabernetes terminou primeiro e entregou a rede por último em 29 dos 30 pares nas virtuais e em 28 nas físicas. Nas virtuais, as medianas foram 0,06 s e 17,8 s. Confiar no fim do comando pode levar a erro.

# Estrutura do readme.md

- `dados/` contém os registros reduzidos das 30 duplas. Os tempos são relativos a cada medição, em nanossegundos. Campos vazios indicam ausência na origem e `inf` indica limite superior desconhecido. Os registros de recursos trazem CPU ocupada em centésimos de segundo e memória disponível em KiB.
- `programas/` contém os cálculos e os arquivos para gerar as figuras.
- `referencia/` contém as tabelas, figuras e demais saídas usadas para conferência.
- `reanalisar.py` é o programa de entrada. [CITATION.cff](CITATION.cff) identifica a versão para citação.

# Selos Considerados

Disponíveis, Funcionais, Sustentáveis e Experimentos Reprodutíveis.

# Informações básicas

Para a reprodução em Linux, reserve um núcleo de CPU, 2 GiB de memória e 200 MiB livres para o pacote, os arquivos temporários e as saídas. A análise textual leva alguns minutos em um computador de uso geral.

# Dependências

Use Git, Python 3.13 com a biblioteca padrão e `sha256sum`. Para a figura das etapas, instale Matplotlib 3.11.2 (`python3 -m pip install matplotlib==3.11.2` em um ambiente virtual) e a fonte Lato 2.015. Para o diagrama dos marcos, use TeX Live com `pdflatex` e TikZ/PGF. Os estilos e ícones utilizados já estão no pacote.

# Preocupações com segurança

A reanálise funciona com uma conta comum e pode ser executada offline depois do download. O programa usa arquivos reduzidos e grava em uma pasta temporária e na pasta de saída escolhida. A execução da bancada original e a extração dos sinais dos registros completos ficam fora do pacote. Os comandos do README dispensam conta na nuvem e credenciais.

# Instalação

```sh
git clone --branch v1.0.1 https://github.com/vitorreiel/containerized-network-lab-readiness.git
cd containerized-network-lab-readiness
python3 --version
sha256sum -c SHA256SUMS
```

Verifique a versão do Python e que todos os arquivos do manifesto foram confirmados. Para uma cópia fornecida para avaliação, execute as duas últimas linhas na pasta extraída.

# Teste mínimo

```sh
python3 -B -c 'import json; from pathlib import Path; s=json.loads(Path("dados/serie.json").read_bytes()); assert len(set(s["duplas"])) == 30 and s["rodadas"] == 24; print("30 duplas, 24 rodadas")'
```

Espere `30 duplas, 24 rodadas`.

# Experimentos

Execute a partir da raiz. Use uma pasta de saída nova, fora do repositório. As reivindicações abaixo usam essa mesma execução, os recursos indicados em Informações básicas e os dados fornecidos, sem editar arquivos de configuração.

```sh
python3 -B reanalisar.py ../p34-saida
```

O programa compara as saídas textuais com as referências e retorna código diferente de zero se houver divergências. Na análise do atraso do medidor, a comparação permite mudanças na ordem dos campos e ignora a linha de controle `cod 0`. O arquivo `confere_v2.txt` e as referências `s2.txt` e `s3.txt` servem para inspeção. A sensibilidade ao atraso do medidor é descritiva e foi calculada após a coleta.

## Reivindicação #1 — Retorno e prontidão (R1)

Compare `resultados/r1.tex` e `tab/tempos.tex` com os arquivos de mesmo caminho em `referencia/`. A Tabela 4 usa `tab/tempos.tex`, com tempos até o retorno, até a rede pronta e entre os dois.

## Reivindicação #2 — Tempos por etapa e comparações pareadas (R2)

Confira `resultados/resultados.json`, `resultados/etapas.tex` e `tab/testes.tex`. O último fornece os testes pareados discutidos no artigo. Para a Figura 2, compare `../p34-saida/fig/etapas.pdf`, gerada quando Matplotlib e Lato estão instalados, com `referencia/fig/etapas.pdf`. As barras mostram os tempos medianos de retorno, configuração e confirmação.

## Reivindicação #3 — Consultas separadas e agrupadas (R3)

Compare `resultados/r3.tex` e `tab/consultas.tex` com as referências. A Tabela 5 usa `tab/consultas.tex`, com o tempo mediano de uma passagem por todos os roteadores.

## Reivindicação #4 — CPU e memória (R4)

Compare `resultados/r4.tex` e `tab/consumo.tex` com as referências. A Tabela 6 usa `tab/consumo.tex`, com CPU acumulada e pico amostrado de memória até a rede pronta.

## Reivindicação #5 — Defeitos planejados (R5)

Compare `resultados/r5.tex` com a referência. O arquivo reúne os sinais observados para os estados planejados da Tabela 3 e sustenta a seção sobre os defeitos que cada sinal revela.

## Reivindicação #6 — Diagrama dos marcos (Figura 1)

Depois da reanálise, execute da raiz do repositório e compare `../p34-saida/fig/marcos.pdf` com `referencia/fig/marcos.pdf`. O diagrama mostra os marcos usados para separar os tempos medidos.

```sh
(cd programas && TEXINPUTS="figuras/estilos:" pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../../p34-saida/fig marcos.tex)
```

# LICENSE

Veja [LICENSE](LICENSE) para os termos dos dados, do código e das figuras.
