# Prontidão funcional e custo de verificação em Containerlab, KNE, netlab e Clabernetes

Este artefato recompõe as quatro tabelas e os resultados R1 a R5 do PDF v5 (SHA-256 `c0d69577869d8fe4d8dbdc2a4b14cf45e263785c2e81665cb9da87029c07e761`). O estudo comparou as quatro ferramentas em 30 duplas independentes de máquinas físicas e virtuais.

## Instalação e teste mínimo

Use Git, Python 3.13 e `sha256sum`. Após obter a cópia, a análise principal funciona offline, só com a biblioteca padrão e sem privilégios administrativos.

```sh
git clone https://github.com/vitorreiel/containerized-network-lab-readiness.git
cd containerized-network-lab-readiness
python3 --version
sha256sum -c SHA256SUMS
python3 -B -c 'import json; from pathlib import Path; s=json.loads(Path("dados/serie.json").read_bytes()); assert len(set(s["duplas"])) == 30 and s["rodadas"] == 24; print("30 duplas, 24 rodadas")'
```

## Reproduzir a análise

Use uma pasta de saída nova, fora do repositório.

```sh
python3 -B reanalisar.py ../p34-saida
```

A análise compara as saídas textuais geradas com as referências e termina com código diferente de zero se encontrar divergências. Em `atraso/`, a ordem dos campos e a linha de controle `cod 0` ficam fora da comparação. `confere_v2.txt` é gerado para inspeção. `s2.txt` e `s3.txt` são trechos de referência para leitura.

| Resultado | Arquivos gerados em `../p34-saida/` |
| --- | --- |
| R1 · Retorno e prontidão | `resultados/r1.tex`, `tab/tempos.tex` |
| R2 · Tempos por etapa e comparações pareadas | `resultados/resultados.json`, `resultados/etapas.tex`, `tab/testes.tex` |
| R3 · Consultas separadas e agrupadas | `resultados/r3.tex`, `tab/consultas.tex` |
| R4 · CPU e memória | `resultados/r4.tex`, `tab/consumo.tex` |
| R5 · Defeitos planejados | `resultados/r5.tex` |

## Figuras

A figura das etapas é produzida no mesmo comando quando Matplotlib 3.11.2 e a fonte Lato estão disponíveis. Compare `../p34-saida/fig/etapas.pdf` com `referencia/fig/etapas.pdf`. A figura dos marcos é um diagrama LaTeX. Com TeX Live e TikZ instalados, use o comando abaixo a partir da raiz para gerá-la e compare-a com `referencia/fig/marcos.pdf`.

```sh
mkdir -p ../p34-saida/fig
(cd programas && TEXINPUTS="figuras/estilos:" pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../../p34-saida/fig marcos.tex)
```

## Dados e escopo

`dados/` contém a entrada reduzida das 30 duplas. Os tempos são relativos a cada medição, em nanossegundos. Campos vazios indicam ausência na origem e `inf` indica limite superior desconhecido. Criações, comandos e consultas contêm somente intervalos, classificações e identificadores experimentais. Recursos contêm CPU ocupada em centésimos de segundo e memória disponível em KiB.

A análise começa com os sinais, situações e limites já extraídos na coleta. O levantamento original dos sinais e a execução da bancada ficam fora deste artefato. A sensibilidade ao atraso do medidor é descritiva e posterior à coleta.

Use [CITATION.cff](CITATION.cff) para citar a revisão reproduzida. Consulte [LICENSE](LICENSE) para os termos dos dados, do código e das figuras.
