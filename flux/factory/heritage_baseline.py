"""Private, bounded baseline requalification of exact historical FLUX archives.

Original test replay + installed launcher and archive integrity. Not independent
business acceptance; never implies sale, publication or a new product.
"""
import io,json,os,re,sys,subprocess,tempfile,time,zipfile
from pathlib import Path,PurePosixPath
import heritage_recovery as recovery
import heritage_failure as failure
import heritage_qualification as deep

PROFILES=json.loads(Path(__file__).with_name('heritage-baseline-profiles.json').read_text(encoding='utf8'))
START=deep.START
# Pinned, non-yanked distribution files from official versioned PyPI metadata.
# Only the exact original requirements below and the F15 core revision may provision these packages.
WHEEL_LOCK = {
    'tzdata-2026.6-py2.py3-none-any.whl': ('https://files.pythonhosted.org/packages/0a/66/9a06c2227fedfd4919f0eaaa8b94377d9730882a7e4f95823c9a331ab5e1/tzdata-2026.6-py2.py3-none-any.whl', 348210, '0a10eec6e13ef16b627fabed9a5f2ba61a62b1c67f327305f4e7e412a70b4aec'),
    'pypdf-6.21.4-py3-none-any.whl': ('https://files.pythonhosted.org/packages/3f/4b/77e8ad4ac42c9d93600f40541a50e9feb3a61d2bbee2d76f659346072051/pypdf-6.21.4-py3-none-any.whl', 410430, '33e4fb41ca352810eb4e9838aa0d82d6888a5f8bf682f43e99cce5faa666255c'),
    'openpyxl-3.1.5-py2.py3-none-any.whl': ('https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl', 250910, '5282c12b107bffeef825f4617dc029afaf41d0ea60823bbb665ef3079dc79de2'),
    'et_xmlfile-2.0.0-py3-none-any.whl': ('https://files.pythonhosted.org/packages/c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/et_xmlfile-2.0.0-py3-none-any.whl', 18059, '7a91720bc756843502c3b7504c77b8fe44217c85c537d85037f0f536151b2caa'),
    'fonttools-4.61.1-py3-none-any.whl': ('https://files.pythonhosted.org/packages/c7/4e/ce75a57ff3aebf6fc1f4e9d508b8e5810618a33d900ad6c19eb30b290b97/fonttools-4.61.1-py3-none-any.whl', 1148996, '17d2bf5d541add43822bcf0c43d7d847b160c9bb01d15d5007d84e2217aaa371'),
    'pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl': ('https://files.pythonhosted.org/packages/e6/99/fdf65cc539e266ab93546c261bdf98411fe165c6e4e13f9dbf597097192b/pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl', 7144542, '42d63be3af4f9b951b199b0a9d23365d37ab14687e6d77b74940432c8515c4ca'),
    'pillow-13.0.0-cp312-cp312-win32.whl': ('https://files.pythonhosted.org/packages/01/bc/9c2a969cb1b70201d04fa17fd5aedf02a732870b8da86bceaaa30b0ca385/pillow-13.0.0-cp312-cp312-win32.whl', 6515423, '02464da86f561f410e13b061ec37c3068a9cb557a095494157742d07b3c24a27'),
    'pillow-13.0.0-cp312-cp312-win_amd64.whl': ('https://files.pythonhosted.org/packages/ff/cd/73a79ecdc822076002eb24b5e1e4a530b0bb5310fcb6d239abbec877110b/pillow-13.0.0-cp312-cp312-win_amd64.whl', 7272166, 'ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b'),
    'pillow-13.0.0-cp312-cp312-win_arm64.whl': ('https://files.pythonhosted.org/packages/4a/a3/be5a1236efd085b3984e4305da8f179ae9dab80c991d2ad78f2bd5c4c843/pillow-13.0.0-cp312-cp312-win_arm64.whl', 2698943, 'c3bc8ee0271387e0b1e3ad0ff893645990a656e79bf9c42f4f734a3642b11d51'),
}
DEPENDENCY_PROFILES={
 'CADRES-TIRAGE-V1':('pypdf==6.21.4',('pypdf-6.21.4-py3-none-any.whl',),'pypdf','pypdf','6.21.4'),
 'FORMULES-PROTEGEES-V1':('openpyxl==3.1.5',('openpyxl-3.1.5-py2.py3-none-any.whl','et_xmlfile-2.0.0-py3-none-any.whl'),'openpyxl','openpyxl','3.1.5'),
 'FUSIONS-TABLEUR-V1':('openpyxl==3.1.5',('openpyxl-3.1.5-py2.py3-none-any.whl','et_xmlfile-2.0.0-py3-none-any.whl'),'openpyxl','openpyxl','3.1.5'),
 'COUVERTURE-POLICES-V1':('fonttools==4.61.1',('fonttools-4.61.1-py3-none-any.whl',),'fonttools','fontTools','4.61.1'),
 'DIFF-VISUEL-V1':('Pillow==13.0.0',None,'pillow','PIL','13.0.0'),
 'MARGES-ALPHA-V1':('Pillow==13.0.0',None,'pillow','PIL','13.0.0'),
}
class DependencyUnavailable(OSError):pass

