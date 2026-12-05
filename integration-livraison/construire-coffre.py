"""Bundle server-side only; never commit the manifest, archive inputs or output."""
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path
src, manifest, output = map(Path, sys.argv[1:])
rows = json.loads(manifest.read_text())
assert len(rows) == 146
parts, index, paylinks, prices = [], [], set(), set()
offset = 0
for sku, v in sorted(rows.items()):
    assert re.fullmatch(r'(flux|yossi)-(site|outil)-[a-z0-9-]+', sku) and sku != 'flux-outil-f29'
    filename = (src / v['private_key']).resolve()
    assert filename.is_relative_to(src.resolve())
    data = filename.read_bytes()
    assert 0 < len(data) <= 3 * 1024 * 1024 and len(data) == v['bytes']
    sha = hashlib.sha256(data).hexdigest()
    assert sha == v['sha256']
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.namelist() and z.testzip() is None
    price, link, amount = v['stripe_price_id'], v['payment_link_id'], v['amount']
    assert price not in prices and link not in paylinks and isinstance(amount, int) and amount > 0 and v['currency'] == 'eur'
    prices.add(price)
    paylinks.add(link)
    index.append(dict(sku=sku, price=price, link=link, amount=amount, sha256=sha, offset=offset, length=len(data), provisional=v['provisional']))
    parts.append(data)
    offset += len(data)
header = json.dumps(index, ensure_ascii=True, separators=(',', ':')).encode('ascii')
blob = b'LEVIFPK1'+len(header).to_bytes(4, 'big')+header+b''.join(parts)
assert len(blob) <= 8 * 1024 * 1024
output.write_bytes(blob)
print(f'{len(index)} ZIPs, {len(blob)} bytes, SHA-256 {hashlib.sha256(blob).hexdigest()}')
