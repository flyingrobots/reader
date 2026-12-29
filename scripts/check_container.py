#!/usr/bin/env python3
"""Run bounded copy-isolated checks using existing Python and Node Docker images.

Kinds: `formatter` (pinned wide-md build), `python` (pytest; optional test paths or -k expressions after the
kind run a focused subset), `node` (the Obsidian plugin), `contract` (tests/contract against the Python server, with
the node binary of the pinned Node image copied into the Python worker) and `web` (tests/*.test.mjs, then the web
controls type check and build from web/package-lock.json; the built web_ui/controls are copied back to the checkout)."""
import argparse
import re
import shlex
import fcntl
import hashlib
import io
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / '.reader/review'
GIB = 1024**3
FORMATTER_RESTORE = "from pathlib import Path\nimport gzip\npacked=Path('.reader/tooling/bin/wide-md.gz')\nif packed.exists():\n with gzip.open(packed,'rb') as stream:data=stream.read(16*1024**2+1)\n if len(data)>16*1024**2:raise RuntimeError('Formatter artifact limit reached')\n target=packed.with_suffix('');target.write_bytes(data);target.chmod(0o755);packed.unlink()\n"
NODE_IMAGE = 'node:24.18.0'


def worker_name(kind, root=ROOT):
    """Name the worker after its checkout, so validation in separate worktrees never collides: the folder name for
    people, plus a digest of the resolved path for checkouts whose folders share a name."""
    checkout = re.sub(r'[^a-z0-9_.-]+', '-', root.name.lower()).strip('-._') or 'checkout'
    digest = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:8]
    return 'reader-' + kind + '-checks-' + checkout[:55] + '-' + digest


def extract_controls(data, staging):
    """Unpack the worker's built controls archive into `staging`: plain files and folders inside it only."""
    with tarfile.open(fileobj=io.BytesIO(data)) as built:
        for member in built.getmembers():
            if not (member.isfile() or member.isdir()) or member.name.startswith('/') or '..' in member.name.split('/'):
                raise RuntimeError('Unexpected entry in built controls: ' + member.name)
        if hasattr(tarfile, 'data_filter'):  # Python 3.12+ warns without a filter; 3.9 has none (members checked above).
            built.extractall(staging, filter='data')
        else:
            built.extractall(staging)


