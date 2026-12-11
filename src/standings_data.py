import json
import re
from datetime import time
from html import escape
from pathlib import Path
from statistics import mean
from urllib.parse import unquote, urlencode, urlsplit
from itertools import groupby



from profile_links import opgg_url, resolve
from rank_math import MASTER_BASE, TIERS, score

linked_accounts = json.loads(Path('linked_accounts.json').read_text(encoding='utf-8'))


BADGES = {'TOP': 'Top', 'JNG': 'Jungle', 'MID': 'Mid', 'ADC': 'ADC', 'SUPP': 'Support', 'SUB': 'Sub', 'SUB/TOP': 'Sub / Top'}
STARTERS = ('TOP', 'JNG', 'MID', 'ADC', 'SUPP')
RANK_MODES = {'current': 'Aktuálny rank', 'peak': 'Sezónny peak'}
rank_results = {}
for mode, filename in {'current': 'current_ranks.json', 'peak': 'ranks.json'}.items():
    path = Path(filename)
    rank_results[mode] = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
groups = json.loads(Path('rosters.json').read_text(encoding='utf-8'))
profile_mapping = json.loads(Path('profile_mapping.json').read_text(encoding='utf-8'))
scouting_url = 'https://docs.google.com/spreadsheets/d/10jzrkCdAd4QWm_eB0nv8on32KIzzKeo1kA0YkS_4sjg/edit?gid=104258628#gid=104258628'
groups_url = 'https://docs.google.com/spreadsheets/d/10jzrkCdAd4QWm_eB0nv8on32KIzzKeo1kA0YkS_4sjg/edit?gid=547521896#gid=547521896'


def parse_score(value):
    if isinstance(value, time):
        return value.hour, value.minute
    match = re.fullmatch(r'(\d+)\s*:\s*(\d+)', str(value).strip())
    return tuple(map(int, match.groups())) if match else None


def load_standings():
    rows = json.loads(Path('matches.json').read_text(encoding='utf-8'))
    records, discrepancies, fixtures = {}, {}, {}
    for index, row in enumerate(rows):
        if not str(row[0]).startswith('Skupina '):
            continue
        group = row[0][-1]
        header = rows[index + 1]
        score_column = header.index('Skóre')
        codes = header[1:score_column]
        assert set(codes) == {team['code'] for team in groups[group]}
        matches = {}
        totals = {}
        for result_row in rows[index + 2:index + 2 + len(codes)]:
            code = result_row[0]
            totals[code] = parse_score(result_row[score_column])
            matches[code] = {opponent: parse_score(value) for opponent, value in zip(codes, result_row[1:score_column])
                             if opponent != code}
        records[group], discrepancies[group], fixtures[group] = {}, [], []
        indices = {code: index for index, code in enumerate(codes)}
        for code, results in matches.items():
            games = []
            for opponent, recorded in results.items():
                reciprocal = matches[opponent][code]
                reversed_score = reciprocal[::-1] if reciprocal else None
                assert recorded is None or reversed_score is None or recorded == reversed_score, (group, code, opponent)
                game = recorded or reversed_score
                assert game is None or game in ((2, 0), (1, 1), (0, 2)), (group, code, opponent, game)
                if indices[code] < indices[opponent]:
                    fixtures[group].append((code, opponent, game))
                if game is not None:
                    games.append(game)
            wins = sum(score[0] for score in games)
            losses = sum(score[1] for score in games)
            records[group][code] = (wins, losses)
            if totals[code] is not None and totals[code] != (wins, losses):
                discrepancies[group].append((code, totals[code], (wins, losses)))
    assert set(records) == set(groups)
    for group in records:
        assert sum(w for w, _ in records[group].values()) == sum(l for _, l in records[group].values())
    return records, discrepancies, fixtures


results_by_group, score_discrepancies, fixtures_by_group = load_standings()


def group_standings(records, fixtures):
    head_to_head = {(first, second): game for first, second, game in fixtures if game is not None}
    head_to_head.update({(second, first): game[::-1] for first, second, game in fixtures if game is not None})

    def record_order(code):
        wins, losses = records[code]
        return -wins, losses

    places = {}
    unresolved = []
    for _, tied in groupby(sorted(records, key=record_order), key=record_order):
        teams = list(tied)
        place = len(places) + 1
        if len(teams) == 2:
            first, second = teams
            result = head_to_head.get((first, second))
            if result and result[0] != result[1]:
                ordered = teams if result[0] > result[1] else teams[::-1]
                places.update({code: place + offset for offset, code in enumerate(ordered)})
                continue
        places.update(dict.fromkeys(teams, place))
        if len(teams) > 1:
            unresolved.append(teams)
    return places, unresolved


