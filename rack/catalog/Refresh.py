"""Refresh the local Duet Rack index. Uses Python 3.10+ and RackScanner.exe."""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
SCANNER = HERE / 'RackScanner.exe'
if not SCANNER.is_file():
    SCANNER = HERE / 'build' / SCANNER.name
INDEX = Path(os.environ['LOCALAPPDATA']) / 'Duet Lab' / 'Rack' / 'catalog.xml'
COMMON = Path(os.environ.get('CommonProgramW6432') or os.environ['CommonProgramFiles'])
ROOT = COMMON / 'VST3'


def modules():
    for path in sorted(ROOT.rglob('*.vst3')):
        if not path.is_file() or path.name.casefold().startswith('duet'):
            continue
        # JUCE on Windows needs the x64 DLL inside a directory-style VST3.
        parts = [part.casefold() for part in path.relative_to(ROOT).parts]
        if any(part.endswith('.vst3') for part in parts[:-1]):
            if parts[-3:-1] != ['contents', 'x86_64-win']:
                continue
            if any(part.startswith('duet') and part.endswith('.vst3') for part in parts[:-1]):
                continue
        if path.resolve().is_relative_to(ROOT.resolve()):
            yield path


def query(module, target, timeout):
    # Large WaveShells expose a VST3 factory. Full scans initialize every
    # sampler, potentially prompting for libraries even for an effects rack.
    mode = 'factory' if module.name.casefold().startswith('waveshell') else 'scan'
    result = subprocess.run([SCANNER, mode, module, target], timeout=timeout,
                            creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
    if result.returncode:
        raise RuntimeError(f'no VST3 classes (exit {result.returncode})')
    entries = ET.parse(target).getroot().findall('PLUGIN')
    if not entries or any(Path(p.attrib['file']) != module or not p.get('identifier') for p in entries):
        raise ValueError('invalid VST3 description')
    return entries


def refresh(timeout, destination):
    if not SCANNER.is_file() or not ROOT.is_dir():
        raise SystemExit('Expected RackScanner.exe and a 64-bit system VST3 installation')
    existing = {}
    if destination.is_file():
        for entry in ET.parse(destination).getroot().findall('PLUGIN'):
            existing.setdefault(Path(entry.attrib['file']), []).append(entry)
    seen = {}
    skipped = []
    with tempfile.TemporaryDirectory(prefix='duet-catalog-') as tmp:
        for number, path in enumerate(modules()):
            try:
                entries = query(path, Path(tmp) / f'{number}.xml', timeout)
                print(f'{path.name}   {len(entries)}', flush=True)
            except (RuntimeError, OSError, subprocess.TimeoutExpired, ET.ParseError, ValueError) as e:
                skipped.append(path)
                entries = existing.get(path, [])
                print(f'{path.name}   {e}. Retained {len(entries)} old entries.', flush=True)
            for entry in entries:
                identifier = entry.attrib['identifier']
                if identifier in seen:
                    raise SystemExit(f'Duplicate identifier {identifier}. Existing catalog left intact.')
                seen[identifier] = entry
    if not seen:
        raise SystemExit('No modules discovered. Existing catalog left intact.')
    root = ET.Element('CATALOG')
    root.extend(sorted(seen.values(), key=lambda p: (p.attrib['name'].casefold(), p.attrib['file'])))
    ET.indent(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as f:
        pending = Path(f.name)
        ET.ElementTree(root).write(f, encoding='utf-8', xml_declaration=True)
    try:
        os.replace(pending, destination)
    finally:
        pending.unlink(missing_ok=True)
    print(f'{len(seen)} classes. {len(skipped)} module(s) skipped. Saved {destination}')
    return 2 if skipped else 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout', type=int, default=60, help='per-module timeout in seconds')
    parser.add_argument('--destination', type=Path, default=INDEX)
    options = parser.parse_args()
    if options.timeout < 1:
        parser.error('timeout must be positive')
    raise SystemExit(refresh(options.timeout, options.destination))
