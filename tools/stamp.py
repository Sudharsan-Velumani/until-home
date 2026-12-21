"""Cache-busting: append ?v=<content hash> to every local module import, script/style link and model fetch in the app,
so browsers (and GitHub Pages' 10-minute cache) always load matching files after an update. Run after every edit."""
import hashlib, pathlib, re, sys
APP = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "app")
h = lambda p: hashlib.sha1(p.read_bytes()).hexdigest()[:8]
PAT = re.compile(r'''(["'])((?:\.{1,2}/|js/|css/)[\w./-]+\.(?:js|mjs|css|json|onnx))(?:\?v=[0-9a-f]+)?\1''')
# hash leaf files first so importers pick up their dependencies' new hashes (two passes settle the chain)
files = sorted(APP.glob("js/*.js")) + [APP / "index.html"]
for _ in range(3):
    for f in files:
        src = f.read_text(encoding="utf-8")
        def rep(m):
            target = (f.parent / m.group(2)).resolve()
            if not target.exists() or "vendor" in m.group(2):
                return m.group(0)
            return f'{m.group(1)}{m.group(2)}?v={h(target)}{m.group(1)}'
        out = PAT.sub(rep, src)
        if out != src:
            f.write_text(out, encoding="utf-8")
print("stamped", len(files), "files")
