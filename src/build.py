from pathlib import Path
from argparse import ArgumentParser
from datetime import datetime
from tempfile import NamedTemporaryFile
import os

source_dir = Path(__file__).resolve().parent
parser = ArgumentParser(description='Zostaví samostatné HTML turnaja.')
parser.add_argument('--data-dir', type=Path, default=source_dir)
parser.add_argument('--output', type=Path, default=source_dir.parent / 'SAME_LoL_skupiny.html')
args = parser.parse_args()
output = args.output.resolve()
os.chdir(args.data_dir)
from standings_data import *
from base64 import b64encode
import random

def encoded(file):
    return b64encode((source_dir / file).read_bytes()).decode()


metadata_path = Path('snapshot.json')
if not metadata_path.exists():
    metadata_path = Path('rank_snapshot.json')
metadata = json.loads(metadata_path.read_text(encoding='utf-8')) if metadata_path.exists() else {}

def date_label(timestamp):
    date = datetime.fromisoformat(timestamp)
    return f'<time datetime="{escape(timestamp)}">{date.day}. {date.month}. {date.year}</time>'


sheet_time = date_label(metadata.get('sheet_fetched_at', '2026-12-11'))
rank_times = {'peak': '2026-12-11', **metadata.get('rank_fetched_at', {})}
rank_sources = metadata.get('rank_sources', {})


def rank_status(mode):
    if not rank_results[mode]:
        return f'<p class="rank-status">{RANK_MODES[mode]} · údaje zatiaľ chýbajú</p>'
    if mode == 'peak' and (start := metadata.get('peak_observed_from')):
        end = metadata['peak_observed_through']
        return (f'<p class="rank-status">Sezónny peak · snapshot z {date_label(rank_times["peak"])} '
                f'a ranky pozorované cez Riot API od {date_label(start)} do {date_label(end)}</p>')
    if timestamp := rank_times.get(mode):
        source = rank_sources.get(mode, 'OP.GG')
        return f'<p class="rank-status">{RANK_MODES[mode]} · {escape(source)} · {date_label(timestamp)}</p>'
    return ''

rosters = {team['code']: render_roster(team)
           for teams_in_group in groups.values() for team in teams_in_group}
team_ranks = {mode: {team['code']: summarize(team, mode) for subset in groups.values() for team in subset}
              for mode in RANK_MODES}
strength = {}
places = {}
for mode, ranks in team_ranks.items():
    strength[mode] = {}
    for group, subset in groups.items():
        values = [average for team in subset if (average := ranks[team['code']][0]) is not None]
        strength[mode][group] = mean(values) if values else None
    ranked = sorted((group for group in groups if strength[mode][group] is not None),
                    key=strength[mode].get, reverse=True)
    places[mode] = {group: index for index, group in enumerate(ranked, 1)}

palette = dict(zip('ABCDEF', ['#64bcff','#ffad61','#f683ad','#b098ff','#51e4ba','#f3d16a']))
def mountains(group, layer):
    rand = random.Random(group + str(layer))
    heights = [[80,56,66,34,48,20,46,12,52,36,65],[67,54,74,60,55,72,48,64,39,58,45],[65,80,74,90,74,70,83,66,78,61,72]][layer]
    if group in 'ABC': heights.reverse()
    heights = [v + rand.randrange(-10,10) for v in heights]
    points=[]
    for i in range(100):
        j,r=divmod(i,10)
        value=heights[j]+r*(heights[j+1]-heights[j])/10+rand.randrange(-4,5)
        points.append(f'{i}% {value:.1f}%')
    return 'polygon(0 100%,'+','.join(points)+',100% 65%,100% 100%)'

def rank_label(avg):
    if avg is None:
        return '<span class="muted" aria-label="Rank neznámy">—</span>'
    name, _, lp = display_average(avg).partition(' · ')
    tier = name.split()[0].lower().rstrip('+')
    points = f'<small>{lp}</small>' if lp else ''
    return f'<span class="ranklabel"><i class="medal {tier}" aria-hidden="true"></i><span>{name}{points}</span></span>'


def group_place(group, mode):
    place = places[mode].get(group)
    return f'#{place}' if place is not None else ''

