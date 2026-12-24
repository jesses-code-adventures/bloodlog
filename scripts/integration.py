"""Exercise the native streaming CLI and its terminal/process behavior."""
import json
import os
from pathlib import Path
import select
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BIN = str(ROOT / ".build/bloodlog")
LINE = b'{"time":"2024-01-02T15:04:05.123Z","level":"WARN","msg":"hello world","status":503}\n'
PLAIN = b'Jan 02 15:04:05.123 |WARN| hello world status=503\n'


def run(data, *args, env=None):
    return subprocess.run([BIN, *args], input=data, capture_output=True, env=env, timeout=10)


def main():
    result = run(LINE, "--no-color")
    assert result.returncode == 0 and result.stdout == PLAIN, result
    assert b'\x1b[38;2;255;136;0mWARN' in run(LINE, "--color=always").stdout
    env = dict(os.environ, NO_COLOR="1", FORCE_COLOR="1")
    assert b'\x1b[' not in run(LINE, env=env).stdout
    assert b'\x1b[' in run(LINE, "--color=always", env=env).stdout
    assert run(b'', '--color=bad').returncode != 0
    assert run(b'', '--unknown').returncode != 0
    assert b'Usage:' in run(b'', '--help').stdout
    mixed = b'building...\n\n{broken json\n' + LINE + b'plain\r\n\xff\xfe\nlast'
    assert run(mixed, '--no-color').stdout == b'building...\n\n{broken json\n' + PLAIN + b'plain\r\n\xff\xfe\nlast\n'
    long_message = 'x' * (70 * 1024)
    result = run(json.dumps({'time': '2024-01-02T15:04:05Z', 'msg': long_message}).encode())
    assert result.returncode == 0 and long_message.encode() in result.stdout
    result = run(b'x' * (1024 * 1024 + 1))
    assert result.returncode != 0 and b'exceeds 1 MiB' in result.stderr

    # Flush a completed line even though the producer keeps stdin open.
    proc = subprocess.Popen([BIN, '--no-color'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for byte in LINE:
            proc.stdin.write(bytes([byte]))
            proc.stdin.flush()
        assert select.select([proc.stdout], [], [], 3)[0], 'line was buffered until EOF'
        assert proc.stdout.readline() == PLAIN
        proc.stdin.close()
        assert proc.wait(timeout=3) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()

    # A closed downstream reader is a successful early finish, without SIGPIPE.
    proc = subprocess.Popen([BIN], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    proc.stdout.close()
    proc.stdin.write(LINE)
    proc.stdin.close()
    assert proc.wait(timeout=3) == 0, proc.stderr.read()
    print('PASS: native CLI, mixed/binary input, long lines, color controls, streaming before EOF, broken pipes')


if __name__ == '__main__':
    main()
