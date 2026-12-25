"""Inspect immutable UTF-8 release snapshots without executing their contents."""
import asyncio
import hashlib
import json
import os
import re
import stat
from packaging.version import Version, InvalidVersion
from pathlib import Path
from tempfile import TemporaryDirectory

LIMIT = 1024 * 1024
SECRET = re.compile(r"""(?ix)(?:\b(?:[\w-]*password|[\w-]*secret|[\w-]*token|api[_-]?key)["']?\s*[:=]\s*["']?(?!\$)[^\s"']{8,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)""")
PIN = re.compile(r"([a-zA-Z0-9][\w.-]*)==([0-9][a-zA-Z0-9.+!-]*)", re.ASCII)


def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid directory")
    files = {}
    pending = [root]
    entries = total = 0
    while pending:
        for p in pending.pop().iterdir():
            entries += 1
            meta = p.lstat()
            if entries > 10000 or p.is_symlink() or p.is_junction():
                raise ValueError("Unsafe inventory")
            if stat.S_ISDIR(meta.st_mode):
                pending.append(p)
            elif stat.S_ISREG(meta.st_mode):
                total += meta.st_size
                if meta.st_size > LIMIT or total > 64 * LIMIT:
                    raise ValueError("Input limit exceeded")
                files[p.relative_to(root).as_posix()] = p
            else:
                raise ValueError("Unsupported input")
    if not files:
        raise ValueError("Empty inventory")
    return files


def read_file(p):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(p, flags), "rb") as source:
        data = source.read(LIMIT + 1)
    if len(data) > LIMIT or b"\x00" in data:
        raise ValueError("Unsupported data")
    return data


def inspect_file(p):
    data = read_file(p)
    findings = []
    packages = set()
    for i, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
        if SECRET.search(line):
            findings.append(("secret", i))
        if p.name.lower() == "requirements.txt":
            spec = line.strip()
            if not spec or spec.startswith("#"):
                continue
            match = PIN.fullmatch(spec)
            if not match:
                findings.append(("pin", i))
            else:
                try:
                    Version(match[2])
                except InvalidVersion:
                    findings.append(("pin", i))
                    continue
                key = re.sub("[-_.]+", "-", match[1].lower())
                if key in packages:
                    findings.append(("duplicate", i))
                packages.add(key)
        if len(findings) > 1000:
            raise ValueError("Finding limit exceeded")
    return hashlib.sha256(data).hexdigest(), findings


def pairs(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate path")
    return dict(items)


def baseline(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing baseline")
    obj = json.loads(read_file(path), object_pairs_hook=pairs)
    if not isinstance(obj, dict) or not obj or len(obj) > 10000 or any(
        not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v) for v in obj.values()
    ):
        raise ValueError("Invalid baseline")
    return obj


async def collect(root, workers=8, progress=None):
    if not 1 <= workers <= 32:
        raise ValueError("Invalid concurrency")
    files = await asyncio.to_thread(inventory, root)
    stream = iter(sorted(files.items()))
    records = {}

    async def worker():
        for name, path in stream:
            records[name] = await asyncio.to_thread(inspect_file, path)
            if progress:
                progress(len(records), len(files))

    tasks = [asyncio.create_task(worker()) for _ in range(workers)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for result in results:
        if isinstance(result, BaseException):
            raise result
    return records


async def approve(root, dest):
    if dest.resolve().is_relative_to(root.resolve()):
        raise ValueError("Keep the baseline outside the input")
    records = await collect(root)
    if any(f for _, f in records.values()):
        raise ValueError("Policy violations")
    payload = json.dumps({k: v[0] for k, v in records.items()}, sort_keys=True)
    if len(payload) > LIMIT:
        raise ValueError("Baseline too large")
    with dest.open("x", encoding="utf-8") as out:
        out.write(payload)


async def scan(root=None, policy=None, simulate=False, workers=8, progress=None):
    if simulate:
        if root is not None or policy is not None:
            raise ValueError("Ambiguous input")
        with TemporaryDirectory() as d:
            folder = Path(d) / "release"
            folder.mkdir()
            lock = folder / "requirements.txt"
            lock.write_bytes(b"example==1.0\n")
            ref = Path(d) / "approved.json"
            await approve(folder, ref)
            lock.write_bytes(b"example>=1.0\n")
            (folder / "settings.ini").write_bytes(b"api_key=SYNTHETIC_ONLY\n")
            return await scan(folder, ref, workers=workers, progress=progress)
    if not root or not policy or policy.resolve().is_relative_to(root.resolve()):
        raise ValueError("Require a separate baseline")
    expected = await asyncio.to_thread(baseline, policy)
    records = await collect(root, workers, progress)
    issues = []
    counts = {}
    for name in sorted(set(expected) | set(records)):
        digest, hits = records.get(name, (None, []))
        if digest != expected.get(name):
            hits.append(("removed" if not digest else "added" if name not in expected else "changed", 0))
        for rule, line in hits:
            counts[rule] = counts.get(rule, 0) + 1
            if len(issues) < 200:
                issues.append(dict(file=name, rule=rule, line=line))
    return dict(status="block" if issues else "pass", files=len(records),
                counts=counts, total=sum(counts.values()), findings=issues)
