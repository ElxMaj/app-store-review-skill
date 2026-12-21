"""Build the portable plugin using only reviewed public files."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

root = Path(__file__).parent
plugin = root / 'plugin'
manifest = json.loads((plugin / 'plugin.json').read_text())
output = root / 'dist' / f"{manifest['name']}-{manifest['version']}.zip"
output.parent.mkdir(exist_ok=True)
with ZipFile(output, 'w') as archive:
    for name in ('plugin.json', 'mcp.json', 'assets/icon.png', 'skills/app-store-review/SKILL.md', 'LICENSE'):
        entry = ZipInfo(name)
        entry.external_attr = 0o100644 << 16
        source = {
            'LICENSE': root.parent / 'LICENSE',
            'skills/app-store-review/SKILL.md': plugin / 'instructions.md',
        }.get(name, plugin / name)
        data = source.read_bytes()
        archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
print(output)
