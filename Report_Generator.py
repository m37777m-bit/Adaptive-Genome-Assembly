"""Create a PDF from runtime_summary.csv and optional runtime plot."""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape
import pandas as pd
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors


def create_pdf(df, stats=None, output='output/Genome_Report.pdf', plot=None):
    output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story = [Paragraph('Genome assembly performance report', styles['Title']), Spacer(1, 16)]
    story.append(Paragraph('Speedup and efficiency use the smallest tested CPU allocation as baseline. '
                           'Core-hours describe allocation cost. Contiguity metrics alone do not establish '
                           'genome completeness, accuracy, or absence of contamination.', styles['BodyText']))
    cols = ['cores', 'runs', 'runtime_minutes', 'speedup', 'efficiency_percent', 'core_hours']
    labels = ['Cores', 'Runs', 'Minutes', 'Speedup', 'Efficiency %', 'Core-hours']
    if df.empty:
        raise ValueError('No results to report')
    rows = [labels] + [[f'{v:.3f}' if isinstance(v, float) else str(v) for v in row]
                       for row in df[cols].itertuples(index=False, name=None)]
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                               ('GRID', (0, 0), (-1, -1), .5, colors.grey)]))
    story.extend([Spacer(1, 16), table])
    for key, value in (stats or {}).items():
        story.append(Paragraph(escape(f'{key}: {value}'), styles['BodyText']))
    if plot:
        story.extend([Spacer(1, 16), Image(str(plot), width=450, height=320)])
    SimpleDocTemplate(str(output)).build(story)
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    p.add_argument('--output', default='output/Genome_Report.pdf')
    p.add_argument('--plot')
    a = p.parse_args()
    try:
        print(create_pdf(pd.read_csv(a.csv), output=a.output, plot=a.plot))
    except (OSError, ValueError, KeyError) as error:
        p.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
