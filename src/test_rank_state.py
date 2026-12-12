import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from rank_state import SEASON_END, load_previous, merge_peaks, record_ranks


ACCOUNT = 'https://op.gg/lol/summoners/euw/Test-EUW'
FIRST = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)


def master(lp):
    return {'tier': 'Master', 'division': None, 'lp': lp, 'source': ACCOUNT}


class RankStateTest(TestCase):
    def test_lower_current_rank_does_not_replace_observed_peak(self):
        state = record_ranks({}, {ACCOUNT: {'EUW': [master(450)]}}, FIRST)
        state = json.loads(json.dumps(state))
        state = record_ranks(state, {ACCOUNT: {'EUW': [master(200)]}}, FIRST + timedelta(hours=1))
        self.assertEqual(state['current'][ACCOUNT]['EUW'][0]['lp'], 200)
        self.assertEqual(state['observed'][ACCOUNT]['EUW']['lp'], 450)
        self.assertEqual(state['observed_from'], FIRST.isoformat(timespec='seconds'))

    def test_new_season_updates_current_but_does_not_change_peak(self):
        state = record_ranks({}, {ACCOUNT: {'EUW': [master(450)]}}, SEASON_END - timedelta(seconds=1))
        state = record_ranks(state, {ACCOUNT: {'EUW': [master(700)]}}, SEASON_END)
        self.assertEqual(state['current'][ACCOUNT]['EUW'][0]['lp'], 700)
        self.assertEqual(state['observed'][ACCOUNT]['EUW']['lp'], 450)

    def test_peak_keeps_best_of_dated_snapshot_and_observations_per_region(self):
        recorded = {ACCOUNT: {'EUW': master(400), 'EUNE': master(500)}}
        observed = {ACCOUNT: {'EUW': master(450), 'EUNE': master(200)}}
        self.assertEqual(merge_peaks(recorded, observed), {ACCOUNT: {'EUW': master(450), 'EUNE': master(500)}})

    def test_merge_preserves_distinct_accounts_from_snapshot(self):
        alternate = {**master(300), 'source': 'https://op.gg/lol/summoners/euw/Alt-EUW'}
        recorded = {ACCOUNT: {'EUW': [master(400), alternate]}}
        observed = {ACCOUNT: {'EUW': master(450)}}
        self.assertEqual(merge_peaks(recorded, observed), {ACCOUNT: {'EUW': [master(450), alternate]}})

    def test_missing_public_state_starts_empty(self):
        address = 'https://lexendo.github.io/same-lol/riot-rank-state.json'
        with patch('rank_state.urlopen', side_effect=HTTPError(address, 404, 'Not Found', {}, None)):
            self.assertEqual(load_previous(address), {})
        with patch('rank_state.urlopen', return_value=BytesIO(b'{"version":1}')):
            self.assertEqual(load_previous(address), {'version': 1})
