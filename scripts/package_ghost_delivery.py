"""Create a portable PLAY bundle, or verify its shipped bytes without UPBGE."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root):
    root = root.resolve()
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'Missing or invalid packaged file: {name}')
        if path.stat().st_size != expected['bytes'] or digest(path) != expected['sha256']:
            raise ValueError(f'Packaged file changed: {name}')
    return manifest


def package(scene, output):
    if output.exists() or output.with_suffix('.zip').exists():
        raise FileExistsError('Preserve existing delivery; choose a new output directory')
    build = json.loads(scene.with_suffix('.json').read_text(encoding='utf-8'))
    sources = tuple(build['embedded_sha256'])
    for name, expected in build['embedded_sha256'].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f'Rebuild the scene: embedded source differs from {name}')
    files = list(sources) + [
        'assets/opening.mp4', 'assets/escape.mov', 'assets/fonts/NotoSansTC.ttf', 'assets/fonts/OFL.txt',
        'assets/fonts/README.md', 'scripts/eye_tracker_daemon.py',
        'scripts/models/face_landmarker.task', 'scripts/install_eye_tracker.cmd',
        'scripts/camera_preflight.py', 'scripts/package_ghost_delivery.py',
        'scripts/audit_ghost_delivery.py', 'README-WINDOWS.md',
        'docs/validation/windows-manual-checklist.md', 'docs/validation/ghost-code-review.md',
    ]
    files += [str(p.relative_to(ROOT)) for p in sorted((ROOT / '音效').glob('*')) if p.is_file()]
    files += [str(p.relative_to(ROOT)) for p in sorted((ROOT / 'docs/validation').glob('ticket-*.md'))
              if int(p.name.split('-')[1]) >= 9]
    files += [str(p.relative_to(ROOT)) for p in sorted((ROOT / 'artifacts/native').glob('ghost-*.json'))]
    files += ['artifacts/native-entry-natural.json']
    # Validate all inputs before creating a partially populated delivery.
    for name in files:
        if not (ROOT / name).is_file():
            raise FileNotFoundError(name)
    output.mkdir(parents=True)
    for name in files:
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    shutil.copy2(scene, output / 'artifacts/ghost-escape.blend')
    shutil.copy2(scene.with_suffix('.json'), output / 'artifacts/ghost-escape.json')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    manifest = {
        'kind': 'PLAY bundle; camera dependencies install on target Windows',
        'source_commit': commit,
        'teammate_source_commit': '7760599', 'escape_source_commit': '5d9e566',
        'source_scene_sha256': build['source_sha256'], 'engine': build['engine'],
        'windows_human_acceptance': 'PENDING',
        'files': {str(p.relative_to(output)): {'bytes': p.stat().st_size, 'sha256': digest(p)}
                  for p in sorted(output.rglob('*')) if p.is_file()},
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    verify(output)
    archive = output.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(output.rglob('*')):
            if path.is_file():
                zipped.write(path, str(Path(output.name) / path.relative_to(output)))
    print(json.dumps({'folder': str(output), 'zip': str(archive), 'sha256': digest(archive)}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', type=Path)
    parser.add_argument('--scene', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            result = verify(args.verify)
            print(f"DELIVERY_INTEGRITY_PASSED: {len(result['files'])} files")
        elif args.scene and args.output:
            package(args.scene.resolve(), args.output.resolve())
        else:
            parser.error('Use --verify FOLDER or --scene FILE --output NEW_FOLDER')
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'DELIVERY_FAILED: {error}\n')


if __name__ == '__main__':
    main()