def pillow_wheel():
    import platform
    if sys.version_info[:2]!=(3,12):raise ValueError('unsupported Pillow runtime')
    machine=platform.machine().lower()
    if os.name=='nt':
        tag={'amd64':'win_amd64','x86_64':'win_amd64','arm64':'win_arm64','aarch64':'win_arm64','x86':'win32','i386':'win32','i686':'win32'}.get(machine)
    elif sys.platform=='linux' and machine in ('x86_64','amd64'):
        tag='manylinux_2_27_x86_64.manylinux_2_28_x86_64'
    else:tag=None
    if not tag:raise ValueError('unsupported Pillow platform')
    return 'pillow-13.0.0-cp312-cp312-'+tag+'.whl'

def verified_wheel(name,cache):
    import urllib.request
    from urllib.parse import urlparse
    from archive_key_windows import private_path,bounded,secure_create
    url,size,digest=WHEEL_LOCK[name]
    path=private_path(Path(cache)/name)
    def checked(data):
        if len(data)!=size or recovery.sha(data)!=digest:raise ValueError('dependency wheel checksum mismatch')
        return data
    if path.exists():return checked(bounded(path,size))
    # Never follow a redirect outside this verified immutable URL. No credentials.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kw):raise DependencyUnavailable('dependency redirect refused')
    u=urlparse(url)
    if u.scheme!='https' or u.hostname!='files.pythonhosted.org' or u.username or u.password or u.port or not u.path.endswith('/'+name):raise ValueError('dependency URL mismatch')
    try:
        opener=urllib.request.build_opener(NoRedirect())
        start=time.monotonic();parts=[];count=0
        with opener.open(urllib.request.Request(url,headers={'User-Agent':'LEVIF-FLUX-TITAN-heritage'}),timeout=10) as response:
            while True:
                if time.monotonic()-start>35:raise DependencyUnavailable('dependency download deadline')
                chunk=response.read(min(262144,size+1-count))
                if not chunk:break
                parts.append(chunk);count+=len(chunk)
                if count>size:raise ValueError('dependency wheel exceeded size')
    except (OSError,TimeoutError) as e:raise DependencyUnavailable('dependency unavailable') from e
    content=checked(b''.join(parts))
    try:secure_create(path,content)
    except FileExistsError:pass
    return checked(bounded(path,size))

