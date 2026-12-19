#!/usr/bin/env python3
"""Local-only Leanify dashboard. No Python dependencies; CLI remains authoritative.

Run from a Leanify v0.4 project: python3 scripts/leanify_ui.py
This is a *local development tool*, not a hardened multi-user web service.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import pty
import re
import signal
import select
import secrets
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError

# Import the already-installed Leanify controller. We never modify its code.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import leanify as core

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'web' / 'leanify'
MAX_JSON_BODY = 100_000
MAX_LOG_CHARS = 100_000
COMMANDS = frozenset({'new', 'run', 'statement', 'statement-check', 'continue',
                      'verify', 'status', 'metrics', 'bench-imports'})
TASK_COMMANDS = frozenset({'new', 'run', 'statement', 'statement-check', 'continue',
                           'verify', 'bench-imports', 'status', 'metrics', 'explain'})
ID_PATTERN = re.compile(r'[A-Z][A-Z0-9_]{2,31}\Z')
MODEL_PATTERN = re.compile(r'[a-zA-Z0-9_./:@+\-]{1,160}\Z')
IMPORT_PATTERN = re.compile(r'Mathlib(?:\.[A-Za-z][A-Za-z0-9_]*)*\Z')


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def safe_read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def short_tail(path: Path, limit=MAX_LOG_CHARS):
    try:
        size = path.stat().st_size
        with path.open('rb') as stream:
            stream.seek(max(0, size - limit * 4))
            text = stream.read().decode('utf-8', errors='replace')
        return {'text': text[-limit:], 'truncated': size > limit * 4,
                'bytes': size}
    except FileNotFoundError:
        return {'text': '', 'truncated': False, 'bytes': 0}



def ollama_models():
    """Read-only loopback discovery. Never proxy arbitrary URLs or execute models."""
    def get_json(endpoint):
        req = Request('http://127.0.0.1:11434/api/' + endpoint,
                      headers={'Accept': 'application/json'})
        with urlopen(req, timeout=2.0) as response:
            return json.loads(response.read(1_000_000))
    result = {'online': False, 'server_version': None, 'models': [],
              'opencode_detected': [], 'error': None, 'opencode_error': None}
    try:
        version = get_json('version')
        tags = get_json('tags')
        result['online'] = True
        result['server_version'] = version.get('version')
        entries = tags.get('models', [])
        result['models'] = sorted({v['name'] for v in entries
                                   if isinstance(v, dict) and isinstance(v.get('name'), str)
                                   and MODEL_PATTERN.fullmatch(v['name'])})
    except (OSError, ValueError, URLError, HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        result['error'] = str(exc)
        return result
    try:
        completed = subprocess.run(['opencode', 'models'], capture_output=True,
                                   text=True, timeout=8, check=False)
        if completed.returncode:
            result['opencode_error'] = (completed.stderr or completed.stdout)[-500:]
        else:
            result['opencode_detected'] = sorted({line.strip() for line in completed.stdout.splitlines()
                                                  if line.strip().startswith('ollama/')
                                                  and MODEL_PATTERN.fullmatch(line.strip())})
    except (OSError, subprocess.TimeoutExpired) as exc:
        result['opencode_error'] = str(exc)
    return result


def problem_list(root):
    directory = root / 'problems'
    if not directory.exists():
        return []
    result = []
    for home in sorted(directory.iterdir(), reverse=True):
        if not home.is_dir() or not ID_PATTERN.fullmatch(home.name) or not (home / 'manifest.json').exists():
            continue
        try:
            ex = core.Experiment(home.name, root)
            row = ex.status()
            met = ex.metrics()
            row['active_seconds'] = met.get('total_recorded_active_seconds')
            row['imports'] = (safe_read_json(ex.statement_report) or {}).get('selected_imports', [])
            row['created_utc'] = (safe_read_json(ex.manifest) or {}).get('created_utc')
            row['proof_attempts'] = met.get('agent_attempt_totals', {}).get('proof', 0)
            row['recovered_verifications'] = met.get('verified_after_agent_failure_count', 0)
            result.append(row)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            result.append({'problem': home.name, 'stage': 'error', 'error': str(exc)})
    return result


def describe_problem(root, identifier):
    core.validate_id(identifier)
    ex = core.Experiment(identifier, root)
    ex.load()
    status = ex.status()
    metrics = ex.metrics()
    report = safe_read_json(ex.statement_report)
    verification = safe_read_json(ex.verification_report)
    lock = safe_read_json(ex.lock)
    text = ex.source()
    spec = ex.spec.read_text(encoding='utf-8')
    explanation = safe_read_json(ex.home / 'readable_explanation.json')
    if not isinstance(explanation, dict) or explanation.get('source_sha256') != hashlib.sha256(text.encode('utf-8')).hexdigest():
        explanation = None
    logfiles = []
    for subdir in ('agent_runs', 'ui_runs'):
        directory = ex.home / subdir
        if directory.exists():
            for path in sorted(directory.glob('*.log'), reverse=True):
                logfiles.append({'key': f'{subdir}/{path.name}',
                                 'name': path.name, 'kind': subdir,
                                 'size': path.stat().st_size})
    benchmarks = []
    benchdir = ex.home / 'benchmarks'
    if benchdir.exists():
        for file in sorted(benchdir.glob('imports_*.json'), reverse=True)[:10]:
            obj = safe_read_json(file)
            if isinstance(obj, dict):
                benchmarks.append({'file': file.name, 'result': obj})
    return {'status': status, 'metrics': metrics, 'statement_check': report,
            'verification': verification, 'approved': bool(lock),
            'lock': {k: lock.get(k) for k in ('approved_utc', 'selected_imports',
                                            'statement_sha256', 'status')}
                    if lock else None,
            'spec': spec, 'lean': text, 'explanation': explanation,
            'source_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
            'spec_sha256': hashlib.sha256(spec.encode('utf-8')).hexdigest(),
            'logs': logfiles, 'benchmarks': benchmarks,
            'recovery': {
                'latest_outcome': metrics.get('latest_stage_outcome'),
                'recovered_count': metrics.get('verified_after_agent_failure_count', 0),
                'can_verify_saved_proof': bool(lock),
                'can_retry_proof': bool(lock) and status.get('stage') != 'kernel_verified',
                'proof_attempts': metrics.get('agent_attempt_totals', {}).get('proof', 0),
            }}


def problem_log(root, identifier, key):
    core.validate_id(identifier)
    directory, sep, filename = key.partition('/')
    if not sep or directory not in ('agent_runs', 'ui_runs') or not re.fullmatch(r'[A-Za-z0-9_-]+\.log', filename):
        raise ValueError('Invalid log name')
    ex = core.Experiment(identifier, root)
    ex.load()
    return short_tail(ex.home / directory / filename)


class Jobs:
    def __init__(self, root: Path):
        self.root = root
        self.mutex = threading.Lock()
        self.jobs = {}
        self.active = None

    def public(self, job):
        current = dict(job)
        current.pop('thread', None)
        current.pop('typed_approval', None)
        current.pop('proc', None)
        return current

    def list(self):
        with self.mutex:
            return [self.public(j) for j in list(self.jobs.values())[-20:]][::-1]

    def get(self, jobid):
        with self.mutex:
            j = self.jobs.get(jobid)
            if not j:
                raise ValueError('Unknown job')
            return self.public(j)

    def start(self, args, identifier=None, approve_text=None):
        if not args or args[0] != sys.executable:
            raise ValueError('Invalid task command')
        with self.mutex:
            if self.active and self.jobs[self.active]['state'] == 'running':
                raise RuntimeError(f'A job is already running ({self.active}); wait for it to finish')
            jobid = secrets.token_hex(5)
            job = {'id': jobid, 'problem': identifier, 'command': shlex.join(args[1:]),
                   'state': 'running', 'started_utc': utcnow(), 'finished_utc': None,
                   'elapsed_seconds': None, 'exit_code': None, 'output': '',
                   'truncated': False, 'error': None, 'typed_approval': approve_text, 'proc': None}
            self.jobs[jobid] = job
            self.active = jobid
        t = threading.Thread(target=self._run, args=(jobid, args), daemon=True)
        t.start()
        return self.public(job)

    def cancel(self, jobid):
        with self.mutex:
            job = self.jobs.get(jobid)
            if not job:
                raise ValueError('Unknown job')
            if job['state'] != 'running':
                raise ValueError('Job is not running')
            proc = job.get('proc')
            if proc is None:
                raise ValueError('Process has not started; retry shortly')
            job['cancel_requested'] = True
        os.killpg(proc.pid, signal.SIGTERM)
        return self.get(jobid)

    def _run(self, jobid, args):
        job = self.jobs[jobid]
        identifier = job['problem']
        logfile = None
        logstream = None
        initializing = len(args) >= 3 and args[2] in ('new', 'run')
        if identifier and ID_PATTERN.fullmatch(identifier):
            # Critical: `leanify new/run` refuses to initialize when problems/ID
            # already exists. The dashboard must not create that directory merely
            # to store its own stdout log before the CLI is invoked.
            if initializing:
                logdir = self.root / '.leanify_ui_pending' / identifier
            else:
                logdir = self.root / 'problems' / identifier / 'ui_runs'
            logdir.mkdir(parents=True, exist_ok=True)
            logfile = logdir / (f'job_{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")}_{jobid}.log')
            logstream = logfile.open('wb')
        start = time.monotonic()

        def capture(block):
            if logstream:
                logstream.write(block)
                logstream.flush()
            out = block.decode('utf-8', errors='replace')
            with self.mutex:
                job['output'] += out
                if len(job['output']) > MAX_LOG_CHARS:
                    job['output'] = job['output'][-MAX_LOG_CHARS:]
                    job['truncated'] = True

        try:
            env = dict(os.environ)
            env['PYTHONUNBUFFERED'] = '1'
            if job['typed_approval'] is not None:
                master, slave = pty.openpty()
                try:
                    proc = subprocess.Popen(args, cwd=self.root, env=env,
                                            stdin=slave, stdout=slave, stderr=slave,
                                            start_new_session=True)
                    with self.mutex:
                        job['proc'] = proc
                    os.close(slave)
                    slave = -1
                    # Human has already reviewed statement and typed the exact approval phrase.
                    os.write(master, (job['typed_approval'] + '\n').encode('utf-8'))
                    while True:
                        ready, _, _ = select.select([master], [], [], 0.25)
                        if ready:
                            try:
                                chunk = os.read(master, 4096)
                            except OSError as exc:
                                if exc.errno == errno.EIO:
                                    break
                                raise
                            if not chunk:
                                break
                            capture(chunk)
                        elif proc.poll() is not None:
                            # Wait for terminal EOF; a final buffered response may remain.
                            continue
                    rc = proc.wait()
                finally:
                    os.close(master)
                    if slave >= 0:
                        os.close(slave)
            else:
                with subprocess.Popen(args, cwd=self.root, env=env, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, start_new_session=True) as proc:
                    with self.mutex:
                        job['proc'] = proc
                    while True:
                        block = os.read(proc.stdout.fileno(), 4096)
                        if not block:
                            break
                        capture(block)
                    rc = proc.wait()
            with self.mutex:
                job['exit_code'] = rc
                job['state'] = 'cancelled' if job.get('cancel_requested') else ('completed' if rc == 0 else 'failed')
        except Exception as exc:
            with self.mutex:
                job['error'] = str(exc)
                job['state'] = 'failed'
            capture(('\nDashboard subprocess error: ' + str(exc) + '\n').encode('utf-8'))
        finally:
            if logstream:
                logstream.close()
            if initializing and logfile and logfile.exists() and identifier:
                # Transfer the startup log only *after* the CLI created a valid
                # experiment. If initialization failed, retain it in pending/
                # for debugging instead of creating a misleading experiment.
                home = self.root / 'problems' / identifier
                if (home / 'manifest.json').is_file():
                    dest = home / 'ui_runs'
                    try:
                        dest.mkdir(parents=True, exist_ok=True)
                        logfile.replace(dest / logfile.name)
                    except OSError as exc:
                        # The command's actual success/failure is unaffected by
                        # log archival problems, and the pending log is preserved.
                        capture_msg = f'\nDashboard: could not archive startup log: {exc}\n'
                        with self.mutex:
                            job['output'] += capture_msg
            with self.mutex:
                job['elapsed_seconds'] = round(time.monotonic() - start, 2)
                job['finished_utc'] = utcnow()
                if self.active == jobid:
                    self.active = None
                job.pop('typed_approval', None)
                job.pop('proc', None)


def validate_model(model):
    if model is None or model == '':
        return None
    if not isinstance(model, str) or not MODEL_PATTERN.fullmatch(model):
        raise ValueError('Invalid model name')
    return model


def archive_legacy_orphan(root: Path, identifier: str) -> Path | None:
    """Preserve directories created accidentally by the preview UI's log writer.

    The old dashboard created problems/ID/ui_runs before `leanify run/new`,
    making the authoritative CLI refuse to initialize that ID. Recover only
    when *all* contents are recognizable dashboard logs and no Lean or manifest
    file exists. Never delete or overwrite any user data.
    """
    home = root / 'problems' / identifier
    lean_file = root / 'AutoformalizationMVP' / 'Generated' / f'{identifier}.lean'
    if not home.is_dir() or home.is_symlink() or lean_file.exists():
        return None
    if (home / 'manifest.json').exists() or {p.name for p in home.iterdir()} != {'ui_runs'}:
        return None
    logs = home / 'ui_runs'
    if not logs.is_dir() or logs.is_symlink():
        return None
    if any(not p.is_file() or p.is_symlink() or not re.fullmatch(r'job_[A-Za-z0-9_]+\.log', p.name)
           for p in logs.iterdir()):
        return None
    archive_root = root / '.leanify_ui_orphans'
    archive_root.mkdir(parents=True, exist_ok=True)
    backup = archive_root / (identifier + '_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '_' + secrets.token_hex(3))
    home.rename(backup)
    return backup


def make_action(root, payload):
    action = payload.get('action')
    if action not in TASK_COMMANDS:
        raise ValueError('Unsupported action')
    identifier = payload.get('id')
    args = [sys.executable, 'scripts/leanify.py', action]
    if action == 'explain':
        core.validate_id(identifier)
        ex = core.Experiment(identifier, root)
        ex.load()
        model = validate_model(payload.get('model'))
        if not model or not model.startswith('ollama/'):
            raise ValueError('Readable AI proof drafts require an Ollama model; use Find Ollama and select a local model')
        local = model.removeprefix('ollama/')
        if re.search(r'[-_:]cloud$', local):
            raise ValueError('Select an installed LOCAL Ollama model, not a cloud model')
        return [sys.executable, 'scripts/leanify_explain.py', identifier, '--model', local], identifier
    if action in ('new', 'run'):
        informal = payload.get('informal', '')
        if not isinstance(informal, str) or not informal.strip() or len(informal) > 20000:
            raise ValueError('Enter a mathematical statement (maximum 20,000 characters)')
        if identifier is None or identifier == '':
            identifier = core.next_id(root)
        core.validate_id(identifier)
        if (root / 'problems' / identifier).exists():
            if not archive_legacy_orphan(root, identifier):
                raise ValueError('That problem already exists; select the existing experiment, or inspect the directory before retrying')
        args += [informal, '--id', identifier]
    else:
        core.validate_id(identifier)
        ex = core.Experiment(identifier, root)
        ex.load()
        args.append(identifier)
        if action == 'continue' and not ex.lock.exists():
            raise ValueError('Human semantic approval is required before continue')
        if action in ('statement', 'statement-check') and ex.lock.exists():
            raise ValueError('Statement is already approved; stage A is frozen')
        if action == 'verify' and not ex.lock.exists():
            raise ValueError('Human semantic approval required before verify')
    if action in ('run', 'statement', 'continue'):
        model = validate_model(payload.get('model'))
        if model:
            args += ['--model', model]
    if action == 'bench-imports':
        imports = payload.get('imports')
        if not isinstance(imports, list) or not 1 <= len(imports) <= 12:
            raise ValueError('Supply 1-12 target Mathlib modules')
        for name in imports:
            if not isinstance(name, str) or not IMPORT_PATTERN.fullmatch(name):
                raise ValueError(f'Invalid Mathlib import: {name}')
            args += ['--import', name]
        repeats = payload.get('repeats', 3)
        if not isinstance(repeats, int) or not 1 <= repeats <= 20:
            raise ValueError('Repeats must be between 1 and 20')
        args += ['--repeats', str(repeats)]
    return args, identifier


def parse_console_command(root, command):
    """Constrained Leanify CLI console, NOT an arbitrary operating-system shell."""
    if not isinstance(command, str) or len(command) > 20000:
        raise ValueError('Invalid command')
    tokens = shlex.split(command)
    if not tokens:
        raise ValueError('Empty command')
    if tokens[:3] == ['python3', 'scripts/leanify.py']:
        tokens = tokens[2:]
    if tokens[0] not in COMMANDS:
        raise ValueError('Only Leanify CLI commands are supported (not arbitrary shell commands)')
    # Use argparse from the authoritative controller to validate options? It calls the
    # controller only *after* we have recognized a whitelist command. No shell is used.
    action = tokens[0]
    # The approval command is intentionally absent; use the audited review dialog.
    if action in ('new', 'run'):
        # Require explicit --id for reproducible job output and log association.
        try:
            ind = tokens.index('--id')
            identifier = tokens[ind + 1]
        except (ValueError, IndexError):
            raise ValueError('Console new/run commands require --id THMnnn; use New Theorem otherwise')
        core.validate_id(identifier)
        if (root / 'problems' / identifier).exists():
            raise ValueError('The requested ID already exists')
    else:
        if len(tokens) < 2:
            raise ValueError('Expected a theorem ID')
        identifier = core.validate_id(tokens[1])
        ex = core.Experiment(identifier, root)
        ex.load()
        if action == 'continue' and not ex.lock.exists():
            raise ValueError('Approval required before proof generation')
        if action in ('statement', 'statement-check') and ex.lock.exists():
            raise ValueError('Statement is frozen')
        if action == 'verify' and not ex.lock.exists():
            raise ValueError('Approval required before verification')
    return [sys.executable, 'scripts/leanify.py'] + tokens, identifier


def approval_command(root, payload):
    identifier = core.validate_id(payload.get('id'))
    if payload.get('phrase') != f'APPROVE {identifier}' or payload.get('reviewed') is not True:
        raise ValueError('Review the source and type the exact approval phrase')
    ex = core.Experiment(identifier, root)
    if ex.lock.exists():
        raise ValueError('Statement already approved')
    ex.load()
    report = safe_read_json(ex.statement_report)
    if not report or report.get('status') != 'statement_elaborated_semantic_review_pending':
        raise ValueError('A passing statement check is required before approval')
    source = ex.source()
    spec = ex.spec.read_text(encoding='utf-8')
    if payload.get('source_sha256') != hashlib.sha256(source.encode('utf-8')).hexdigest():
        raise ValueError('Source changed since it was shown; reopen the review dialog')
    if payload.get('spec_sha256') != hashlib.sha256(spec.encode('utf-8')).hexdigest():
        raise ValueError('Specification changed since it was shown; reopen the review dialog')
    ex.integrity(ex.load(), source, stage='statement')
    return [sys.executable, 'scripts/leanify.py', 'approve', identifier], identifier


class APIHandler(BaseHTTPRequestHandler):
    server_version = 'LeanifyUI/0.4.2'

    def log_message(self, format, *args):
        # Avoid printing every poll into the server terminal.
        if not self.path.startswith('/api/'):
            super().log_message(format, *args)

    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(data)

    def guarded(self):
        try:
            requested_host = urlsplit('http://' + self.headers.get('Host', ''))
            host = requested_host.hostname
            port = requested_host.port
        except ValueError:
            host, port = None, None
        if host not in ('127.0.0.1', 'localhost') or port != self.server.server_port:
            self.send_json({'error': 'Only localhost requests are accepted'}, 403)
            return False
        origin = self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',
                                     f'http://localhost:{self.server.server_port}'):
            self.send_json({'error': 'Cross-origin request denied'}, 403)
            return False
        return True

    def do_GET(self):
        if not self.guarded():
            return
        uri = urlsplit(self.path)
        query = parse_qs(uri.query)
        root = self.server.project_root
        try:
            if uri.path == '/api/ollama':
                self.send_json(ollama_models())
            elif uri.path == '/api/state':
                self.send_json({'problems': problem_list(root),
                                'jobs': self.server.jobs.list(),
                                'next_id': core.next_id(root)})
            elif uri.path.startswith('/api/problem/'):
                identifier = uri.path.removeprefix('/api/problem/')
                self.send_json(describe_problem(root, identifier))
            elif uri.path == '/api/log':
                identifier = query.get('id', [''])[0]
                name = query.get('name', [''])[0]
                self.send_json(problem_log(root, identifier, name))
            elif uri.path.startswith('/api/job/'):
                self.send_json(self.server.jobs.get(uri.path.removeprefix('/api/job/')))
            elif uri.path == '/' or uri.path in ('/index.html', '/app.js', '/style.css', '/latex.js'):
                file = ASSETS / (uri.path.lstrip('/') or 'index.html')
                if not file.is_file():
                    raise FileNotFoundError(str(file))
                content_type = 'text/html' if file.suffix == '.html' else 'text/javascript' if file.suffix == '.js' else 'text/css'
                content = file.read_bytes()
                if file.suffix == '.html':
                    content = content.replace(b'__SESSION_TOKEN__', self.server.session_token.encode('ascii'))
                self.send_response(200)
                self.send_header('Content-Type', content_type + '; charset=utf-8')
                self.send_header('Content-Length', str(len(content)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_json({'error': 'Not found'}, 404)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            self.send_json({'error': str(exc)}, 400)

    def do_POST(self):
        if not self.guarded():
            return
        if self.headers.get('X-Leanify-Token') != self.server.session_token:
            self.send_json({'error': 'Missing dashboard session token'}, 403)
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            if length < 1 or length > MAX_JSON_BODY:
                raise ValueError('Invalid request body length')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError('Expected JSON object')
            if self.path == '/api/action':
                args, identifier = make_action(self.server.project_root, data)
                job = self.server.jobs.start(args, identifier)
            elif self.path == '/api/console':
                args, identifier = parse_console_command(self.server.project_root, data.get('command'))
                job = self.server.jobs.start(args, identifier)
            elif self.path == '/api/approve':
                args, identifier = approval_command(self.server.project_root, data)
                job = self.server.jobs.start(args, identifier, approve_text=data['phrase'])
            elif self.path == '/api/cancel':
                job = self.server.jobs.cancel(data.get('job_id'))
            else:
                self.send_json({'error': 'Not found'}, 404)
                return
            self.send_json({'job': job}, 202)
        except RuntimeError as exc:
            self.send_json({'error': str(exc)}, 409)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self.send_json({'error': str(exc)}, 400)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Local Leanify experiment dashboard')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('Port must be in 1..65535')
    if not (ROOT / 'scripts' / 'leanify.py').exists():
        parser.error('Missing Leanify CLI controller')
    server = ThreadingHTTPServer(('127.0.0.1', args.port), APIHandler)
    server.project_root = ROOT
    server.jobs = Jobs(ROOT)
    server.session_token = secrets.token_urlsafe(32)
    # The UI uses a per-process token embedded in the original page, not on a
    # general API or another origin; no arbitrary shell execution is exposed.
    print(f'Leanify dashboard: http://127.0.0.1:{args.port}/', flush=True)
    print('Localhost only; terminate with Ctrl+C. One managed task at a time.', flush=True)
    if not args.no_browser:
        import webbrowser
        webbrowser.open(f'http://127.0.0.1:{args.port}/')
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print('\nStopping dashboard; make sure long-running jobs have finished.', flush=True)
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
