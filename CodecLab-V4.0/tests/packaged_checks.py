"""Execute four real-stream regression cases using the standalone Windows executable."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_v4_integration import encode_fixtures

DEEP = {
    'h264': {'blocks': 1, 'motion_vectors': 1},
    'hevc': {'blocks': 1, 'cabac_bins': 1},
    'av1': {'blocks': 1, 'cdf_pictures': 1},
    'vp9': {'blocks': 1},
}


def main(executable, output):
    exe = Path(executable).resolve(strict=True)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        files = encode_fixtures(root)
        report = root / 'frozen-report.json'
        manifest = root / 'manifest.json'
        cases = [
            dict(path=path.name, expect=dict(codec=codec, frame_count=10, deep_minimum=DEEP[codec]))
            for codec, path in files.items()
        ]
        manifest.write_text(json.dumps(dict(version=1, cases=cases)), encoding='utf-8')
        env = {k: v for k, v in os.environ.items() if k.upper() not in ('PYTHONPATH', 'PYTHONHOME')}
        completed = subprocess.run([str(exe), '--batch', str(manifest), str(report)],
                                   cwd=root, env=env, timeout=300, check=False)
        if not report.is_file():
            raise RuntimeError(f'Packaged batch wrote no report, exit {completed.returncode}')
        result = json.loads(report.read_text(encoding='utf-8'))
        summary = [{key: item[key] for key in item if key != 'coverage'} for item in result]
        Path(output).write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(summary, indent=2))
        if completed.returncode or len(result) != len(cases) or any(item['status'] != 'PASS' for item in result):
            raise RuntimeError('Packaged regression failed')


if __name__ == '__main__':
    main(*sys.argv[1:])
