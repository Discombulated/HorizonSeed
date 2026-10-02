"""Run only the public selection, with network blocked and no model downloads."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

def main():
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.pop('NVIDIA_API_KEY', None)
    env.pop('OPENAI_API_KEY', None)
    env['PYTHONPATH'] = os.pathsep.join([str(root/'tools/offline_guard'), str(root)])
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONUTF8'] = '1'
    env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    env['HF_HUB_OFFLINE'] = '1'
    env['TRANSFORMERS_OFFLINE'] = '1'
    with tempfile.TemporaryDirectory(prefix='horizonseed-public-tests-') as tmp:
        return subprocess.call([sys.executable, '-B', '-m', 'pytest', '-q',
                                '--basetemp', str(Path(tmp)/'pytest'), *sys.argv[1:]],
                               cwd=root, env=env)

if __name__ == '__main__':
    raise SystemExit(main())
