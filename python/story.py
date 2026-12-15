"""Build the standalone story and a Tableau workbook with four summary sheets."""
import csv, json, zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

root = Path(__file__).resolve().parents[1]
out = root / 'docs'
data = root / 'data/processed'
def read(name):
    with (data / name).open(encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)

zones = {z['LocationID']:z for z in read('zones.csv')}
years = ['All', *map(str, range(2019, 2024))]
groups = ['Low','Medium','High']
hours = [*range(20,24), *range(8)]
labels = ['8 PM','9 PM','10 PM','11 PM','12 AM','1 AM','2 AM','3 AM','4 AM','5 AM','6 AM','7 AM']
counts = Counter()
for row in read('cube.csv'):
    h = int(row['hour'])
    if h in hours:
        for y in ['All',row['year']]:
            for g in ['All', zones[row['LocationID']]['cohort']]:
                counts[y,g,h] += int(row['n'])
def series(y,g):
    return [counts[y,g,h] for h in hours]
def windows(y,g):
    a = series(y,g)
    return [sum(a[i:i+4]) for i in (0,4,8)]
def change(y,g):
    a,b,_ = windows(y,g)
    return round(100*(b/a-1),1)
for ref in json.loads((data/'findings.json').read_text()):
    assert windows('All',ref['cohort']) == [ref[k] for k in ('early','midnight','closing')]
assert [z['zone'] for z in zones.values() if z['cohort']=='High'] == ['Upper West Side South']
assert all(series(y,'All')[4]>series(y,'All')[3] and change(y,'All')<0 for y in years)
payload = {y:[series(y,g) for g in ['All',*groups]] for y in years}
(out/'midnight.html').write_text((root/'python/story.html').read_text().replace('__DATA__',json.dumps(payload)))
charts = [
 ('01 Midnight','The midnight hour records 15% more complaints than 11 PM','Hour','Complaints',list(zip(labels, series('All','All')))),
 ('02 Four hours','Across four hours, complaints fall 33.9% after midnight','Window','Complaints',list(zip(['8 PM to midnight','Midnight to 4 AM','4 AM to 8 AM'],windows('All','All')))),
 ('03 Five years','Every year shows a decline after midnight','Year label','Decline in percent',[(y,-change(y,'All')) for y in years[1:]]),
 ('04 Venue groups','The smallest decline comes from a single zone','Observed venues','Decline in percent',list(zip(['Low (245 zones)','Medium (13 zones)','High (Upper West Side South only)'],[-change('All',g) for g in groups])))]
sources, sheets, views = [],[],[]
def add_file(pack, path, contents):
    # Use stable ZIP timestamps so rebuilding leaves the Git tree clean.
    pack.writestr(zipfile.ZipInfo(path), contents, compress_type=zipfile.ZIP_DEFLATED)


with zipfile.ZipFile(out/'Midnight.twbx','w') as pack:
    for i,(name,title,x,m,rows) in enumerate(charts,1):
        ds = f'textscan.story{i}'
        fname = f'chart{i}.csv'
        values = [f'{j:02}  {s}' for j,(s,v) in enumerate(rows,1)]
        add_file(pack, 'Data/'+fname, f'{x},{m}\n'+''.join(f'{s},{v}\n' for s,(_,v) in zip(values,rows)))
        typ = 'integer' if i<3 else 'real'
        cols = f"""<column datatype="string" name="[{x}]" role="dimension" type="nominal"/>
        <column datatype="{typ}" name="[{m}]" role="measure" type="quantitative"/>"""
        sources.append(f"""<datasource caption="{name}" inline="true" name="{ds}" version="10.5">
        <connection class="textscan" directory="Data" filename="{fname}" password="" server="">
        <relation name="chart{i}" table="[{fname}]" type="table">
        <columns header="yes" separator="," character-set="UTF-8">
        <column datatype="string" name="{x}" ordinal="0"/><column datatype="{typ}" name="{m}" ordinal="1"/>
        </columns></relation></connection>{cols}</datasource>""")
        sheets.append(f"""<worksheet name="{name}"><layout-options><title><formatted-text><run bold="true" fontsize="16">{escape(title)}</run></formatted-text></title></layout-options>
        <table><view><datasources><datasource caption="{name}" name="{ds}"/></datasources>
        <datasource-dependencies datasource="{ds}">{cols}
        <column-instance column="[{x}]" derivation="None" name="[none:{x}:nk]" pivot="key" type="nominal"/>
        <column-instance column="[{m}]" derivation="Sum" name="[sum:{m}:qk]" pivot="key" type="quantitative"/>
        </datasource-dependencies><aggregation value="true"/></view>
        <style/><panes><pane selection-relaxation-option="selection-relaxation-allow"><view><breakdown value="auto"/></view><mark class="Bar"/>
        <style><style-rule element="mark"><format attr="mark-color" value="#137F82"/><format attr="mark-labels-show" value="true"/></style-rule></style>
        </pane></panes><rows>[{ds}].[none:{x}:nk]</rows><cols>[{ds}].[sum:{m}:qk]</cols></table></worksheet>""")
        views.append(f'<window class="worksheet" name="{name}"><viewpoints><viewpoint name="{name}"><zoom type="entire-view"/></viewpoint></viewpoints></window>')
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<workbook original-version="10.5" version="10.5" xmlns:user="http://www.tableausoftware.com/xml/user">
<datasources>{''.join(sources)}</datasources><worksheets>{''.join(sheets)}</worksheets><windows>{''.join(views)}</windows></workbook>"""
    ET.fromstring(xml)
    add_file(pack, 'Midnight.twb',xml)