def group_card(g):
    order = ' '.join(f'data-{mode}-order="{places[mode].get(g, len(groups) + 1)}"' for mode in RANK_MODES)
    return f'''<label class="card {g}" {order} for="tab-{g}" tabindex="0" role="button" aria-label="Otvoriť skupinu {g}">
    <span class="scene" aria-hidden="true"><i></i><i></i><i></i></span>
    <span class="cardtitle">Skupina {g}<b>{render_modes(lambda mode: group_place(g, mode))}</b></span>
    <span class="cardrank">{render_modes(lambda mode: rank_label(strength[mode][g]))}</span></label>'''

def number(team):
    return results_by_group[team['group']][team['code']]

teams=[]
ties_by_group = {}
for group,groupteams in groups.items():
    standings, ties_by_group[group] = group_standings(results_by_group[group], fixtures_by_group[group])
    for team in groupteams:
        team['group']=group
        team['place'] = standings[team['code']]
        teams.append(team)

def row(team,view,index):
    code=team['code']
    group=team['group']
    wins,losses=number(team)
    name=escape(team['name'])
    roster, multi = rosters[code]
    roster=roster.replace('<a ','<a target="_blank" rel="noopener" ')
    identifier=f'roster-{view}-{index}'
    tag=escape(code)
    rank_data = []
    for mode in RANK_MODES:
        avg, known = team_ranks[mode][code]
        rank_data.append(f'data-{mode}-rank="{avg if avg is not None else ""}" data-{mode}-known="{known}"')
    return f'''<tbody class="entry {group}" data-name="{name}" data-code="{tag}" data-group="{group}" data-wins="{wins}" data-losses="{losses}" data-place="{team["place"]}" {' '.join(rank_data)}>
<tr class="line"><td class="idx">{index if view=='all' else team['place']}</td>
<th scope="row"><button type="button" class="expand" aria-expanded="false" aria-controls="{identifier}">
<span class="teamname">{name}</span><small>{tag if tag != name else ''}</small></button></th>
<td class="groupcell"><span class="badge">{group}</span></td>
<td>{render_modes(lambda mode: rank_label(team_ranks[mode][code][0]))}</td>
<td class="known">{render_modes(lambda mode: f'{team_ranks[mode][code][1]}/5')}</td><td class="wins">{wins}</td><td class="losses">{losses}</td>
<td class="arrow"><i></i></td></tr>
<tr class="roster" id="{identifier}" hidden><td colspan="8"><div class="inside"><div class="inhead"><h3>{name}</h3>{multi}</div>{roster}</div></td></tr></tbody>'''

def match_table(group, subset):
    names = {team['code']: escape(team['name']) for team in subset}
    fixtures = fixtures_by_group[group]
    played = sum(score is not None for _, _, score in fixtures)
    rows = []
    for first, second, score in sorted(fixtures, key=lambda match: match[2] is None):
        value = f'{score[0]}:{score[1]}' if score is not None else '<span class="muted">Bez výsledku</span>'
        rows.append(f'<tr><td>{names[first]}</td><td>{value}</td><td>{names[second]}</td></tr>')
    return f'''<details class="matches" id="matches-{group}"><summary>Zápasy skupiny {group} <span>{played}/{len(fixtures)} s výsledkom</span></summary>
    <table><thead><tr><th scope="col">Tím</th><th scope="col">Skóre</th><th scope="col">Súper</th></tr></thead>
    <tbody>{''.join(rows)}</tbody></table></details>'''


def current_order(team):
    rank = team_ranks['current'][team['code']][0]
    return (rank is None, -rank if rank is not None else 0, team['name'].casefold())


playoff_path = Path('playoff.json')
playoff = json.loads(playoff_path.read_text(encoding='utf-8')) if playoff_path.exists() else []
qualifying = ('Prvé dva tímy z každej skupiny idú priamo do hlavného pavúka. Zo šiestich tretích miest '
              'idú dva tímy priamo a štyri hrajú play-in. Víťaz zápasu #1 ide do #3 a víťaz #2 do #10.')


def bracket_slot(slot):
    if not slot or slot == 'TBD':
        return 'Bude určené'
    if slot[:1] in ('W', 'L') and slot[1:].isdigit():
        label = 'Víťaz' if slot.startswith('W') else 'Zdolaný tím'
        return f'{label} zápasu #{slot[1:]}'
    return escape(slot)


