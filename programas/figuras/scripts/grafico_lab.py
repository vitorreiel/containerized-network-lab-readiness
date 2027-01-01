"""Peças dos gráficos do laboratório: estilo, boxplot aprovado e gravação com conferência.

    import sys; sys.path.insert(0, "<skill>/scripts")
    from grafico_lab import CORES, estilo, boxplot, salvar
"""
from pathlib import Path

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.cbook import boxplot_stats

ESTILO = Path(__file__).resolve().parents[1] / "estilos" / "grafico.mplstyle"
TINTA = "#14202A"
# preenchimento e contorno (o contorno é a mesma cor, mais escura)
CORES = {
    "azul": ("#3898EF", "#125497"),
    "verde": ("#14BEAA", "#00695E"),
    "laranja": ("#FFAD43", "#964800"),
    "coral": ("#F47C5D", "#8E2A12"),
}


def estilo() -> None:
    """Liga o estilo. Falha se a Lato não estiver instalada, em vez de trocar de fonte calada."""
    for f in font_manager.findSystemFonts():
        if Path(f).name in ("Lato-Regular.ttf", "Lato-Bold.ttf"):
            font_manager.fontManager.addfont(f)
    font_manager.findfont("Lato", fallback_to_default=False)
    plt.style.use(ESTILO)


def _separar(ax, x, valores, st, passo=3.65):
    """Afasta para os lados, em pontos tipográficos, só os extremos que se cobririam. O valor em Y não muda."""
    ux, uy = (ax.transData.transform((1, 1)) - ax.transData.transform((0, 0))) * 72 / ax.figure.dpi
    postos = []
    for v in sorted(valores, key=lambda v: -abs(v - st["med"])):
        for k in range(200):
            d = ((k + 1) // 2) * (-1 if k % 2 else 1) * passo
            if abs(d) < .09 * ux + 2.2 and min(abs(v - st[w]) for w in ("whislo", "whishi")) * uy < 2.2:
                continue
            if all(np.hypot(d - a, (v - b) * uy) >= passo - 1e-6 for a, b in postos):
                break
        postos.append((d, v))
    if postos and max(abs(d) for d, _ in postos) > .45 * ux:
        raise ValueError("extremos demais para a largura da caixa: baixe passo e diametro ou use CDF")
    return [x + d / ux for d, _ in postos], [v for _, v in postos]


def boxplot(ax, grupos, cores, passo=3.65, diametro=2.5, contorno=.8, mediana=1.15):
    """Boxplot vertical aprovado. grupos: {rótulo: valores}; cores: [(preenchimento, contorno), ...].

    Defina ax.set_ylim ANTES de chamar. Caixa: quartis. Bigode: 1,5 x IQR. Círculo: valor fora do bigode.
    Muitos extremos próximos: baixe passo (distância, em pt) até 3,1 e diametro até 2,1.
    Caixas muito finas: contorno=.5 e mediana=.8 deixam a cor aparecer; use em todos os painéis.
    """
    ax.set_xlim(.5, len(grupos) + .5)
    ax.set_xticks(range(1, len(grupos) + 1), list(grupos))
    ax.tick_params(axis="x", length=0, pad=5)
    y0, y1 = ax.get_ylim()
    for i, (valores, (cor, borda)) in enumerate(zip(grupos.values(), cores, strict=True), 1):
        v = np.asarray(valores, float)
        if not np.isfinite(v).all():
            raise ValueError("há valor ausente ou infinito nos dados")
        if v.min() < y0 or v.max() > y1:
            raise ValueError(f"o eixo Y ({y0} a {y1}) corta valores ({v.min()} a {v.max()})")
        st = boxplot_stats(v, whis=1.5)[0]
        traco = dict(color=borda, linewidth=contorno)
        ax.bxp([st], positions=[i], widths=.8, capwidths=.18, patch_artist=True, manage_ticks=False,
               showfliers=False, whiskerprops=traco, capprops=traco,
               boxprops=dict(facecolor=cor, edgecolor=borda, linewidth=contorno),
               medianprops=dict(color=TINTA, linewidth=mediana, solid_capstyle="butt"))
        ax.scatter(*_separar(ax, i, st["fliers"], st, passo), s=diametro**2, facecolor="white", edgecolor=borda, lw=.62, zorder=4)
        print(f"n={len(v)} min={v.min():g} mediana={st['med']:g} max={v.max():g} fora={len(st['fliers'])}")


def salvar(fig, destino, largura_cm=15.0):
    """Grava o PDF no tamanho final. Recusa eixo sem título e largura errada."""
    for n, ax in enumerate(fig.axes, 1):
        if not ax.get_visible() or not ax.axison:
            continue
        falta = [e for e, t in (("X", ax.get_xlabel()), ("Y", ax.get_ylabel())) if not t.strip()]
        if falta:
            raise ValueError(f"painel {n}: falta o título do eixo {' e '.join(falta)}")
    larg = fig.get_figwidth() * 2.54
    if abs(larg - largura_cm) > .05:
        raise ValueError(f"a figura tem {larg:.2f} cm e deveria ter {largura_cm} cm")
    fig.savefig(destino, format="pdf", metadata={"Creator": None, "Producer": None, "CreationDate": None})
