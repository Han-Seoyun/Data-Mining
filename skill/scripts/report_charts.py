"""Replay five submitted Matplotlib charts using the frozen Solar labels, without the report."""
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.axes import Axes
import pandas as pd

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'skill/scripts/analysis'))
import focus_figures as focus
import expanded
import human_joint


def mental_overview(folder, labels):
    """Draw the report-sized network with legible labels at 165 mm width."""
    path = pd.read_csv(expanded.T/'expanded_paths.csv')
    disorders = ['Anxiety Disorders', 'Schizophrenia', 'Depressive Disorder', 'Bipolar Disorder']
    q = path[(path.status == 'added') & path.common_gene & path.disease.isin(disorders)]
    chemicals = ['Prallethrin', 'Piperonyl butoxide', 'Zeta-Cypermethrin',
                 'Calcium dodecylbenzenesulfonate', 'd-Phenothrin', 'Deltamethrin',
                 'Sodium dodecyl sulfate', 'Lambda-cyhalothrin',
                 'Polyoxyethylene(1,1,3,3-tetramethylbutyl) phenyl ether',
                 'Bis(2-ethylhexyl) maleate']
    genes = ['SLC6A3', 'TNF', 'COL3A1', 'NR3C1', 'CCL2', 'TP53', 'IL6']
    assert set(q.symbol) == set(genes) and set(q.chemical) == set(chemicals)
    assert len(q[['chemical_a', 'chemical_b']].drop_duplicates()) == 8
    display = {
        'Piperonyl butoxide': 'PBO',
        'Zeta-Cypermethrin': 'ζ-Cypermethrin',
        'Calcium dodecylbenzenesulfonate': 'Calcium dodecylbenzene-\nsulfonate',
        'Sodium dodecyl sulfate': 'Sodium dodecyl sulfate',
        'Lambda-cyhalothrin': 'λ-Cyhalothrin',
        'Polyoxyethylene(1,1,3,3-tetramethylbutyl) phenyl ether': 'Octylphenol ethoxylate',
        'Bis(2-ethylhexyl) maleate': 'Bis(2-ethylhexyl) maleate',
    }
    chemical_gene = set(zip(q.chemical, q.symbol))
    gene_disorder = set(zip(q.symbol, q.disease))
    fig, ax = plt.subplots(figsize=(6.5, 3.75))
    fig.subplots_adjust(left=.025, right=.985, bottom=.13, top=.76)
    ax.set(xlim=(0, 1), ylim=(-.05, 1.05)); ax.axis('off')
    ink = '#17354B'; colors = ['#006B68', '#27538B', '#843E65']
    fig.suptitle(labels['title'], y=.965, fontsize=12.5, weight='bold', color=ink)
    fig.text(.5, .865, '8 product pairs  |  10 chemicals  |  7 genes  |  4 psychiatric terms',
             ha='center', color=ink, fontsize=7.5)
    positions = {}
    for index, (items, x, color, header) in enumerate([
        (chemicals, .33, colors[0], 'CHEMICAL'),
        (genes, .58, colors[1], 'GENE'),
        (disorders, .81, colors[2], 'PSYCHIATRIC TERM')]):
        ax.text(x, 1.08, header, color=color, weight='bold',
                ha=['right', 'center', 'left'][index], fontsize=7.2)
        for row, name in enumerate(items):
            y = 1 - row/(len(items)-1)
            positions[name] = (x, y)
            if index == 1:
                ax.text(x, y, name, ha='center', va='center', color=color, weight='bold',
                        fontsize=7.3, bbox=dict(boxstyle='round,pad=.22', fc='#E9F1FB', ec=color), zorder=4)
            else:
                direction = 1 if index == 2 else -1
                ax.scatter(x, y, s=30, color=color, zorder=3)
                ax.text(x + .012*direction, y, display.get(name, name),
                        ha='left' if direction == 1 else 'right', va='center',
                        fontsize=6.7, linespacing=.9, color=ink)
    for edge_set, style, color, alpha in [
        (chemical_gene, '-', '#539A97', .58),
        (gene_disorder, '--', '#A46587', .82)]:
        for source, target in sorted(edge_set):
            x, y = positions[source]; u, v = positions[target]
            ax.plot([x, u], [y, v], lw=.65, ls=style, color=color, alpha=alpha, zorder=1)
    fig.text(.5, .055, 'Solid: chemical–gene records   |   Dashed: gene–disorder literature associations',
             ha='center', fontsize=6.8, color=ink)
    fig.savefig(folder/'mental_overview.png', dpi=320, facecolor='white')
    plt.close(fig)


def main(folder):
    labels = json.loads((HERE.parents[1]/'references/study/chart-labels.json').read_text(encoding='utf8'))
    folder.mkdir(parents=True, exist_ok=False)
    base = focus.layout

    def layout(words, size, left, gap, widths):
        height = {10: 5.6}.get(size[0], 5.55 if left == .115 else size[1])
        fig, axes = base(words, (size[0], height), left, gap, widths)
        fig.subplots_adjust(top=.75, bottom=.15)
        return fig, axes

    with patch.object(focus, 'layout', layout), patch.object(focus, 'note', lambda *args: None):
        focus.draw(folder, {k: [v['title'], v['panel_a'], v['panel_b']] for k,v in labels.items()})

    suptitle, text = Figure.suptitle, Figure.text
    mental_overview(folder, labels['mental_overview'])

    v = labels['joint_markers']
    original_title = Axes.set_title
    original_ticks = Axes.set_yticks
    def set_ticks(self, positions, labels, **kw):
        expected = v['labels'][:3] if len(positions) == 3 else v['labels'][3:]
        if [label.replace('  (', ' (') for label in labels] != expected:
            raise ValueError('Survey labels differ from the frozen sample sizes')
        return original_ticks(self, positions, expected, **kw)
    def set_title(self, title, **kw):
        return original_title(self, v['panel_a' if title.startswith('PHQ-9') else 'panel_b'], **kw)
    def set_text(self, x, y, value, **kw):
        return text(self, x, y, { .89:v['subtitle'], .025:v['note'] }.get(y, value), **kw)

    with patch.object(human_joint, 'F', folder), patch.object(Axes, 'set_title', set_title), \
         patch.object(Axes, 'set_yticks', set_ticks), \
         patch.object(Figure, 'text', set_text), patch.object(
             Figure, 'suptitle', lambda self, title, **kw: suptitle(self, v['title'], **kw)):
        human_joint.plot(pd.read_csv(expanded.T/'joint_markers.csv'))

    failed = []
    for key, meta in labels.items():
        result = hashlib.sha256((folder/(key+'.png')).read_bytes()).hexdigest()
        print(key, result == meta['sha256'])
        if result != meta['sha256']:
            failed.append(key)
    if failed:
        raise SystemExit('Review figure differences: '+', '.join(failed))


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
