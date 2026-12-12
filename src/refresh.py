"""Build from the official tournament workbook and the available rank snapshots."""

import json
import os
import shutil
import subprocess
import sys
from argparse import ArgumentParser
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlopen

from rank_state import STATE_NAME, load_previous, merge_peaks, record_ranks
from riot_ranks import read_current_ranks, riot_access_diagnostic


SOURCE = Path(__file__).resolve().parent
SHEET_EXPORT = ('https://docs.google.com/spreadsheets/d/'
                '10jzrkCdAd4QWm_eB0nv8on32KIzzKeo1kA0YkS_4sjg/export?format=xlsx')
RANK_FILES = ('ranks.json', 'current_ranks.json', 'rank_snapshot.json', 'profile_mapping.json', 'linked_accounts.json')
MAX_WORKBOOK_BYTES = 10 * 1024 * 1024


def build_snapshot(output, local_workbook=None, previous_rank_url=None, require_riot=False):
    riot_key = os.environ.get('RIOT_API_KEY', '').strip()
    if require_riot and not riot_key:
        raise SystemExit('Live Riot validation requires a production key. Set the RIOT_PRODUCTION_KEY GitHub secret.')
    with TemporaryDirectory(prefix='same-lol-') as directory:
        stage = Path(directory)
        workbook = stage / 'source.xlsx'
        if local_workbook is None:
            with urlopen(SHEET_EXPORT, timeout=30) as response:
                data = response.read(MAX_WORKBOOK_BYTES + 1)
            if len(data) > MAX_WORKBOOK_BYTES or not data.startswith(b'PK\x03\x04'):
                raise ValueError('The official export did not return a valid XLSX download.')
            workbook.write_bytes(data)
            fetched_at = datetime.now(timezone.utc)
        else:
            shutil.copyfile(local_workbook, workbook)
            fetched_at = datetime.fromtimestamp(local_workbook.stat().st_mtime, timezone.utc)

        for name in RANK_FILES:
            path = SOURCE / name
            if path.is_file():
                shutil.copyfile(path, stage / name)

        subprocess.run([sys.executable, '-X', 'utf8', SOURCE / 'parse_rosters.py'], cwd=stage, check=True)
        rank_snapshot = stage / 'rank_snapshot.json'
        snapshot = json.loads(rank_snapshot.read_text(encoding='utf-8')) if rank_snapshot.exists() else {}
        snapshot['sheet_fetched_at'] = fetched_at.isoformat(timespec='seconds')
        state = load_previous(previous_rank_url)
        if riot_key:
            try:
                current = read_current_ranks(stage, riot_key)
            except URLError as error:
                if require_riot:
                    status = getattr(error, 'code', 'connection error')
                    route = ' '.join(filter(None, (getattr(error, 'riot_host', ''), getattr(error, 'riot_operation', ''))))
                    if status in (401, 403):
                        print(riot_access_diagnostic(riot_key), flush=True)
                    raise SystemExit(f'Live Riot validation failed ({status}) {route}.') from None
                print(f'Riot Games API unavailable ({getattr(error, "code", "connection error")}). Retaining prior ranks.')
            else:
                state = record_ranks(state, current, datetime.now(timezone.utc))
                print(f'Riot Games API returned rank data for {len(current)} source profiles.')
        if state:
            (stage / 'current_ranks.json').write_text(json.dumps(state['current']), encoding='utf-8')
            snapshot.setdefault('rank_fetched_at', {})['current'] = state['current_at']
            snapshot.setdefault('rank_sources', {})['current'] = 'Riot Games API'
            if observed := state.get('observed'):
                peaks = stage / 'ranks.json'
                original = json.loads(peaks.read_text(encoding='utf-8')) if peaks.exists() else {}
                peaks.write_text(json.dumps(merge_peaks(original, observed)), encoding='utf-8')
                snapshot['peak_observed_from'] = state['observed_from']
                snapshot['peak_observed_through'] = state['observed_through']
        (stage / 'snapshot.json').write_text(json.dumps(snapshot), encoding='utf-8')
        subprocess.run([sys.executable, SOURCE / 'build.py', '--data-dir', stage, '--output', output], check=True)
        if state and previous_rank_url:
            (output.parent / STATE_NAME).write_text(json.dumps(state, separators=(',', ':')), encoding='utf-8')
        if verification := os.environ.get('RIOT_SITE_VERIFICATION'):
            (output.parent / 'riot.txt').write_bytes(verification.encode('utf-8'))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=SOURCE.parent / 'SAME_LoL_skupiny.html')
    parser.add_argument('--workbook', type=Path, help='Use a saved export to run the same checks offline.')
    parser.add_argument('--previous-ranks', help='Read the last published Riot rank snapshot.')
    parser.add_argument('--require-riot', action='store_true', help='Fail if this build cannot fetch live Riot data.')
    args = parser.parse_args()
    build_snapshot(args.output.resolve(), args.workbook, args.previous_ranks, args.require_riot)
