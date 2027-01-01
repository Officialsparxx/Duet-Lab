"""Repeat the Waves audio checks under process isolation."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import subprocess

from Refresh import INDEX, SCANNER


def probe(entry):
    try:
        run = subprocess.run([SCANNER, 'test', INDEX, entry.attrib['identifier']],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=subprocess.CREATE_NO_WINDOW, timeout=90)
    except subprocess.TimeoutExpired:
        return (entry.get('identifier'), 'Timeout', 1)
    return (entry.get('identifier'), run.stdout.decode('utf-8', errors='replace').strip(), run.returncode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('names', nargs='+', help='Exact effect names in the local catalog')
    args = parser.parse_args()
    catalog = ET.parse(INDEX).getroot()
    matches = [row for row in catalog if row.get('manufacturer') == 'Waves' and
               row.get('isInstrument') == '0' and row.get('name') in args.names]
    missing = set(args.names) - {row.get('name') for row in matches}
    if missing:
        raise SystemExit('No matching Waves effects for ' + ', '.join(sorted(missing)))
    failed = False
    with ThreadPoolExecutor(max_workers=2) as pool:
        for key, output, code in pool.map(probe, matches):
            print(f'{key}\n{output}\nexit={code}\n', flush=True)
            failed |= code != 0
    raise SystemExit(1 if failed else 0)
