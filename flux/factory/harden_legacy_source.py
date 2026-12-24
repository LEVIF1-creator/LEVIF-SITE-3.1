"""Versioned hardening for old static compiler code; never replace the original archive."""

def hardened(source):
    pairs=(
        ('    if n<0: raise ValueError("negative input")','    if not 0 <= n <= 10**12: raise ValueError("integer outside supported bounds")'),
        ('    with src.open(encoding="utf-8-sig",newline="") as f:', '    if src.stat().st_size>32*1024**2:raise ValueError("input exceeds 32 MiB")\n    with src.open(encoding="utf-8-sig",newline="") as f:'),
        ('        rows=list(reader)', '''        rows=[]
        for row in reader:
            if len(rows)>=100000:raise ValueError("maximum 100000 rows")
            if None in row or any(not isinstance(v,str) or len(v)>200 or any(ord(c)<32 for c in v) for v in row.values()):raise ValueError("invalid or unsupported CSV cell")
            if any(v.lstrip().startswith(("=","+","-","@")) for v in row.values()):raise ValueError("unsafe CSV input")
            rows.append(row)'''),
        ('    out=[]', '''    class BoundedRows(list):
        def append(self,row):
            if len(self)>=200000:raise ValueError("maximum 200000 output rows")
            super().append(row)
    out=BoundedRows()'''),
    )
    for old,new in pairs:
        if source.count(old)!=1:raise ValueError('legacy compiler template mismatch')
        source=source.replace(old,new,1)
    return source