def bracket_panel():
    sections = []
    for round_data in playoff:
        series = []
        for match in round_data['series']:
            name = '#' + match['name'] if match['name'].isdigit() else match['name'].capitalize()
            date = ('Do ' if match['deadline'] else '') + match['date']
            if match['start_time']:
                date += ' · ' + match['start_time']
            teams = ''.join(f'<li>{bracket_slot(slot)}</li>' for slot in match['teams'])
            series.append(f'<li class="series"><strong>{escape(name)}</strong><small>{escape(date)}</small><ul>{teams}</ul></li>')
        sections.append(f'<section><h3>{escape(round_data["name"])}</h3><ol>{"".join(series)}</ol></section>')
    return f'''<section id="panel-playoff" class="panel playoff"><h2>Playoff</h2><p>{qualifying}</p>
<div class="bracket">{''.join(sections)}</div></section>'''


def page(view, subset):
    overview=view=='all'
    if overview:
        subset=sorted(subset,key=current_order)
        card_order = sorted(groups, key=lambda group: places['current'].get(group, len(groups) + 1))
        intro='<div class="sectionhead"><h2>Priemerný rank tímov</h2></div><div class="cards">'+''.join(map(group_card,card_order))+'</div>'
        title='Všetky tímy'
    else:
        subset=sorted(subset,key=lambda team:team['place'])
        intro=f'<div class="groupintro"><h2>Skupina {view}</h2><span class="groupcaption">Priemerný rank tímov</span><div class="groupstat">{render_modes(lambda mode: rank_label(strength[mode][view]))}</div></div>'
        title='Poradie v skupine'
    label='Poradie podľa ranku' if overview else 'Miesto v skupine'
    headings=[('place','#','idx'),('name','Tím',''),('group','Skupina','groupcell'),('rank','Priemerný rank',''),('known','Ranky','known'),('wins','Výhry','wins'),('losses','Prehry','losses')]
    headers=''
    for key,text,cls in headings:
        active=key==('rank' if overview else 'wins')
        if (key=='place' and overview) or (key=='group' and not overview):
            headers+=f'<th class="{cls}">{text}</th>'
        else:
            titletext=label if text=='#' else text
            headers+=f'''<th class="{cls}" aria-sort="{'descending' if active else 'none'}"><button data-sort="{key}" aria-label="Zoradiť podľa stĺpca {titletext}">{text}<i></i></button></th>'''
    notes=[]
    for g,issues in score_discrepancies.items():
        if overview or view==g:
            for code,total,actual in issues:
                notes.append(f'{escape(code)} {actual[0]}:{actual[1]} (v súčte {total[0]}:{total[1]})')
    note=('<p class="note">Podľa jednotlivých hier vychádza '+', '.join(notes)+'.</p>') if notes else ''
    if not overview and ties_by_group[view]:
        note += '<p class="note">Spoločné miesto označuje priebežnú remízu bez jednoznačného rozuzlenia.</p>'
    return f'''<section id="panel-{view}" class="panel {view}">
    {intro}
    <div class="sectionhead tools"><h2>{title} <small>{len(subset)}</small></h2>
    <div class="filters"><label class="search"><input type="search" placeholder="Hľadať tím alebo hráča" aria-label="Hľadať tím alebo hráča"></label>
    <select aria-label="Zoradenie tímov"><option value="rank">Rank</option><option value="wins" {'' if overview else 'selected'}>Výhry</option><option value="losses">Prehry</option><option value="name">Názov</option><option value="group">Skupina</option><option value="known">Ranky</option><option value="place">Miesto v skupine</option></select>
    <button class="direction" aria-label="Obrátiť poradie">↓</button></div>
    {'' if overview else f'<a class="match-link" href="#matches-{view}">Zápasy ↓</a>'}</div>
    <div class="grid"><table class="teams"><thead><tr>{headers}<th class="arrow"></th></tr></thead>
    {''.join(row(team,view,i) for i,team in enumerate(subset,1))}</table>
    <p class="empty" hidden>Žiadny tím ani hráč nevyhovuje vyhľadávaniu.</p></div>
    {note}
    {'' if overview else match_table(view, subset)}
    {f'<p class="note">{qualifying}</p>' if not overview and playoff else ''}</section>'''

views={'all':teams,**groups}
tabs = [*views, *(['playoff'] if playoff else [])]
controls=''.join(f'<input type="radio" name="view" class="control" id="tab-{g}" aria-controls="panel-{g}" {"checked" if g=="all" else ""}>' for g in tabs)
nav='<label for="tab-all">Prehľad</label>'+''.join(f'<label class="{g}" for="tab-{g}"><i></i><span>Skupina </span>{g}</label>' for g in groups)
if playoff:
    nav += '<label for="tab-playoff">Playoff</label>'
