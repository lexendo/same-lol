import json
import re
from collections import Counter
from datetime import time
from pathlib import Path
from urllib.parse import urlsplit

from openpyxl import load_workbook


def clean(value):
    if value is None:
        return ''
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return re.sub(r'[\u2066-\u2069]', '', str(value)).strip()


def account_urls(cell):
    value = clean(cell.value)
    if cell.hyperlink and cell.hyperlink.target and not value.startswith(('https://', 'http://')):
        value = cell.hyperlink.target
    links = re.findall(r'(?:https?://|(?:www\.)?lolpros\.gg/)[^\s]+', value)
    return [link if link.startswith(('https://', 'http://')) else 'https://' + link for link in links]


def account_region(url):
    parts = urlsplit(url)
    regions = {'euw': 'EUW', 'euw1': 'EUW', 'eune': 'EUNE', 'eun1': 'EUNE', 'eun': 'EUNE'}
    for segment in parts.path.lower().split('/'):
        if segment in regions:
            return regions[segment]
    return 'Neurčený'


source = load_workbook('source.xlsx', data_only=True)
scouting = source['LoL - Scouting']
stage = source['LoL - Group Stage']

matches = [[v.strftime('%H:%M') if isinstance(v, time) else v for v in row] for row in stage.values]

groups = {}
for row in stage.values:
    if clean(row[0]).startswith('Skupina '):
        group = row[0][-1]
    if row[0] == 'Tímy':
        groups[group] = tuple(row[1:row.index('Skóre')])

teams = {}
roles = {'TOP', 'JNG', 'MID', 'ADC', 'SUPP'}
for row in scouting.iter_rows(min_col=1, max_col=8):
    if row[0].value != 'Position':
        continue
    header = clean(scouting.cell(row[0].row - 1, 1).value)
    code = header.rsplit('(', 1)[-1].removesuffix(')')
    name = header.rsplit(' (', 1)[0].split(' - ', 1)[0]
    players = []
    first = row[0].row + 1
    for player in scouting.iter_rows(min_row=first, max_row=first + 6, max_col=8):
        role = clean(player[0].value)
        nick = clean(player[2].value)
        urls = list(dict.fromkeys(url for cell in player[6:8] for url in account_urls(cell)))
        if nick or urls or role in roles:
            players.append({'role': role, 'nick': nick, 'accounts': [{'url': url, 'region': account_region(url)} for url in urls]})
    teams[code] = {'name': name, 'code': code, 'players': players}

assert set(groups) == set('ABCDEF')
assert len(teams) == sum(map(len, groups.values()))
assert set(teams) == {code for codes in groups.values() for code in codes}
result = {group: [teams[code] for code in codes] for group, codes in groups.items()}
Path('matches.json').write_text(json.dumps(matches, ensure_ascii=True, indent=2))
Path('rosters.json').write_text(json.dumps(result, indent=2, ensure_ascii=True))
accounts = {account['url'] for team in teams.values() for player in team['players'] for account in player['accounts']}
print('Groups:', {group: len(codes) for group, codes in groups.items()})
print('Roster slots:', sum(len(team['players']) for team in teams.values()))
print('Accounts by domain:', Counter(urlsplit(url).netloc for url in accounts))
print('Accounts by server in the source:', Counter(ascii(account_region(url)) for url in accounts))