def docker(*args, **kwargs):
    return subprocess.run(['docker', *args], check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['python', 'node', 'contract', 'formatter', 'web'])
    parser.add_argument('pytest_args', nargs='*', help='python only: test paths or node IDs')
    parser.add_argument('-k', dest='expression', help='python only: select tests by a pytest -k expression')
    args = parser.parse_args()
    if (args.pytest_args or args.expression is not None) and args.kind != 'python':
        parser.error('Only the python kind takes test arguments')
    if any(not re.fullmatch(r'[A-Za-z0-9_./:\[\]= -]{1,300}', a) for a in args.pytest_args):
        parser.error('Test arguments may name tests/ paths or node IDs only')
    if args.expression is not None:
        if not re.fullmatch(r'[A-Za-z0-9_.()\[\] -]{1,300}', args.expression):
            parser.error('A -k expression uses test names, and, or, not and parentheses only')
        args.pytest_args += ['-k', args.expression]
    RUNTIME.mkdir(parents=True, exist_ok=True)
    with (RUNTIME / 'validation.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if shutil.disk_usage(ROOT).free < 50 * GIB:
            raise RuntimeError('Host free space below 50 GiB')
        kind = args.kind
        name = worker_name(kind)
        image = {'python':'python:3.12-bookworm','node':'node:24.18.0','contract':'python:3.12-bookworm','formatter':'rust:1.96.0','web':'node:24.18.0'}[kind]
        docker('image', 'inspect', image, stdout=subprocess.DEVNULL)
        if kind in ('python', 'contract'):
            docker('image', 'inspect', NODE_IMAGE, stdout=subprocess.DEVNULL)
            # Both images are Debian bookworm, so the Node image's binary runs in the Python worker (the Python suite
            # starts the Node test guard; the contract suite is Node).
            node = docker('run', '--rm', '--network', 'none', '--entrypoint', 'cat', NODE_IMAGE, '/usr/local/bin/node', capture_output=True).stdout
            if len(node) > 256 * 1024**2:
                raise RuntimeError('Unexpectedly large node binary')
        prior = subprocess.run(['docker', 'inspect', name], capture_output=True, text=True)
        if prior.returncode == 0:
            raise RuntimeError('Owned worker still exists; inspect it before reusing its name: ' + name)
        # Only selected software paths. No host mount and no vault files enter the worker.
        stream = io.BytesIO()
        omitted_doc_images = []
        # Compress only shipped scripts, with a separate cap before compression.
        web_files = io.BytesIO()
        web_bytes = 0
        identical = []
        with tarfile.open(fileobj=stream, mode='w') as archive, tarfile.open(fileobj=web_files, mode='w:gz') as scripts:
            tops = ['src','tests','templates','scripts','skills','schemas','plugins','server','web','docs','planning/devcontainers','activity','README.md','CHANGELOG.md','AGENTS.md','.github/pull_request_template.md','package.json','package-lock.json','pyproject.toml','uv.lock','LICENSE','.reader/tooling/bin/wide-md','.reader/tooling/installed.json']
            if kind == 'web':
                tops = ['src','tests','web','docs/topics','docs/guide','docs/images/guide','package.json','package-lock.json','LICENSE']
            for top in tops:
                if not (ROOT/top).exists():
                    continue
                for path in ([ROOT/top] if (ROOT/top).is_file() else sorted((ROOT/top).rglob('*'))):
                    rel = path.relative_to(ROOT)
                    # The guide's screenshots ship with Reader. Other doc images are not test inputs.
                    if rel.parts[:2] == ('docs', 'images') and rel.parts[:3] != ('docs', 'images', 'guide'):
                        if kind == 'python' and path.is_file() and not path.is_symlink():
                            omitted_doc_images.append(rel.as_posix())
                        continue
                    if rel.parts[:2] == ('docs', 'cases'):
                        continue
                    if path.is_file() and not path.is_symlink() and not any(p in ('node_modules','dist','__pycache__') for p in rel.parts):
                        if rel.parts[:2] == ('.reader', 'tooling') and kind != 'python':
                            continue
                        if rel.parent == Path('docs/images/guide') and rel.suffix == '.png':
                            # Recreate identical source images as independent copies in the worker.
                            output = ROOT / 'src/reader_mcp/web_ui/controls/guide' / path.name
                            if (output.is_file() and not output.is_symlink()
                                    and path.stat().st_size <= 4 * 1024**2 and path.stat().st_size == output.stat().st_size
                                    and path.read_bytes() == output.read_bytes()):
                                identical.append(output.relative_to(ROOT).as_posix())
                                continue
                        if (rel.parts[:3] == ('src', 'reader_mcp', 'web_ui')
                                and rel.parts[3] in ('vendor', 'controls') and rel.suffix in ('.js', '.mjs')):
                            web_bytes += max(1, path.stat().st_size)
                            if web_bytes > 8 * 1024**2:
                                raise RuntimeError('Web asset limit reached')
                            scripts.add(path, arcname=rel.as_posix(), recursive=False)
                        elif rel.as_posix() == '.reader/tooling/bin/wide-md':
                            # The separately bounded compiled artifact need not consume source transport
                            # space as raw ELF bytes. Keep both existing limits and preserve its hash.
                            with path.open('rb') as formatter:
                                data = formatter.read(16*1024**2 + 1)
                            if len(data) > 16*1024**2:
                                raise RuntimeError('Formatter artifact limit reached')
                            packed = gzip.compress(data, mtime=0)
                            member = tarfile.TarInfo(str(rel) + '.gz')
                            member.size = len(packed)
                            member.mode = 0o600
                            archive.addfile(member, io.BytesIO(packed))
                        else:
                            archive.add(path, arcname=str(rel), recursive=False)
            scripts.close()
            if web_bytes:
                member = tarfile.TarInfo('.reader/web-assets.tar.gz')
                member.size = web_files.tell()
                web_files.seek(0)
                archive.addfile(member, web_files)
            if omitted_doc_images:
                payload = json.dumps(omitted_doc_images).encode()
                manifest = tarfile.TarInfo('.reader/review/omitted-doc-images.json')
                manifest.size = len(payload)
                archive.addfile(manifest, io.BytesIO(payload))
        if stream.tell() > 24 * 1024**2:
            raise RuntimeError('Unexpectedly large software input')
        contract = dict(worker=name,image=image,host_free=shutil.disk_usage(ROOT).free,
                        writable_paths={'/work':2*GIB,'/tmp':1024**3},read_only_root=True,
                        cpus=2,memory='4g',shared_memory_bytes=64*1024**2,timeout_seconds=900,log_limit=4*1024**2,
                        mounts=[],lock=str(RUNTIME/'validation.lock'))
        (RUNTIME/(kind+'-contract.json')).write_text(json.dumps(contract, indent=2))
        try:
            docker('run','-d','--name',name,'--read-only','--cpus','2','--memory','4g','--pids-limit','256','--shm-size','64m',
                   '--tmpfs','/work:rw,exec,size=2147483648','--tmpfs','/tmp:rw,exec,size=1073741824',
                   '--log-driver','local','--log-opt','max-size=4m','--log-opt','max-file=1','--log-opt','compress=false',
                   # Tests refuse to run outside the sandbox or a marked container (tests/jail_guard.py).
                   '-e','TMPDIR=/tmp','-e','HOME=/work/validation-home','-e','READER_TEST_JAIL=container','-w','/work',image,'sleep','1000',stdout=subprocess.DEVNULL)
            docker('exec',name,'mkdir','-p','/work/validation-home')
            free = docker('exec',name,'df','-Pk','/',capture_output=True,text=True).stdout
            contract['vm_df'] = free
            if int(free.splitlines()[-1].split()[3])*1024 < 50*GIB:
                raise RuntimeError('Docker VM free space below 50 GiB')
            (RUNTIME/(kind+'-contract.json')).write_text(json.dumps(contract, indent=2))
            docker('exec','-i',name,'tar','xf','-','-C','/work',input=stream.getvalue())
            if web_bytes:
                docker('exec', name, 'tar', 'xzf', '.reader/web-assets.tar.gz')
                docker('exec', name, 'rm', '.reader/web-assets.tar.gz')
            if identical:
                docker('exec', name, 'mkdir', '-p', 'docs/images/guide')
                docker('exec', name, 'cp', '--', *identical, 'docs/images/guide/')
            if kind in ('python', 'contract'):
                docker('exec','-i',name,'sh','-c','mkdir -p /work/node/bin && cat > /work/node/bin/node && chmod 755 /work/node/bin/node',input=node)
            if kind == 'contract':
                # Reader runs from a checkout, and /api/health reports its commit: give the copy one of its own.
                docker('exec',name,'sh','-c','git init -q -b snapshot /work && git -C /work add -A -- . ":(exclude)node" && '
                       'git -C /work -c user.name=checks -c user.email=checks@invalid commit -q -m snapshot')
            if kind == 'python':
                # Source-policy tests inspect tracked source names. Give the isolated
                # copy its own index; no host repository metadata or history is copied.
                docker('exec',name,'git','init','-q','-b','snapshot','/work')
                docker('exec',name,'git','-C','/work','add','-A','--','.', ':(exclude).reader/', ':(exclude)node/')
            cmd = ('python -m pip install --disable-pip-version-check --no-cache-dir --target /work/tools uv && '
                   'PYTHONPATH=/work/tools UV_CACHE_DIR=/work/cache python -m uv sync --locked && '
                   'PATH=/work/node/bin:$PATH .venv/bin/python -m pytest -q' + ''.join(' ' + shlex.quote(a) for a in args.pytest_args)) if kind == 'python' else (
                   'npm --prefix plugins/reader ci --cache /work/npm-cache && '
                   'npm --prefix plugins/reader run check && npm --prefix plugins/reader test && '
                   'npm --prefix plugins/reader run build && '
                   'node --test tests/quiz_controller.cjs tests/request_token.cjs && '
                   'npm --prefix server ci --cache /work/npm-cache && '
                   'npm --prefix server run check && npm --prefix server test')
            if kind=='contract':
                cmd = ('python -m pip install --disable-pip-version-check --no-cache-dir --target /work/tools uv && '
                       'PYTHONPATH=/work/tools UV_CACHE_DIR=/work/cache python -m uv sync --locked && '
                       'PATH=/work/node/bin:$PATH node --test --test-timeout=120000 "tests/contract/*.test.mjs"')
            if kind=='web':
                cmd = ('node --test tests/*.test.mjs && cd web && npm ci --cache /work/npm-cache --no-audit --no-fund && '
                       'npm run check && npm run build')
            if kind=='python':
                cmd = 'python -c ' + shlex.quote(FORMATTER_RESTORE) + ' && ' + cmd
            if kind=='formatter':
                cmd = ('git init /work/formatter && git -C /work/formatter fetch --depth=1 '
                       'https://github.com/flyingrobots/wide-md c167101b32bbe37954429e9de5db33efcdc0a16c && '
                       'git -C /work/formatter checkout --detach FETCH_HEAD && '
                       'CARGO_HOME=/work/cargo CARGO_TARGET_DIR=/work/target CARGO_INCREMENTAL=0 CARGO_PROFILE_RELEASE_STRIP=symbols '
                       'cargo build --manifest-path /work/formatter/Cargo.toml --release --locked -j 2')
            log = RUNTIME/(kind+'.log')
            with log.open('wb') as output:
                process = subprocess.Popen(['docker','exec',name,'sh','-c',cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                import selectors
                selector = selectors.DefaultSelector();selector.register(process.stdout, selectors.EVENT_READ)
                deadline = time.monotonic()+900;size=0
                try:
                    while True:
                        if time.monotonic()>deadline:
                            raise TimeoutError('Validation exceeded 900 seconds')
                        events=selector.select(1)
                        if events:
                            chunk=process.stdout.read1(8192)
                            if not chunk:break
                            size+=len(chunk)
                            if size>4*1024**2:raise RuntimeError('Validation log limit reached')
                            output.write(chunk);output.flush()
                        elif process.poll() is not None:break
                    if process.wait(timeout=10):
                        # CI otherwise loses the file with its disposable runner.
                        # Export a bounded tail while retaining the failure signal.
                        with log.open('rb') as evidence:
                            evidence.seek(max(0, log.stat().st_size - 64 * 1024))
                            print(evidence.read().decode('utf-8', errors='replace'), file=sys.stderr)
                        raise RuntimeError('Validation failed; inspect '+str(log))
                finally:
                    selector.close()
                    if process.poll() is None:process.kill();process.wait()
            usage=docker('exec',name,'du','-sk','/work','/tmp',capture_output=True,text=True).stdout
            (RUNTIME/(kind+'-usage.txt')).write_text(usage)
            if kind=='formatter':
                import hashlib
                data=docker('exec',name,'cat','/work/target/release/wide-md',capture_output=True).stdout
                if len(data)>16*1024**2:raise RuntimeError('Formatter artifact limit reached')
                target=ROOT/'.reader/tooling/bin/wide-md';target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(data);target.chmod(0o755)
                (ROOT/'.reader/tooling/installed.json').write_text(json.dumps({
                    'revision':'c167101b32bbe37954429e9de5db33efcdc0a16c',
                    'executable_sha256':hashlib.sha256(data).hexdigest(),'platform':'linux-container'}))
            if kind=='web':
                # The built controls replace the checkout's copy (tracked in Git, so any change is reviewable).
                data=docker('exec',name,'tar','cf','-','-C','/work/src/reader_mcp/web_ui','controls',capture_output=True).stdout
                if len(data)>96*1024**2:raise RuntimeError('Built controls exceed 96 MiB')
                controls=ROOT/'src/reader_mcp/web_ui/controls'
                staging=RUNTIME/'controls.next'
                shutil.rmtree(staging,ignore_errors=True);staging.mkdir(parents=True)
                extract_controls(data, staging)
                shutil.rmtree(controls);(staging/'controls').replace(controls);shutil.rmtree(staging,ignore_errors=True)
            if kind=='node':
                (ROOT/'plugins/reader/dist').mkdir(exist_ok=True)
                for file in ['main.js','styles.css','manifest.json','LICENSE']:
                    data=docker('exec',name,'cat','/work/plugins/reader/dist/'+file,capture_output=True).stdout
                    if len(data)>8*1024**2:raise RuntimeError('Build artifact limit reached')
                    (ROOT/'plugins/reader/dist'/file).write_bytes(data)
            print('PASS',kind,usage.strip())
        finally:
            subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,check=False)


if __name__=='__main__':main()
