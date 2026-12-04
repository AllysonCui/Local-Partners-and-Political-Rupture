"""Figures 1-4 and A1 of the paper, drawn from the estimation outputs in the journal's format
(single column, 84 mm wide; sans-serif lettering, 6.5-8 pt; lines 0.5-0.75 pt; black only, no tints).
Reads russia_analysis/tables/revenue_index_paths_resolved.csv and long_event.csv,
other_countries_analysis/tables/poland_czechia_romania/real_revenue_indices.csv and event_coefficients.csv,
and raw_data/other_countries/cpi_annual.csv. Writes paper_figures/Figure1 ... FigureA1 (.pdf, .eps, .png)."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

D = Path(__file__).resolve().parents[1]
RT = D / 'russia_analysis/tables'
OT = D / 'other_countries_analysis/tables/poland_czechia_romania'
OUT = D / 'paper_figures'
OUT.mkdir(exist_ok=True)

MM = 1 / 25.4
COL = 84 * MM
K = 'black'
plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'Liberation Sans', 'DejaVu Sans'],
    'font.size': 7, 'axes.linewidth': 0.5, 'axes.labelsize': 7, 'axes.titlesize': 7, 'legend.fontsize': 7,
    'xtick.labelsize': 6.5, 'ytick.labelsize': 6.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5,
    'xtick.minor.width': 0.5, 'xtick.major.size': 2.5, 'ytick.major.size': 2.5, 'xtick.minor.size': 1.5,
    'lines.linewidth': 0.75, 'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False,
    'pdf.fonttype': 42, 'ps.fonttype': 42})
CO = dict(color=K, ls='-', marker='o', ms=3, mfc=K, mew=0.75, lw=0.75, label='Co-owned')
WF = dict(color=K, ls=(0, (3, 1.5)), marker='o', ms=3, mfc='white', mew=0.75, lw=0.75, label='Wholly foreign-owned')
DOT = dict(color=K, lw=0.5, ls=(0, (1, 1.5)))
HOSTS = {'RU': 'Russia', 'PL': 'Poland', 'CZ': 'Czechia', 'RO': 'Romania'}


def panel_title(ax, letter, text):
    ax.text(0, 1.04, letter, transform=ax.transAxes, fontsize=8, fontweight='bold', va='bottom', ha='left')
    ax.text(0.09, 1.04, text, transform=ax.transAxes, fontsize=7, va='bottom', ha='left')


def bars(ax, x, lo, hi, ls='-', cap=0.09):
    ax.vlines(x, lo, hi, color=K, lw=0.6, linestyles=ls)
    ax.hlines(np.r_[lo, hi], np.r_[x, x] - cap, np.r_[x, x] + cap, color=K, lw=0.6)


def save(fig, name):
    for ext in ('pdf', 'eps'):
        fig.savefig(OUT / f'{name}.{ext}')
    fig.savefig(OUT / f'{name}.png', dpi=1200)
    plt.close(fig)


def pct(v):
    return 100 * np.expm1(np.asarray(v, dtype=float))


# Figure 1: the argument
fig = plt.figure(figsize=(COL, 52 * MM))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 84); ax.set_ylim(0, 52); ax.axis('off')
for x, y, w, h, t in [(0.5, 19, 21, 14, 'Local\nco-ownership\nbefore the\nrupture'), (62.5, 19, 21, 14, 'Revenue\nretained after\nthe rupture'),
                      (25, 41, 34, 10.5, 'Dependence on\nresources supplied\nthrough the parent'),
                      (25, 0.5, 34, 10.5, 'Severity of the break\nin ties to the\nforeign parent')]:
    ax.add_patch(Rectangle((x, y), w, h, fill=False, lw=0.75, ec=K))
    ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', linespacing=1.15)
arrow = dict(arrowstyle='-|>', lw=0.75, color=K, mutation_scale=6, shrinkA=0, shrinkB=0)
ax.annotate('', xy=(62.5, 26), xytext=(21.5, 26), arrowprops=arrow)
ax.annotate('', xy=(42, 26.6), xytext=(42, 41), arrowprops=arrow)
ax.annotate('', xy=(42, 25.4), xytext=(42, 11), arrowprops=arrow)
ax.text(30, 27.2, 'H1 (+)', ha='center', va='bottom')
ax.text(43.2, 34, 'H2 (+)', ha='left', va='center')
ax.text(43.2, 18, 'H3 (+)', ha='left', va='center')
save(fig, 'Figure1')

# Figure 2: median revenue index, Russian companies with revenue above zero in every year 2018-2024
idx = pd.read_csv(RT / 'revenue_index_paths_resolved.csv')
cpi = pd.read_csv(D / 'raw_data/other_countries/cpi_annual.csv')
cpi = cpi[cpi.host.eq('RU')].set_index('year').cpi_2021
years = np.arange(2018, 2025)
fig, axs = plt.subplots(2, 2, figsize=(COL, 92 * MM), sharey=True)
panels = [('a', 'all', False, 'All comparison companies'), ('b', 'stayers', False, 'Foreign parent remained'),
          ('c', 'all', True, 'All comparison companies'), ('d', 'stayers', True, 'Foreign parent remained')]
for ax, (letter, sample, real, title) in zip(axs.flat, panels):
    ax.axhline(100, **DOT); ax.axvline(2021, **DOT)
    for owned, style in ((1, CO), (0, WF)):
        z = idx[idx['sample'].eq(sample) & idx.owned.eq(owned)].set_index('year').reindex(years)
        y = z['median'] / cpi.reindex(years).values if real else z['median']
        ax.plot(years, y, **style)
    ax.set_xticks([2018, 2020, 2022, 2024]); ax.set_xticks(years, minor=True); ax.set_xlim(2017.6, 2024.4)
    ax.set_ylim(55, 122); ax.set_yticks(range(60, 121, 10))
    panel_title(ax, letter, title)
axs[0, 0].set_ylabel('Revenue index, nominal rubles'); axs[1, 0].set_ylabel('Revenue index, 2021 prices')
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=2, bbox_to_anchor=(0.5, 0), handlelength=2.4, columnspacing=1.5)
fig.subplots_adjust(left=0.14, right=0.98, top=0.95, bottom=0.12, hspace=0.38, wspace=0.12)
save(fig, 'Figure2')

# Figure 3: annual co-ownership coefficients relative to 2021, Russia, 2013-2024
le = pd.read_csv(RT / 'long_event.csv')
years = np.arange(2013, 2025)
fig, ax = plt.subplots(figsize=(COL, 62 * MM))
ax.axhline(0, color=K, lw=0.5, ls=(0, (3, 2))); ax.axvline(2021.5, **DOT)
for sample, dx, marker, mfc, ls, label in [('all', -0.14, 'o', K, '-', 'Companies with revenue in 2021, prewar size effects'),
                                          ('stayers', 0.14, '^', 'white', (0, (3, 1.5)), 'Foreign parent remained')]:
    z = le[le['sample'].eq(sample)].set_index('year').reindex(years)
    z.loc[2021, ['b', 'lo', 'hi']] = 0
    x = years + dx
    m = years != 2021
    bars(ax, x[m], pct(z.lo[m]), pct(z.hi[m]), ls=ls)
    ax.plot(x, pct(z.b), color=K, ls=ls, lw=0.75, marker=marker, ms=3 if marker == 'o' else 3.4, mfc=mfc, mew=0.75, label=label)
ax.set_xticks(range(2013, 2025, 2)); ax.set_xticks(years, minor=True); ax.set_xlim(2012.5, 2024.5)
ax.set_ylim(-30, 62); ax.set_yticks(range(-20, 61, 20))
ax.set_ylabel('Revenue differential (percent)'); ax.set_xlabel('Year (2021 set to zero)')
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=1, handlelength=2.6)
fig.subplots_adjust(left=0.14, right=0.98, top=0.97, bottom=0.33)
save(fig, 'Figure3')

# Figure 4: median real revenue index in four economies, companies with revenue above zero in every year 2021-2024
ri = pd.read_csv(OT / 'real_revenue_indices.csv')
years = np.arange(2021, 2025)
fig, axs = plt.subplots(2, 2, figsize=(COL, 80 * MM), sharey=True)
for ax, letter, (host, name) in zip(axs.flat, 'abcd', HOSTS.items()):
    ax.axhline(100, **DOT)
    for owned, style in ((1, CO), (0, WF)):
        z = ri[ri.host.eq(host) & ri.owned.eq(owned)].set_index('year').reindex(years)
        ax.plot(years, z.median_real, **style)
    ax.set_xticks(years); ax.set_xlim(2020.7, 2024.3); ax.set_ylim(66, 106); ax.set_yticks([70, 80, 90, 100])
    panel_title(ax, letter, name)
for a in axs[:, 0]:
    a.set_ylabel('Median real index\n(own 2021 = 100)')
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=2, bbox_to_anchor=(0.5, 0), handlelength=2.4, columnspacing=1.5)
fig.subplots_adjust(left=0.17, right=0.98, top=0.94, bottom=0.155, hspace=0.45, wspace=0.12)
save(fig, 'Figure4')

# Figure A1: annual co-owned differentials relative to 2021 in four economies, model with prewar size effects
ev = pd.read_csv(OT / 'event_coefficients.csv')
ev = ev[ev.spec.eq('size')]
years = np.arange(2018, 2025)
fig, axs = plt.subplots(2, 2, figsize=(COL, 80 * MM))
for ax, letter, (host, name) in zip(axs.flat, 'abcd', HOSTS.items()):
    z = ev[ev.host.eq(host)].set_index('year').reindex(years)
    m = years != 2021
    ax.axhline(0, color=K, lw=0.5, ls=(0, (3, 2))); ax.axvline(2021.5, **DOT)
    bars(ax, years[m], z.lo[m], z.hi[m], cap=0.15)
    ax.plot(years, z.b, ls='none', marker='o', ms=3, color=K)
    ax.set_xticks([2018, 2020, 2022, 2024]); ax.set_xticks(years, minor=True); ax.set_xlim(2017.5, 2024.5)
    if host == 'RU':
        ax.set_ylim(-0.18, 0.35); ax.set_yticks([-0.1, 0, 0.1, 0.2, 0.3])
    else:
        ax.set_ylim(-0.36, 0.14); ax.set_yticks([-0.3, -0.2, -0.1, 0, 0.1])
    lo, hi = np.nanmin(z.lo), np.nanmax(z.hi)
    assert ax.get_ylim()[0] <= lo and hi <= ax.get_ylim()[1], f'{host}: interval outside the axis range'
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:.1f}'.replace('-', '−')))
    panel_title(ax, letter, name)
for a in axs[:, 0]:
    a.set_ylabel('Differential (log points)')
fig.subplots_adjust(left=0.15, right=0.98, top=0.94, bottom=0.07, hspace=0.42, wspace=0.32)
save(fig, 'FigureA1')
print('Figures written to', OUT)
