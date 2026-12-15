#!/usr/bin/env python3
"""Blocking check: the version inside an archive = the version in its file name = the version live.

  python3 _checks/release_triplet.py <archive.zip> [--live https://makkouk-academy.surge.sh]

Reads the four version-bearing files and the ledger header inside the zip, the version in the
file name, and (with --live) the version the live site serves. Any mismatch exits 1.
"""
import io, json, re, subprocess, sys, zipfile

FILES = ('data.js', 'tracks.js', 'index.html', 'service-worker.js')
LEDGER = 'assets/MAKKOUK_ACADEMY/08_Quality/REVIEW_LEDGER.html'
VER = re.compile(r'2\.46\.\d+')


def versions_from_zip(path):
    out = {}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for f in FILES:
            if f not in names:
                out[f] = None
                continue
            txt = z.read(f).decode('utf-8', 'ignore')
            found = VER.findall(txt)
            out[f] = found[0] if found else None
        if LEDGER in names:
            txt = z.read(LEDGER).decode('utf-8', 'ignore')
            m = re.search(r'البناء (2\.46\.\d+)', txt)
            out['ledger'] = m.group(1) if m else None
        else:
            out['ledger'] = None
    return out


def live_version(url):
    r = subprocess.run(['curl', '-s', '--max-time', '20', url.rstrip('/') + '/data.js?cb=triplet'],
                       capture_output=True, text=True)
    m = VER.search(r.stdout or '')
    return m.group(0) if m else None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print('usage: release_triplet.py <archive.zip> [--live URL]'); sys.exit(2)
    path = args[0]
    m = re.search(r'2\.46\.\d+', path.rsplit('/', 1)[-1])
    name_ver = m.group(0) if m else None
    inside = versions_from_zip(path)
    live = None
    if '--live' in sys.argv:
        live = live_version(sys.argv[sys.argv.index('--live') + 1])
    seen = set(v for v in inside.values() if v) | {name_ver}
    ok = name_ver is not None and all(v == name_ver for v in inside.values()) and (live is None or live == name_ver)
    print(json.dumps({'file_name': name_ver, 'inside': inside, 'live': live, 'ok': ok}, ensure_ascii=False))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
