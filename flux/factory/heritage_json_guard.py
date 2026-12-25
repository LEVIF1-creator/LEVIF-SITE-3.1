"""Candidate guard for preserved JSON-based legacy FLUX calculation sources.

This is not a product nor a commercial approval. The old run() stays unchanged;
a later TITAN intake must match the source hash and preserve the original ZIP.
"""
import json, os, sys, tempfile
from pathlib import Path
MAX_INPUT=32*1024**2
MAX_ROWS=100_000
MAX_NUMBER=10**12
MAX_RESULT=2**53-1
MAX_TEXT=200

def _pairs(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:raise ValueError('Clé JSON dupliquée')
        obj[key]=value
    return obj

def _invalid_constant(_):raise ValueError('Constante JSON non finie')

def _walk(value,number_limit,depth=0):
    if depth>8:raise ValueError('Profondeur JSON excessive')
    if isinstance(value,dict):
        if len(value)>MAX_ROWS:raise ValueError('Trop de champs')
        for k,v in value.items():
            _walk(k,number_limit,depth+1);_walk(v,number_limit,depth+1)
    elif isinstance(value,list):
        if len(value)>MAX_ROWS:raise ValueError('Trop de lignes')
        for item in value:_walk(item,number_limit,depth+1)
    elif type(value) is str:
        if len(value)>MAX_TEXT or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in value):raise ValueError('Texte hors limites')
    elif type(value) in (int,float):
        # Compare integers before float operations; arbitrary huge integers fail safely.
        if not -number_limit<=value<=number_limit:raise ValueError('Nombre hors plage')
    elif value is None:pass
    else:raise ValueError('Type JSON non autorisé')

def read_input(path):
    with Path(path).open('rb') as f:raw=f.read(MAX_INPUT+1)
    if len(raw)>MAX_INPUT:raise ValueError('Fichier trop volumineux')
    d=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=_pairs,parse_constant=_invalid_constant)
    _walk(d,MAX_NUMBER)
    return d

def encode_result(value):
    _walk(value,MAX_RESULT)
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8')
    if len(raw)>MAX_INPUT:raise ValueError('Résultat trop volumineux')
    return raw

def write_exclusive(path,raw):
    # The temporary file is fully written and flushed before an atomic,
    # non-overwriting publication in the same directory. Fail closed on file
    # systems without hardlink support; never create a partial target.
    path=Path(path);tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.flux-result-',suffix='.tmp',delete=False) as f:
            tmp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
        os.link(tmp,path)
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)

def main(run,mode=None,sku=None,output_file=False,raw_result=False,args=None):
    args=sys.argv[1:] if args is None else list(args)
    try:
        if len(args)!=(2 if output_file else 1):raise ValueError('Arguments incorrects')
        value=read_input(args[0]);result=run(value,mode) if mode is not None else run(value)
        if raw_result or output_file:payload=result
        else:payload={'resultat':result} if sku is None else {'sku':sku,'resultat':result}
        raw=encode_result(payload)
        if output_file:write_exclusive(args[1],raw)
        else:sys.stdout.buffer.write(raw+b'\n')
        return 0
    except (OSError,ValueError,TypeError,KeyError,OverflowError,ZeroDivisionError,RecursionError):
        # Never echo the user's source contents, identifiers or path.
        print('Entrée ou résultat refusé : vérifier le format et les limites.',file=sys.stderr)
        return 2