def display_average(value):
    if value is None:
        return '—'
    points = int(value)
    if points >= MASTER_BASE:
        return f'Master+ · {points - MASTER_BASE:,} LP'.replace(',', '\u00a0')
    tier, remainder = divmod(points, 400)
    division = ('IV', 'III', 'II', 'I')[remainder // 100]
    return f'{TIERS[tier]} {division}'


def label(rank):
    tier = rank.get('tier')
    if tier == 'Unranked':
        return 'Unranked'
    division = f' {rank["division"]}' if rank.get('division') else ''
    lp = f' · {rank["lp"]} LP' if rank.get('lp') is not None else ''
    return f'{tier}{division}{lp}'


def player_accounts(player, region, mode):
    found = []
    for account in player['accounts']:
        source = account['url']
        ranks = rank_results[mode].get(source, {})
        if region in ranks:
            regional_ranks = ranks[region]
            if isinstance(regional_ranks, dict):
                regional_ranks = [regional_ranks]
            found.extend((rank.get('source') or source, rank) for rank in regional_ranks)
        elif account['region'] == region:
            found.append((source, None))
    return sorted(found, key=lambda item: value if (value := score(item[1])) is not None else -1, reverse=True)


def player_score(player, mode):
    scores = [score(rank) for region in ('EUW', 'EUNE') for _, rank in player_accounts(player, region, mode)]
    return max((value for value in scores if value is not None), default=None)


def render_accounts(accounts):
    if not accounts:
        return '<span class="muted">—</span>'
    output = []
    for url, rank in accounts:
        visible = label(rank) if rank else 'Rank neznámy'
        title = unquote(urlsplit(url).path.rsplit('/', 1)[-1])
        rank_style = 'rank' if score(rank) is not None else 'muted'
        output.append(f'<a class="{rank_style}" href="{escape(url, quote=True)}" title="{escape(title, quote=True)}">{escape(visible)}</a>')
    return '<br>'.join(dict.fromkeys(output))


def render_modes(render):
    return ''.join(f'<span data-rank-mode="{mode}"{" hidden" if mode != "current" else ""}>{render(mode)}</span>'
                   for mode in RANK_MODES)


def render_player(player):
    role = player['role']
    nick = escape(player['nick']) if player['nick'] else '<span class="muted">neuvedený</span>'
    euw = render_modes(lambda mode: render_accounts(player_accounts(player, 'EUW', mode)))
    eune = render_modes(lambda mode: render_accounts(player_accounts(player, 'EUNE', mode)))
    other = [(account['url'], None) for account in player['accounts']
             if account['region'] == 'Neurčený' and not any(account['url'] in ranks for ranks in rank_results.values())]
    if other:
        nick += f'<span class="extra">{render_accounts(other)} · server neurčený</span>'
    css = ' class="sub"' if role.startswith('SUB') else ''
    return f'<tr{css}><td>{escape(BADGES.get(role, role))}</td><th scope="row">{nick}</th><td>{euw}</td><td>{eune}</td></tr>'


def summarize(team, mode):
    starters = [player for player in team['players'] if player['role'] in STARTERS]
    points = [value for player in starters if (value := player_score(player, mode)) is not None]
    return (mean(points) if points else None), len(points)


def team_riot_ids(players):
    by_region = {'EUW': {}, 'EUNE': {}}
    for player in players:
        for account in player['accounts']:
            source = account['url']
            targets = list(profile_mapping.get(source) or resolve(source))
            for ranks in rank_results.values():
                for regional_ranks in ranks.get(source, {}).values():
                    if isinstance(regional_ranks, dict):
                        regional_ranks = [regional_ranks]
                    targets.extend(rank['source'] for rank in regional_ranks if rank.get('source'))
            for target in targets:
                parsed = urlsplit(target)
                if parsed.hostname == 'lolpros.gg':
                    targets.extend(linked_accounts.get(target, []))
                    continue
                path = parsed.path.strip('/').split('/')
                if parsed.hostname != 'op.gg' or len(path) != 4 or path[:2] != ['lol', 'summoners']:
                    continue
                region = path[2].upper()
                name, separator, tag = unquote(path[3]).rpartition('-')
                if region in by_region and separator and name and tag:
                    riot_id = f'{name}#{tag}'
                    by_region[region].setdefault(riot_id.casefold(), riot_id)
    return {region: list(ids.values()) for region, ids in by_region.items()}


def render_multisearch(players):
    links = []
    for region, riot_ids in team_riot_ids(players).items():
        searchable = [riot_id for riot_id in riot_ids if ',' not in riot_id]
        if searchable:
            query = urlencode({'summoners': ','.join(searchable)})
            url = f'https://op.gg/lol/multisearch/{region.lower()}?{query}'
            links.append(f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener">'
                         f'Multi OP.GG {region} <span>({len(searchable)})</span></a>')
        for riot_id in riot_ids:
            if ',' in riot_id:
                url = opgg_url(region, riot_id)
                links.append(f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener">'
                             f'OP.GG {region} · {escape(riot_id)}</a>')
    return f'<div class="multisearch">{"".join(links)}</div>' if links else ''


def render_roster(team):
    starting = {player['role']: player for player in team['players'] if player['role'] in STARTERS}
    ordered = [starting.get(role, {'role': role, 'nick': '', 'accounts': []}) for role in STARTERS]
    ordered.extend(player for player in team['players'] if player['role'] not in STARTERS)
    table = f'''<div class="table-wrap"><table><thead><tr><th>Pozícia</th><th>Nick</th><th>EUW</th><th>EUNE</th></tr></thead>
<tbody>{''.join(map(render_player, ordered))}</tbody></table></div>'''
    return table, render_multisearch(ordered)


