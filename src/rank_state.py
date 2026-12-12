"""Persist current Riot ranks and the best ranks observed before season end."""

import json
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from rank_math import score


# Riot patch 26.24 ends the season at 23:59 CET on both EU servers.
SEASON_END = datetime(2027, 1, 6, 22, 59, tzinfo=timezone.utc)
STATE_NAME = 'riot-rank-state.json'
MAX_STATE_BYTES = 2 * 1024 * 1024


def load_previous(url):
    if not url:
        return {}
    try:
        request = Request(url, headers={'Cache-Control': 'no-cache'})
        with urlopen(request, timeout=15) as response:
            data = response.read(MAX_STATE_BYTES + 1)
    except HTTPError as error:
        if error.code == 404:
            return {}
        raise
    if len(data) > MAX_STATE_BYTES:
        raise ValueError('Previous rank snapshot exceeded its size limit.')
    state = json.loads(data)
    if not isinstance(state, dict) or state.get('version') != 1:
        raise ValueError('Previous rank snapshot has an unknown format.')
    return state


def select_peak(previous, candidates):
    ranked = [rank for rank in [previous, *candidates] if score(rank) is not None]
    return max(ranked, key=score, default=None)


def record_ranks(previous, current, fetched_at):
    timestamp = fetched_at.isoformat(timespec='seconds')
    state = {**previous, 'version': 1, 'current': current, 'current_at': timestamp}
    if fetched_at >= SEASON_END:
        return state

    observed = {source: dict(regions) for source, regions in previous.get('observed', {}).items()}
    for source, regions in current.items():
        for region, ranks in regions.items():
            best = select_peak(observed.get(source, {}).get(region), ranks)
            if best is not None:
                observed.setdefault(source, {})[region] = best
    if observed:
        state.update(observed=observed, observed_from=previous.get('observed_from', timestamp), observed_through=timestamp)
    return state


def merge_peaks(snapshot, observed):
    for source, regions in observed.items():
        for region, rank in regions.items():
            recorded = snapshot.get(source, {}).get(region)
            if isinstance(recorded, list):
                position = next((index for index, result in enumerate(recorded)
                                 if result.get('source') == rank.get('source')), None)
                if position is None:
                    recorded.append(rank)
                elif select_peak(recorded[position], [rank]) is rank:
                    recorded[position] = rank
            elif recorded is None or select_peak(recorded, [rank]) is rank:
                snapshot.setdefault(source, {})[region] = rank
    return snapshot