def unpack_dependency(name,raw,dest):
    import stat
    # No wheel install scripts, .pth, unsafe paths, symlinks or overwrites.
    _,size,digest=WHEEL_LOCK[name]
    if len(raw)!=size or recovery.sha(raw)!=digest:raise ValueError('dependency wheel checksum mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())>5000 or sum(x.file_size for x in z.infolist())>64*1024**2:raise ValueError('dependency wheel bounds')
        seen=set()
        for item in z.infolist():
            # Reject paths normalized by ZipInfo on Windows (or truncated NULs).
            name=item.orig_filename
            if name!=item.filename:raise ValueError('normalized dependency member')
            path=PurePosixPath(name)
            if not name or name.startswith('/') or '\\' in name or ':' in name or any(x in ('.','..') or x.endswith((' ','.')) or any(ord(c)<32 or c in '<>"|?*' for c in x) or re.fullmatch(r'(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',x) for x in path.parts) or stat.S_ISLNK(item.external_attr>>16) or name.lower().endswith('.pth'):raise ValueError('unsafe dependency member')
            canon=path.as_posix().casefold()
            if canon in seen:raise ValueError('duplicate dependency member')
            seen.add(canon);target=Path(dest).joinpath(*path.parts)
            if item.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f:f.write(z.read(item))

def prepare_dependencies(ident,work,root,guard,env,cache):
    profile=DEPENDENCY_PROFILES.get(ident)
    if profile is None:
        if (work/'requirements.txt').exists():raise ValueError('unapproved historical dependency')
        return
    requirement,wheels,distribution,module,version=profile
    if (work/'requirements.txt').read_text(encoding='utf8').strip()!=requirement:raise ValueError('historical requirements mismatch')
    if cache is None:raise ValueError('private dependency cache required')
    if wheels is None:wheels=(pillow_wheel(),)
    deps=root/'verified-deps';deps.mkdir()
    for name in wheels:unpack_dependency(name,verified_wheel(name,cache),deps)
    env['PYTHONPATH']=os.pathsep.join((str(guard),str(deps)));env['PYTHONNOUSERSITE']='1'
    # Assert imported module and exact version came from the verified wheel,
    # not a system interpreter, another project or globally installed package.
    probe=('import importlib,importlib.metadata as m,sys,pathlib; '
           'root=pathlib.Path(sys.argv[1]).resolve(); d=m.distribution(sys.argv[2]); '
           'assert d.version==sys.argv[4] and pathlib.Path(d.locate_file("")).resolve()==root; '
           'mod=importlib.import_module(sys.argv[3]); assert pathlib.Path(mod.__file__).resolve().is_relative_to(root)')
    r=subprocess.run([sys.executable,'-X','utf8','-B','-c',probe,str(deps),distribution,module,version],cwd=work,env=env,capture_output=True,timeout=20)
    if r.returncode:raise ValueError('verified dependency import failed')

# Exact original source -> corrected source. Never modify the recovered original.
FSYNC_REVISIONS={'D1234-PRETS-V1': ('6c6767dcc72b9d71614630bc88371d64c50662447f4e958829edbce3f39e7206', '1c26ea436f030b1d166598677103a06efb41d50b2376c20104b2fbc10bd2e9d1'), 'F1201-AVENANTS-V1': ('c6e8f8ea04e1129159c5f22668243195194926fb63ccb8c92be8f573c8b2e264', 'd778fc04a9b427f8d6444926747ef8b5a89c9c667e3381d6c47c436aaa6bcd28'), 'F25-PLACES-V1': ('990a5fcb2537ef065d27b66b060182e2fbd237b1091f0ade85e8d80c6a2f2b24', '2be7d21d7c70dfff8135d32e7e5bc21643c128ad8e0a46df95587f0e0d311806'), 'CHUTES-V1': ('b78a5d83109943d3c992e1b18dce22f649327eb16972171cbb7444c896059c70', '6dfb5bd9e55c99b8572a352670fd4a7c35663cb85a7bcc56e1bd7c245a57bbef'), 'CONSIGNES-V1': ('168a94917b0e1b47e5a651f14b415f018e1a5e369e546440c1e05e9de879334a', 'e8217ba948db875f2fc30716601bdc5b9426344004a3db675f2af7a46f2b4662'), 'E1310-EPREUVES-V1': ('eef9d02687b848f85f1d079a27ffd23a12fe5e14897bcbd113d1c9e8e3117512', '8568b3f33fcdee7e61ecfe044165741b95343ba7b040b240119d10cba3b2ca88'), 'RESERVE-STOCK-V1': ('2a5c0ed54ccc2f5965ecb95089c2e6114a9368dc28fba0d498711570d10704a1', '14957c9fe20e75f09363210fe0045b2f073b8dff0e0b26e4ff1d579e9ce04016')}
DIRECTORY_FSYNC_REVISIONS={'CRENEAUX-REPLANIFIER-V1': ('b423a7d18fdece4e2e3a61747a10d42631cf77fb6b1c2f78b20509958f241228', '283a23c03a650e32fb1ea9eaa054c010c70f75ad118b7c540f2650f0895a73dc', b"with tmp.open('rb') as f: os.fsync(f.fileno())", b"with tmp.open('r+b') as f: os.fsync(f.fileno())"), 'MESURES-ISOLER-V1': ('8ea34a9a5655216ce20ce34a95aee052be2398e6a56379f6ee1081d13f70bb2a', '9330df388f6ed76209f3cdc1495b82e1f19abbd0458d7924d92c998b730e467a', b"with tmp.open('rb') as f: os.fsync(f.fileno())", b"with tmp.open('r+b') as f: os.fsync(f.fileno())"), 'D1431-RECEPTIONS-V1': ('4278117472512b2f49387483bc8fb924f162f7202a54ad9531e3eeeae7669109', '05f6dc8b40f3a6ee34f0e5d98f94e85926894012e2197ce8b5131c0119ee7f62', b"with temp.open('rb') as f:os.fsync(f.fileno())", b"with temp.open('r+b') as f:os.fsync(f.fileno())"), 'TRACER-LOTS-V1': ('dacc4a0d8d26ca15f6359bd6ce93f178b42be0e2d5f36b0aba645e0a0b6d3832', 'fb504b6cd424635a433ec3e3f2715b64af30c01a03efabc99a773fe5d7ebb08a', b"with q.open('rb') as f:os.fsync(f.fileno())", b"with q.open('r+b') as f:os.fsync(f.fileno())")}
TZ_BASELINE_ID='HORAIRES-SALON-V1'
TZ_BASELINE_ORIGINAL='9bbd2519c37fa2ea2e08165cf94e6f808b2b723c7a863ff0c5a23016fddc3cda'
TZ_BASELINE_WHEEL='tzdata-2026.6-py2.py3-none-any.whl'

ORDER_BASELINE_ID='REGLES-OPTIONS-V1'
ORDER_ORIGINAL_SHA='c33350edccad9c92d5e31beb5289d3a93d79893e385910e2524eb7443901de43'
ORDER_CORRECTED_SHA='ae488bfdb34ed39d82e3542f795a3f2f3755b1029e530c5690c071c260e4c535'
ORDER_OLD=b'exclusions={i:0 for i in ids}'
ORDER_NEW=b'exclusions={i:0 for i in sorted(ids)}'

def patch_order(ident,source):
    if ident!=ORDER_BASELINE_ID or recovery.sha(source)!=ORDER_ORIGINAL_SHA or source.count(ORDER_OLD)!=1:raise ValueError('deterministic source changed')
    result=source.replace(ORDER_OLD,ORDER_NEW,1)
    if recovery.sha(result)!=ORDER_CORRECTED_SHA:raise ValueError('deterministic revision mismatch')
    return result

def expected_revision(ident):
    return 4 if ident==ORDER_BASELINE_ID else 3 if ident==TZ_BASELINE_ID else 2 if ident in FSYNC_REVISIONS or ident in DIRECTORY_FSYNC_REVISIONS else 1

FSYNC_OLD=b"with q.open('rb') as f:os.fsync(f.fileno())"
FSYNC_NEW=b"with q.open('r+b') as f:os.fsync(f.fileno())"
def revision_path(stage,ident,revision):
    if type(revision) is not int or revision not in (1,2,3,4):raise ValueError("unsupported baseline revision")
    return stage/"baseline"/(ident+"-baseline"+str(revision)+".zip")

def patch_fsync(ident,source):
    if ident in DIRECTORY_FSYNC_REVISIONS:expected,corrected,old,new=DIRECTORY_FSYNC_REVISIONS[ident]
    else:expected,corrected=FSYNC_REVISIONS[ident];old,new=FSYNC_OLD,FSYNC_NEW
    if recovery.sha(source)!=expected or source.count(old)!=1:raise ValueError("fsync source changed")
    result=source.replace(old,new,1)
    if recovery.sha(result)!=corrected:raise ValueError("fsync revision mismatch")
    return result
# Test-only circuit breaker, not a sandbox for untrusted code.
GUARD=b'''import socket,ipaddress
def local(a):
    if not isinstance(a,tuple):return False
    if a[0]=='localhost':return True
    try:return ipaddress.ip_address(a[0]).is_loopback
    except (ValueError,TypeError):return False
_c=socket.socket.connect;_ce=socket.socket.connect_ex;_s=socket.socket.sendto;_a=socket.getaddrinfo
def connect(self,address):
    if not local(address):raise OSError("FLUX offline qualification")
    return _c(self,address)
def connect_ex(self,address):
    if not local(address):raise OSError("FLUX offline qualification")
    return _ce(self,address)
def sendto(self,data,*args):
    if not args or not local(args[-1]):raise OSError("FLUX offline qualification")
    return _s(self,data,*args)
def addr(host,*args,**kw):
    if host is not None and not local((host,0)):raise OSError("FLUX offline qualification")
    return _a(host,*args,**kw)
socket.socket.connect=connect;socket.socket.connect_ex=connect_ex;socket.socket.sendto=sendto;socket.getaddrinfo=addr
'''

def timezone_baseline_members(ident,expected,original,cache,inspect,privacy):
    if ident!=TZ_BASELINE_ID or expected!=TZ_BASELINE_ORIGINAL:raise ValueError('timezone original identity')
    if cache is None:raise ValueError('private dependency cache required')
    raw=verified_wheel(TZ_BASELINE_WHEEL,cache)
    _,size,digest=WHEEL_LOCK[TZ_BASELINE_WHEEL]
    if len(raw)!=size or recovery.sha(raw)!=digest:raise ValueError('dependency wheel checksum mismatch')
    package={};dist='tzdata-2026.6.dist-info/'
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inspect(z);privacy(z)
        if z.testzip() or len(z.infolist())>1000:raise ValueError('dependency wheel integrity')
        required={'tzdata/__init__.py','tzdata/zoneinfo/Europe/Paris',dist+'licenses/LICENSE',dist+'licenses/licenses/LICENSE_APACHE',dist+'METADATA'}
        if not required<=set(z.namelist()):raise ValueError('dependency wheel incomplete')
        for entry in z.infolist():
            n=entry.filename
            if entry.orig_filename!=n or not (n.startswith('tzdata/') or n.startswith(dist)) or n.lower().endswith('.pth'):raise ValueError('unexpected dependency member')
            if not entry.is_dir():package[n]=z.read(entry)
    if set(package)&set(original):raise ValueError('dependency member collision')
    package['FLUX-FUSEAUX-FR.txt']=('LEVIF FLUX – Horaires de salon\nLe paquet officiel tzdata 2026.6 est fourni intact avec ses licences. Python utilise les données IANA du système si présentes, sinon la base locale. Aucune installation globale ni connexion ne sont nécessaires. Pour les évolutions futures des règles horaires, utiliser une nouvelle version qualifiée.\n').encode('utf8')
    return package,digest

def directory_launcher(app,parameters):
    """Independent interactive launcher for exact directory-based legacy CLIs."""
    return ('import subprocess,sys\nfrom pathlib import Path\nROOT=Path(__file__).resolve().parent\nAPP='+repr(app)+'\nPARAMETERS='+repr(tuple(parameters))+'\n'
      'def main():\n    requested=Path(input("Dossier des CSV sources : ").strip())\n    if requested.is_symlink():return 2\n    source=requested.resolve()\n    if not source.is_dir():return 2\n    args=["--dossier",str(source)]\n    for flag in PARAMETERS:\n        val=input(flag+" : ").strip()\n        if not val or len(val)>4096 or any(ord(c)<32 for c in val):return 2\n        if flag=="--lot":\n            values=[x.strip() for x in val.split(",")]\n            if not all(values) or len(values)>100:return 2\n            for x in values:args.extend([flag,x])\n        else:args.extend([flag,val])\n    if "--debut" in PARAMETERS:\n        margin=input("Marge en minutes (vide = 0) : ").strip()\n        if margin:\n            if not margin.isascii() or not margin.isdecimal() or len(margin)>9:return 2\n            args.extend(["--marge",margin])\n    target=Path(input("Nouveau rapport ZIP : ").strip())\n    if target.is_symlink():return 2\n    out=target.resolve()\n    if out.exists() or out.suffix.lower()!=".zip" or not out.parent.is_dir() or out.is_relative_to(source):return 2\n    return subprocess.run([sys.executable,"-X","utf8",str(ROOT/APP),*args,"--sortie",str(out)],cwd=ROOT).returncode\nif __name__=="__main__":sys.exit(main())\n').encode('utf8')

def fixture_digest(path,profile):
    if 'directory_args' not in profile:return recovery.sha(path.read_bytes())
    if path.is_symlink() or not path.is_dir():raise ValueError('invalid fixture directory')
    files={}
    for f in sorted(path.rglob('*')):
        if f.is_symlink():raise ValueError('symlink fixture')
        if f.is_file():files[f.relative_to(path).as_posix()]=recovery.sha(f.read_bytes())
    if not files:raise ValueError('empty fixture directory')
    return recovery.sha(recovery.canonical(files))

def command_inputs(profile,fixture,target):
    if 'directory_args' not in profile:return [str(fixture),'--sortie',str(target)],str(fixture)+'\n'+str(target)+'\n'
    options=profile['directory_args'];argv=['--dossier',str(fixture)];responses=[str(fixture)]
    for flag,value in options:argv.extend([flag,value]);responses.append(value)
    if any(flag=='--debut' for flag,value in options):responses.append('')
    argv.extend(['--sortie',str(target)]);responses.append(str(target))
    return argv,'\n'.join(responses)+'\n'

def build(raw,ident,expected_outer,inspect,privacy,revision=1,dependency_cache=None):
    if recovery.sha(raw)!=expected_outer:raise ValueError('original SHA mismatch')
    p=PROFILES[ident]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inspect(z);privacy(z)
        inner=[n for n in z.namelist() if n.endswith('.zip')]
        if len(inner)!=1:raise ValueError('wrapper')
        b=z.read(inner[0]);receipt=json.loads(z.read('RECETTE-LINUX.json'))
        if recovery.sha(b)!=p['inner_sha256'] or receipt.get('archive_sha256')!=p['inner_sha256'] or receipt.get('produit')!=ident or receipt.get('commande')!=p.get('command',[p['app'],p['fixture'],'--sortie']) or receipt.get('sorties')!=p['report_members'] or receipt.get('tests')!=p['tests'] or receipt.get('refuses_ecrasement') is not True:
            raise ValueError('receipt mismatch')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        inspect(z);privacy(z);names=[n for n in z.namelist() if not n.endswith('/')]
        parents={PurePosixPath(n).parts[0] for n in names}
        prefix=next(iter(parents))+'/' if len(parents)==1 and all('/' in n for n in names) else ''
        original={n.removeprefix(prefix):z.read(n) for n in names}
    if p['app'] not in original or ('directory_args' in p and not any(n.startswith(p['fixture']+'/') for n in original)) or ('directory_args' not in p and p['fixture'] not in original):raise ValueError('source incomplete')
    content=dict(original)
    if revision==2:
        content[p['app']]=patch_fsync(ident,original[p['app']])
    elif revision==4:
        content[p['app']]=patch_order(ident,original[p['app']])
    elif revision not in (1,3):raise ValueError("unsupported baseline revision")
    if revision==3 and ident!=TZ_BASELINE_ID:raise ValueError("timezone revision identity")
    new={'FLUX-START-WINDOWS.bat':START,'FLUX-LANCER.py':deep.launcher(p['app'],('entree',)),
      'FLUX-GUIDE-FR.txt':('LEVIF FLUX – '+ident+'\nDécompresser complètement. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Renseigner un fichier de données et un nouveau rapport ZIP. Consulter la notice originale et le fichier exemple. Aucun paiement, aucun envoi automatique. Qualification de base distincte de validation métier et licence commerciale.\n').encode('utf8'),
      'FLUX-FILIATION.json':recovery.canonical({'id':ident,'revision':'baseline-'+str(revision),'original_sha256':expected_outer,'inner_sha256':p['inner_sha256'],'original_members':{n:recovery.sha(b) for n,b in original.items()},'payment_enabled':False})}
    if 'directory_args' in p:
        new['FLUX-LANCER.py']=directory_launcher(p['app'],[flag for flag,value in p['directory_args']])
        new['FLUX-GUIDE-FR.txt']=('LEVIF FLUX – '+ident+'\nDécompresser complètement. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Renseigner le dossier des CSV sources puis les paramètres demandés. Début et fin au format de la notice ; une liste de lots séparés par des virgules si nécessaire. Choisir un nouveau rapport ZIP en dehors du dossier source. Consulter la notice originale et le dossier exemple. Aucun paiement, aucun envoi automatique. Qualification de base distincte de validation métier et licence commerciale.\n').encode('utf8')
    if revision==2:
        new['FLUX-REVISION.json']=recovery.canonical({'reason':'Windows writable handle for file sync; no overwrite guard changes','source':p['app'],'original_sha256':recovery.sha(original[p['app']]),'revised_sha256':recovery.sha(content[p['app']])})
    if revision==4:
        new['FLUX-REVISION.json']=recovery.canonical({'reason':'stable rule-key order across Python hash seeds; exact report values unchanged','source':p['app'],'original_sha256':recovery.sha(original[p['app']]),'revised_sha256':recovery.sha(content[p['app']])})
    if revision==3:
        package,digest=timezone_baseline_members(ident,expected_outer,original,dependency_cache,inspect,privacy)
        if set(package)&set(new):raise ValueError('dependency member collision')
        new.update(package)
        new['FLUX-REVISION.json']=recovery.canonical({'reason':'Windows IANA timezone data unavailable','wheel':TZ_BASELINE_WHEEL,'wheel_sha256':digest})
    if set(new)&set(original):raise ValueError('immutable version collision')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted({**content,**new}.items()):
            info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    data=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        inspect(z);privacy(z)
        if z.testzip() or any(z.read(n)!=b for n,b in content.items()):raise ValueError('candidate changed')
    return data

def shell_replay_environment(profile,work,root,env):
    """Use an existing Git-for-Windows POSIX shell in the isolated test only.

    This is not a test substitution: the original sh script and all assertions
    run unchanged, and the delivered launcher is tested natively afterwards.
    No system installation, registry edit, global PATH or privilege change.
    """
    expected=profile.get('shell_replay_sha256')
    if expected is None:return env
    script=work/'demarrer.sh'
    if recovery.sha(script.read_bytes())!=expected:raise ValueError('legacy shell source mismatch')
    if os.name!='nt':return env
    import shutil
    candidates=[]
    for key in ('ProgramW6432','ProgramFiles','ProgramFiles(x86)'):
        value=os.environ.get(key)
        if value:candidates.append(Path(value)/'Git'/'usr'/'bin')
    value=os.environ.get('LOCALAPPDATA')
    if value:candidates.append(Path(value)/'Programs'/'Git'/'usr'/'bin')
    def suitable(p):
        try:return p.is_absolute() and p.resolve()==p and p.is_dir() and all((p/x).is_file() and (p/x).resolve()==(p/x) for x in ('sh.exe','dirname.exe'))
        except OSError:return False
    shellbin=next((p for p in candidates if suitable(p)),None)
    if shellbin is None:raise ValueError('existing Git shell unavailable')
    shim=root/'native-python-shim';shim.mkdir()
    py=Path(sys.executable).resolve()
    if not py.is_file():raise ValueError('native Python unavailable')
    shim_script=shim/'python3';shim_script.write_bytes(b'#!/bin/sh\nexec "$FLUX_TEST_PYTHON" "$@"\n');shim_script.chmod(0o700)
    test=dict(env);test['PATH']=os.pathsep.join((str(shim),str(shellbin),str(py.parent),env.get('PATH','')));test['FLUX_TEST_PYTHON']=py.as_posix()
    # The exact executable and child interpreter must be proven, not inferred.
    if Path(shutil.which('sh',path=test['PATH']) or '.').resolve()!=shellbin/'sh.exe':raise ValueError('shell resolution mismatch')
    probe=subprocess.run([str(shellbin/'sh.exe'),'-c','python3 -B -c "import sys; print(sys.executable)"'],cwd=work,env=test,capture_output=True,encoding='utf8',errors='replace',timeout=15)
    if probe.returncode or Path(probe.stdout.strip()).resolve()!=py:raise ValueError('shell Python resolution mismatch')
    return test

def qualify(data,ident,inspect,privacy,dependency_cache=None):
    p=PROFILES[ident]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();work=root/'product';guard=root/'offline';work.mkdir();guard.mkdir();(guard/'sitecustomize.py').write_bytes(GUARD)
        env=deep.child_env(root);env['PYTHONPATH']=str(guard)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inspect(z);privacy(z)
            for n in z.namelist():
                if n.endswith('/'):continue
                dst=work/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.read(n))
        prepare_dependencies(ident,work,root,guard,env,dependency_cache)
        if ident==TZ_BASELINE_ID and (work/'FLUX-REVISION.json').exists():
            meta=json.loads((work/'FLUX-REVISION.json').read_bytes())
            if meta.get('wheel_sha256')!=WHEEL_LOCK[TZ_BASELINE_WHEEL][2]:raise ValueError('timezone revision integrity')
            env['PYTHONTZPATH']=''
            probe='import pathlib,sys,tzdata; from datetime import datetime; from zoneinfo import ZoneInfo; assert tzdata.__version__=="2026.6"; assert pathlib.Path(tzdata.__file__).resolve().is_relative_to(pathlib.Path.cwd()); z=ZoneInfo("Europe/Paris"); assert datetime(2026,1,1,tzinfo=z).utcoffset().total_seconds()==3600; assert datetime(2026,7,1,tzinfo=z).utcoffset().total_seconds()==7200'
            p0=subprocess.run([sys.executable,'-X','utf8','-B','-c',probe],cwd=work,env=env,capture_output=True,timeout=20)
            if p0.returncode:raise ValueError('timezone fallback probe failed')
        # Run separately so test-created files cannot affect launcher checks.
        fixture=work/p['fixture'];before=fixture_digest(fixture,p)
        test_env=shell_replay_environment(p,work,root,env)
        begin=time.perf_counter()
        r=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest','discover','-v'],cwd=work,env=test_env,capture_output=True,encoding='utf8',errors='replace',timeout=60)
        output=r.stdout+'\n'+r.stderr;match=re.search(r'Ran (\d+) tests? in',output)
        if r.returncode or not match or int(match[1])!=p['tests'] or 'skipped=' in output:raise failure.test_failure('original_tests_failed',output,work)
        tests_ms=int((time.perf_counter()-begin)*1000)
        if fixture_digest(fixture,p)!=before:raise ValueError('fixture modified')
        # Original CLI output and the new interactive Windows launcher must agree.
        a=root/'original-report.zip';b=root/'rapport avec espaces.zip'
        argv,_=command_inputs(p,fixture,a);args=[sys.executable,'-X','utf8','-B',str(work/p['app']),*argv]
        r1=subprocess.run(args,cwd=work,env=env,capture_output=True,timeout=30)
        launcher=[sys.executable,'-X','utf8','-B',str(work/'FLUX-LANCER.py')]
        begin=time.perf_counter()
        r2=subprocess.run(launcher,input=command_inputs(p,fixture,b)[1],cwd=work,env=env,capture_output=True,encoding='utf8',timeout=30)
        launch_ms=int((time.perf_counter()-begin)*1000)
        if r1.returncode!=r2.returncode or r2.returncode not in (0,3) or not a.is_file() or not b.is_file():raise failure.test_failure('launcher_failed',(r1.stderr or b'').decode('utf8',errors='replace')+'\n'+str(r2.stderr or ''))
        with zipfile.ZipFile(a) as za,zipfile.ZipFile(b) as zb:
            inspect(za);inspect(zb)
            if za.testzip() or zb.testzip() or sorted(za.namelist())!=sorted(p['report_members']) or sorted(zb.namelist())!=sorted(p['report_members']) or any(za.read(n)!=zb.read(n) for n in za.namelist()):raise ValueError('launcher report parity')
        before_b=recovery.sha(b.read_bytes())
        r3=subprocess.run(launcher,input=command_inputs(p,fixture,b)[1],cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if r3.returncode!=2 or recovery.sha(b.read_bytes())!=before_b:raise ValueError('overwrite guard')
        bad=root/'invalid.json'
        if 'directory_args' in p:bad.mkdir()
        else:bad.write_text('{broken',encoding='utf8')
        dest=root/'bad.zip'
        r4=subprocess.run(launcher,input=command_inputs(p,bad,dest)[1],cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if r4.returncode!=2 or dest.exists() or fixture_digest(fixture,p)!=before:raise ValueError('invalid input or changed fixture')
        return {'tests_run':int(match[1]),'tests_ms':tests_ms,'launcher_ms':launch_ms,'checks':5,'windows':os.name=='nt','candidate_sha256':recovery.sha(data),'baseline_only':True,'payment_enabled':False}

def read_status(state):
    p=Path(state)/'heritage-baseline-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>500_000:return {}
        doc=json.loads(p.read_bytes())
        return doc['products'] if doc.get('revision')==1 and isinstance(doc.get('products'),dict) else {}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {}

def tick(state,checkout,settings,inspect,privacy):
    """One bounded restored candidate per cycle, after the three deep pilots."""
    import factory_control as control
    import archive_key_windows as keys
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return
    state=Path(state).resolve()
    snap=control.resource_snapshot(state)
    if (snap.get('available_memory_bytes') or 0)<3*control.GIB or snap.get('disk_free_bytes',0)<2*control.GIB:return
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));records=read_status(state)
    # First-time candidates before retrying platform-incompatible or failed cases.
    priority={'CADRAN-REPARTI-V1','COUVERTURE-ARCHIVES-V1','ZONES-EXPEDITION-V1','ORDRE-RAYONNAGE-V1'}
    diagnostic=failure.diagnostic_candidate(records,PROFILES,int(time.time()))
    def correction_due(i):
        prior=records.get(i,{})
        return expected_revision(i)!=1 and prior.get('candidate_revision',1)!=expected_revision(i)
    def dependency_due(i):
        prior=records.get(i,{})
        return i in DEPENDENCY_PROFILES and not prior.get('dependency_rechecked') and (prior.get('status')=='baseline_passed' or (prior.get('status')=='review_required' and prior.get('exception_kind')=='ModuleNotFoundError'))
    for ident in sorted(PROFILES,key=lambda i:(i!=diagnostic,not (correction_due(i) or dependency_due(i)),i in records, i not in priority, records.get(i,{}).get('updated_at',0),i)):
        src=keys.private_path(stage/'originals'/(ident+'.zip'));prior=records.get(ident,{})
        pending_dependency=dependency_due(ident)
        old_revision=prior.get('candidate_revision',1)
        revision=expected_revision(ident)
        dst=keys.private_path(revision_path(stage,ident,revision))
        digest=approved.get(ident)
        if not digest or not src.is_file():continue
        now=int(time.time())
        if old_revision==revision and ident!=diagnostic and prior.get('status')=='review_required' and 0<=now-prior.get('updated_at',0)<(900 if prior.get('dependency_pending') is True else 86400) and not pending_dependency:continue
        try:
            raw=keys.bounded(src,recovery.MAX)
            if recovery.sha(raw)!=digest:raise ValueError('original SHA mismatch')
            if prior.get('status')=='baseline_passed' and not pending_dependency and prior.get('original_sha256')==digest and dst.is_file() and recovery.sha(keys.bounded(dst,recovery.MAX))==prior.get('candidate_sha256'):continue
            candidate=build(raw,ident,digest,inspect,privacy,revision,dependency_cache=stage/'dependency-wheel-cache');proof=qualify(candidate,ident,inspect,privacy,stage/'dependency-wheel-cache')
            if not proof['windows']:raise ValueError('Windows baseline required')
            if dst.exists() and recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256']:raise ValueError('immutable version collision')
            if not dst.exists():
                try:keys.secure_create(dst,candidate)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(src,recovery.MAX))!=digest:raise ValueError('source or destination changed')
            records[ident]={'status':'baseline_passed','original_sha256':digest,'updated_at':now,'candidate_revision':revision,**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            records[ident]={'status':'review_required','original_sha256':digest,'updated_at':now,'candidate_revision':revision,'error':type(e).__name__,'reason':failure.reason(e),**failure.detail(e)}
        if ident in DEPENDENCY_PROFILES:
            records[ident]['dependency_rechecked']=True
        if ident in DEPENDENCY_PROFILES or ident==TZ_BASELINE_ID:
            if records[ident].get('error')=='DependencyUnavailable':records[ident]['dependency_pending']=True
        if 'previous_baseline' in prior:records[ident]['previous_baseline']=prior['previous_baseline']
        elif (revision!=old_revision or pending_dependency) and prior:records[ident]['previous_baseline']=prior
        diagnostic_time=now if ident==diagnostic else prior.get('diagnostic_rechecked_at')
        if type(diagnostic_time) is int:records[ident]['diagnostic_rechecked_at']=diagnostic_time
        control.atomic_json(state/'heritage-baseline-status.json',{'revision':1,'products':records});return True
    # Only after the existing baseline lane has no due item. No new scheduler or commercial publication.
    import heritage_json_modes
    return heritage_json_modes.tick(state,stage,approved,inspect,privacy,GUARD)

def prototype_snapshot(state,now):
    import factory_control as control
    import archive_key_windows as keys
    import heritage_json_modes
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    return heritage_json_modes.snapshot(state,now,stage)

def snapshot(state,now):
    import factory_control as control
    import archive_key_windows as keys
    records=read_status(state);proofs=[];fixed=set();dependencies=set();directories=set();shells=set();tz_fixed=False;order_fixed=False
    if not records:return None
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'))
    for ident in PROFILES:
        r=records.get(ident,{})
        if r.get('original_sha256')!=approved.get(ident) or r.get('payment_enabled') is not False or r.get('status')!='baseline_passed' or r.get('windows') is not True or r.get('checks')!=5 or r.get('tests_run')!=PROFILES[ident]['tests']:continue
        try:
            if ('directory_args' in PROFILES[ident] or 'shell_replay_sha256' in PROFILES[ident]) and r.get('candidate_revision',1)!=expected_revision(ident):continue
            if recovery.sha(keys.bounded(stage/'originals'/(ident+'.zip'),recovery.MAX))!=r['original_sha256'] or recovery.sha(keys.bounded(revision_path(stage,ident,r.get('candidate_revision',1)),recovery.MAX))!=r['candidate_sha256']:continue
            if any(type(r.get(k)) is not int or not 0<=r[k]<=1000000 for k in ('tests_run','tests_ms','launcher_ms')):continue
            proofs.append([ident,r['original_sha256'],r['candidate_sha256'],r['tests_run'],r['tests_ms'],r['launcher_ms'],r['checks']])
            if ident==TZ_BASELINE_ID and r.get('candidate_revision')==3:tz_fixed=True
            if ident==ORDER_BASELINE_ID and r.get('candidate_revision')==4:order_fixed=True
            if 'directory_args' in PROFILES[ident]:directories.add(ident)
            if 'shell_replay_sha256' in PROFILES[ident]:shells.add(ident)
            if ident in FSYNC_REVISIONS and r.get('candidate_revision')==2:fixed.add(ident)
            if ident in DEPENDENCY_PROFILES and r.get('dependency_rechecked') is True:dependencies.add(ident)
        except (OSError,ValueError,KeyError,TypeError):continue
    # Encrypted summary of exact known repairs, derived from the same verified
    # receipts, with no additional archive reads and no public product metadata.
    mask=lambda registry,ids:sum(1<<index for index,ident in enumerate(sorted(registry)) if ident in ids)
    return {'v':1,'kind':'heritage_baseline','t':int(now),'repairs':[mask(FSYNC_REVISIONS,fixed),mask(DEPENDENCY_PROFILES,dependencies)],'tz':tz_fixed,'order':order_fixed,'directory':mask((i for i in PROFILES if 'directory_args' in PROFILES[i]),directories),'shell':mask((i for i in PROFILES if 'shell_replay_sha256' in PROFILES[i]),shells),'passed':len(proofs),'review':sum(x.get('status')=='review_required' for x in records.values() if isinstance(x,dict)),'expected':len(PROFILES),'receipt':proofs[int(now//900)%len(proofs)] if proofs else None}