css=(source_dir / 'style.css').read_text(encoding='utf-8')
for g in tabs:
    css+=f'''
#tab-{g}:checked ~ main #panel-{g} {{display:block}}
#tab-{g}:checked ~ nav [for="tab-{g}"] {{color:var(--tone);border-color:currentColor}}
#tab-{g}:focus-visible ~ nav [for="tab-{g}"] {{outline:2px solid currentColor}}
'''
for g,tone in palette.items():
    css+=f'.{g}{{--tone:{tone}}}\n'
    for i in range(3):
        css+=f'.{g} .scene i:nth-child({i+1}){{clip-path:{mountains(g,i)}}}\n'
for tier in TIERS:
    name=tier.lower()
    css+=f'.{name}{{background-image:url(data:image/png;base64,{encoded(name+".png")})}}\n'
for family in ('heading','body'):
    css+=f'@font-face{{font-family:{family}face;src:url(data:font/ttf;base64,{encoded(family+".ttf")})}}\n'
panels=''.join(page(g,ts) for g,ts in views.items())
if playoff:
    panels += bracket_panel()
licenses='\n'.join((source_dir / f).read_text(encoding='utf-8') for f in ['barlow.txt','condensed.txt'])
output.parent.mkdir(exist_ok=True,parents=True)
page_html = f'''<!doctype html><html lang="sk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SAME 2026/27 · League of Legends</title>
<style>{css}</style><noscript><style>.roster[hidden]{{display:table-row!important}}.filters,.arrow,.rank-switch{{display:none}}.expand{{cursor:default}}</style></noscript></head>
<body><header><div class="wrap top">
<div class="brand"><i aria-hidden="true"></i>SAME <span>26/27</span></div>
<span class="game">League of Legends</span>
<a class="source" href="{groups_url}" target="_blank" rel="noopener">Výsledky <span>· {sheet_time}</span> ↗︎</a></div></header>
{controls}
<nav><div class="wrap tabs">{nav}</div></nav>
<main class="wrap"><fieldset class="rank-switch"><legend>Rank Solo/Duo</legend>
{''.join(f'<label><input type="radio" name="rank-mode" value="{mode}"{" checked" if mode == "current" else ""}><span>{title}</span></label>' for mode, title in RANK_MODES.items())}
</fieldset>
{render_modes(rank_status)}
{panels}
<details class="help"><summary>Ako čítať poradie a ranky</summary>
<p>Kliknutím na tím otvoríš súpisku a odkazy Multi OP.GG. Výhry a prehry sú jednotlivé hry. Pri rovnakom skóre dvoch tímov rozhoduje vyhraný vzájomný zápas. Ostatné nerozhodnuté prípady majú priebežne spoločné miesto, kým je známe rozhodnutie organizátora.</p>
<p>Prepínač mení Solo/Duo ranky vo všetkých skupinách a súpiskách. Peak sezóny 2026 vychádza z dostupného snapshotu a pozorovaných rankov. Do priemeru započítame najlepší dostupný účet každého hráča základnej zostavy na EUW alebo EUNE. Unranked a nedostupné ranky sa vynechávajú. Každý tím s dostupným priemerom má v skupine rovnakú váhu.</p>
{'<p>Pri niektorých účtoch je v režime peaku posledná doložená hodnota z predchádzajúceho snapshotu.</p>' if metadata.get('peak_has_prior_snapshot') else ''}
<p>Každá divízia má 100 bodov. Od Master 0 LP pridávame skutočné LP na spoločnej škále Master+. Poradie vychádza z presnej hodnoty. Zobrazené LP priemeru zaokrúhľujeme nadol.</p>
<a href="{groups_url}">LoL Group Stage ↗</a> · <a href="{scouting_url}">LoL Scouting ↗</a> · OP.GG · LOLPros.GG</details>
<footer class="credits" lang="en">SAME LoL is not endorsed by Riot Games and does not reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.</footer>
</main><script>{(source_dir / 'table.js').read_text(encoding='utf-8')}</script>
<!-- {licenses} --></body></html>'''
with NamedTemporaryFile(mode='w', encoding='utf-8', dir=output.parent, delete=False) as handle:
    temporary = Path(handle.name)
    handle.write(page_html)
try:
    temporary.replace(output)
finally:
    temporary.unlink(missing_ok=True)
print(output,output.stat().st_size)
