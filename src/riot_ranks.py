"""Read current Solo/Duo ranks with the official Riot Games API."""

import json
from collections import defaultdict
from time import sleep
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from profile_links import resolve, riot_id_from_opgg
from rank_math import TIERS


PLATFORMS = {'EUW': 'euw1', 'EUNE': 'eun1'}
DIVISIONS = {'I': 1, 'II': 2, 'III': 3, 'IV': 4}


def riot_get(host, path, key):
    request = Request(f'https://{host}.api.riotgames.com/{path}')
    request.add_unredirected_header('X-Riot-Token', key)
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404:
                return None
            if attempt == 2 or error.code not in (429, 500, 502, 503, 504):
                error.riot_operation = '/'.join(path.split('/')[:3])
                error.riot_host = host
                raise
            delay = int(error.headers.get('Retry-After', '3')) if error.code == 429 else 3
            if delay > 90:
                raise
            sleep(max(1, delay))


def riot_access_diagnostic(key):
    # Report only provider status codes and the credential format, never the credential or response body.
    try:
        riot_get('euw1', 'lol/status/v4/platform-data', key)
    except HTTPError as error:
        status = f'HTTP {error.code}'
    except OSError:
        status = 'connection error'
    else:
        status = 'reachable'
    return f'EUW platform status: {status}. Standard key prefix present: {key.startswith("RGAPI-")}.'


def rank_from_entries(entries, profile):
    if entries is None:
        return None
    rank = {'tier': 'Unranked', 'division': None, 'lp': None, 'source': profile, 'tracker': 'Riot Games API'}
    solo = next((entry for entry in entries if entry['queueType'] == 'RANKED_SOLO_5x5'), None)
    if solo is not None:
        tier = solo['tier'].title()
        if tier not in TIERS:
            raise ValueError(f'Unexpected Riot rank tier {tier}')
        division = DIVISIONS[solo['rank']] if tier in TIERS[:7] else None
        rank.update(tier=tier, division=division, lp=solo.get('leaguePoints', 0))
    return rank


def read_current_ranks(stage, key):
    def read(name):
        path = stage / name
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}

    rosters = read('rosters.json')
    mapped = read('profile_mapping.json')
    linked = read('linked_accounts.json')
    peak = read('ranks.json')
    sources = {account['url'] for group in rosters.values() for team in group
               for player in team['players'] for account in player['accounts']}
    profiles = {}
    for source in sorted(sources):
        created = mapped.get(source) or resolve(source)
        targets = set(created)
        for url in created:
            targets.update(linked.get(url, ()))
        for entry in peak.get(source, {}).values():
            entries = [entry] if isinstance(entry, dict) else entry
            targets.update(rank['source'] for rank in entries if rank.get('source'))
        profiles[source] = {identity: url for url in sorted(targets) if (identity := riot_id_from_opgg(url))}

    accounts = {}
    ranks = {}
    current = {}
    for source, identities in profiles.items():
        by_region = defaultdict(list)
        for (region, name, tag), profile in identities.items():
            riot_id = (name.casefold(), tag.casefold())
            if riot_id not in accounts:
                path = f'riot/account/v1/accounts/by-riot-id/{quote(name, safe="")}/{quote(tag, safe="")}'
                accounts[riot_id] = riot_get('europe', path, key)
            account = accounts[riot_id]
            if account is None:
                continue
            puuid = account['puuid']
            ranked_identity = (region, puuid)
            if ranked_identity not in ranks:
                path = f'lol/league/v4/entries/by-puuid/{quote(puuid, safe="")}'
                ranks[ranked_identity] = riot_get(PLATFORMS[region], path, key)
            if rank := rank_from_entries(ranks[ranked_identity], profile):
                by_region[region].append(rank)
        if by_region:
            current[source] = dict(by_region)
    if not current:
        raise ValueError('Riot API did not return any ranks or unranked statuses for the roster.')
    return current
