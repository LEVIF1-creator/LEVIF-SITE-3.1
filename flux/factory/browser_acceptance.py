"""Bounded UI acceptance of trusted generated fixtures on disposable CI runners.
No external services, Selenium package, downloads of drivers, or PC factory load.
"""
import contextlib
import csv
import functools
import http.server
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile


def driver_path():
    value = os.environ.get('CHROMEWEBDRIVER')
    if value:
        path = Path(value)
        if path.is_dir():
            path /= 'chromedriver.exe' if os.name == 'nt' else 'chromedriver'
        if path.is_file():
            return str(path)
    return shutil.which('chromedriver')


def wait_for(test, label, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = test()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError('Timed out: ' + label)


class Driver:
    def __init__(self, base):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.base = base
        self.session = None

    def call(self, method, path, body=None):
        if self.session and path != '/session':
            path = '/session/' + self.session + path
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={'Content-Type': 'application/json; charset=utf-8'})
        try:
            with self.opener.open(req, timeout=20) as response:
                value = json.load(response)['value']
        except urllib.error.HTTPError as error:
            problem = json.load(error).get('value', {})
            raise AssertionError('WebDriver: ' + str(problem.get('error', error.code))) from error
        return value

    def start(self, downloads, mobile=False):
        options = {'args': ['--headless=new', '--disable-background-networking', '--disable-sync',
                            '--no-first-run', '--window-size=1280,900'],
                   'prefs': {'download.default_directory': str(downloads),
                             'download.prompt_for_download': False}}
        if mobile:
            options['mobileEmulation'] = {'deviceMetrics': {'width': 390, 'height': 844, 'pixelRatio': 2, 'mobile': True, 'touch': True}}
        value = self.call('POST', '/session', {'capabilities': {'alwaysMatch': {
            'browserName': 'chrome', 'goog:chromeOptions': options}}})
        self.session = value['sessionId']
        return value['capabilities']['browserVersion']

    def stop(self):
        if self.session:
            try:
                self.call('DELETE', '')
            finally:
                self.session = None

    def goto(self, url):
        self.call('POST', '/url', {'url': url})

    def script(self, script, *args):
        return self.call('POST', '/execute/sync', {'script': script, 'args': list(args)})

    def element(self, name):
        value = self.call('POST', '/element', {'using': 'css selector', 'value': '#' + name})
        return value['element-6066-11e4-a52e-4f735466cecf']

    def click(self, name):
        self.call('POST', '/element/' + self.element(name) + '/click', {})

    def key(self, name, text):
        self.call('POST', '/element/' + self.element(name) + '/value', {'text': text})

    def value(self, name):
        return self.script('return document.getElementById(arguments[0]).value', name)

    def enabled(self, name):
        return self.script('return !document.getElementById(arguments[0]).disabled', name)


@contextlib.contextmanager
def running_server(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/'
        finally:
            server.shutdown()
            thread.join(5)


def unpack_fixture(root, members):
    root.mkdir()
    archive = root.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            if Path(name).name != name:
                raise AssertionError('unexpected fixture member')
            z.writestr(name, data)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or any(z.read(name) != data for name, data in members.items()):
            raise AssertionError('fixture ZIP mismatch')
        z.extractall(root)
    return root


def assert_rows(value, expected):
    if list(csv.reader(io.StringIO(value))) != expected:
        raise AssertionError('Browser result differs from the independent expected rows')


def drive_fixture(driver, url, fields, fixture, expected, downloads, mobile, *, do_download):
    source, result, export = fields
    driver.goto(url)
    if driver.enabled(export):
        raise AssertionError('blank result is exportable')
    driver.click('sample')
    wait_for(lambda: driver.value(source) and driver.enabled('run'), 'sample loaded')
    if driver.value(source).replace('\r\n', '\n') != fixture.replace('\r\n', '\n'):
        raise AssertionError('sample differs from archive')
    driver.click('run')
    wait_for(lambda: driver.enabled(export), 'calculation finished')
    assert_rows(driver.value(result), expected)
    if do_download:
        driver.click(export)
        file = downloads / 'flux-resultat.csv'
        wait_for(lambda: file.is_file() and file.stat().st_size > 0, 'download completed')
        assert_rows(file.read_text(encoding='utf-8-sig'), expected)
        file.unlink()
    # Real WebDriver keyboard input invalidates a prior result, not a mock DOM.
    driver.key(source, 'x')
    if driver.enabled(export) or driver.value(result):
        raise AssertionError('stale result still exportable')
    # Error case from a real file input. No external API or user files.
    bad = downloads / 'oversize.csv'
    bad.write_bytes(b'x' * 262145)
    driver.key('file', str(bad))
    wait_for(lambda: 'volumineux' in driver.script('return document.getElementById("status").textContent'), 'oversize rejected')
    if driver.enabled(export) or driver.value(source) or driver.value(result):
        raise AssertionError('rejected file left previous data')
    # A rejected input must not prevent a fresh valid operation.
    driver.click('sample')
    wait_for(lambda: driver.value(source) and driver.enabled('run'), 'sample reloaded')
    driver.click('run')
    wait_for(lambda: driver.enabled(export), 'recalculation finished')
    assert_rows(driver.value(result), expected)
    view = driver.script('return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,height:document.getElementById("run").getBoundingClientRect().height}')
    if (mobile and not 370 <= view['width'] <= 410) or view['scroll'] > view['width'] + 1 or view['height'] < 44:
        raise AssertionError('Viewport or control size failed: ' + str(view))
    return view


def drive_standalone(driver,url,fixture,downloads,mobile):
    """Actual browser state and file operations, not a mock DOM."""
    driver.goto(url)
    wait_for(lambda:'0 / 0 terminés' in driver.script('return document.getElementById("summary").textContent'),'standalone app started')
    driver.key("label","Remettre le dossier")
    driver.key("label","\ue004")  # Tab, real keyboard navigation to labelled checkbox.
    if driver.script('return document.activeElement.id')!="required":raise AssertionError("Keyboard order failed")
    driver.key("required","\ue00d")  # Space toggles a focused checkbox.
    if not driver.script('return document.getElementById("required").checked'):raise AssertionError("Keyboard checkbox failed")
    driver.click("add")
    driver.script('document.getElementById("item-status-1").value="done"')
    driver.click("item-apply-1")
    if 'invalide' not in driver.script('return document.getElementById("status").textContent'):raise AssertionError("Missing evidence accepted")
    driver.key("item-evidence-1","REF-TEST");driver.click("item-apply-1")
    wait_for(lambda:'1 / 1 terminés' in driver.script('return document.getElementById("summary").textContent'),'standalone app completed')
    if 'Validation humaine' not in driver.script('return document.getElementById("ready").textContent'):raise AssertionError("Human review absent")
    driver.goto(url)
    wait_for(lambda:'1 / 1 terminés' in driver.script('return document.getElementById("summary").textContent'),'standalone app reload')
    if not mobile:
        driver.click("export")
        file=downloads/"flux-passation.json"
        wait_for(lambda:file.is_file() and file.stat().st_size>0,'standalone backup export')
        payload=json.loads(file.read_text(encoding="utf8"))
        if payload!={"schema":1,"project":"Nouveau dossier","items":[{"id":1,"label":"Remettre le dossier","required":True,"status":"done","evidence":"REF-TEST","issue":""}]}:
            raise AssertionError("Incorrect portable backup")
        file.unlink()
    driver.script('document.getElementById("item-status-1").value="pending"');driver.click("item-apply-1")
    driver.key("label","<img src=x onerror=alert(1)>");driver.click("add")
    if driver.script('return document.querySelectorAll("#items img").length')!=0:raise AssertionError("Text executed as HTML")
    bad=downloads/"invalid-standalone.json";bad.write_text('{"schema":999}',encoding="utf8")
    driver.key("import",str(bad))
    wait_for(lambda:'invalide' in driver.script('return document.getElementById("status").textContent'),'invalid standalone backup rejected')
    if '0 / 2 terminés' not in driver.script('return document.getElementById("summary").textContent'):raise AssertionError("Invalid import replaced state")
    bad_utf=downloads/"invalid-utf8-standalone.json";bad_utf.write_bytes(b'{"schema":1,"project":"\xff","items":[]}')
    driver.key("import",str(bad_utf));wait_for(lambda:'invalide' in driver.script('return document.getElementById("status").textContent'),'invalid UTF-8 rejected')
    if '0 / 2 terminés' not in driver.script('return document.getElementById("summary").textContent'):raise AssertionError("Malformed UTF-8 replaced state")
    driver.key("import",str(fixture))
    def alert_ready():
        try:return driver.call("GET","/alert/text")
        except AssertionError:return False
    wait_for(alert_ready,'standalone replace prompt');driver.call("POST","/alert/accept",{})
    wait_for(lambda:'1 / 2 terminés' in driver.script('return document.getElementById("summary").textContent'),'standalone import restored')
    driver.script('localStorage.setItem("levif-flux-handover-v1","invalid")');driver.goto(url)
    wait_for(lambda:not driver.enabled("add") and not driver.enabled("export"),'corrupt draft safely blocked')
    driver.key("import",str(fixture));wait_for(alert_ready,'standalone restore prompt');driver.call("POST","/alert/accept",{})
    wait_for(lambda:'1 / 2 terminés' in driver.script('return document.getElementById("summary").textContent'),'corrupt draft restored without silent reset')
    view=driver.script('return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,height:document.getElementById("add").getBoundingClientRect().height,network:performance.getEntriesByType("resource").filter(x=>/^https?:/.test(x.name)).length}')
    if (mobile and not 370<=view["width"]<=410) or view["scroll"]>view["width"]+1 or view["height"]<44 or view["network"]:
        raise AssertionError("Standalone viewport/network acceptance failed: "+str(view))
    return view

def drive_quote_site(driver,root,downloads,mobile,configured_site=None):
    """Real configuration editor and deployable file, followed by visitor actions."""
    import standalone_web
    driver.goto((root/"index.html").as_uri())
    wait_for(lambda:'EXEMPLE FICTIF' in driver.script('return document.getElementById("brand").textContent'),'draft site started')
    driver.key("qty-s1","\ue0031")
    if driver.enabled("download"):raise AssertionError("Fictitious example exported as a request")
    driver.goto((root/"CONFIGURER.html").as_uri())
    wait_for(lambda:driver.enabled("add-service"),'site configuration editor started')
    driver.key("brand","Atelier test");
    driver.key("intro","Configuration fictive de validation")
    driver.key("service-label-s1","Service A");driver.key("service-price-s1","12,99")
    driver.script('const e=document.getElementById("service-max-s1");e.value="10";e.dispatchEvent(new Event("input",{bubbles:true}))')
    driver.click("add-service")
    driver.key("service-label-s2","<img src=x onerror=alert(1)>");driver.key("service-price-s2","5")
    driver.script('const e=document.getElementById("service-max-s2");e.value="5";e.dispatchEvent(new Event("input",{bubbles:true}))')
    driver.click("build-site")
    if 'Confirmer' not in driver.script('return document.getElementById("status").textContent'):raise AssertionError("Unconfirmed identity/rates exported")
    config_view=driver.script('return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,height:document.getElementById("build-site").getBoundingClientRect().height}')
    if config_view["scroll"]>config_view["width"]+1 or config_view["height"]<44:raise AssertionError("Configuration viewport failed")
    if not mobile:
        driver.script('document.getElementById("confirm").focus()')
        driver.key("confirm","\ue00d")
        if not driver.script('return document.getElementById("confirm").checked'):raise AssertionError("Keyboard confirmation failed")
        driver.key("build-site","\ue007")
        configured_site=downloads/"index.html"
        wait_for(lambda:configured_site.is_file() and configured_site.stat().st_size>0,'configured site exported')
        cfg={"schema":1,"draft":False,"brand":"Atelier test","intro":"Configuration fictive de validation","services":[
            {"id":"s1","label":"Service A","unit_cents":1299,"max_quantity":10},
            {"id":"s2","label":"<img src=x onerror=alert(1)>","unit_cents":500,"max_quantity":5}]}
        expected=standalone_web.site_template().replace("__CONFIG_DATA__",standalone_web.embed(cfg)).encode("utf8")
        if configured_site.read_bytes()!=expected:raise AssertionError("Site editor did not export the exact configured template")
    if configured_site is None or not configured_site.is_file():raise AssertionError("Configured file missing")
    driver.goto(configured_site.as_uri())
    wait_for(lambda:driver.script('return document.getElementById("brand").textContent')=="Atelier test",'configured site loaded')
    if not driver.script('return document.getElementById("draft").hidden') or driver.script('return document.querySelectorAll("#services img").length')!=0:
        raise AssertionError("Configured site draft or text escaping invalid")
    driver.key("qty-s1","\ue0032");driver.key("qty-s2","\ue0031")
    wait_for(lambda:driver.enabled("download"),'visitor selected valid quantities')
    if driver.script('return document.getElementById("total").textContent')!="30,98 €":raise AssertionError("Incorrect exact visitor total")
    driver.key("note","Projet fictif")
    if not mobile:
        driver.click("download");request=downloads/"demande-estimation.json"
        wait_for(lambda:request.is_file() and request.stat().st_size>0,'unsubmitted request exported')
        payload=json.loads(request.read_text(encoding="utf8"))
        if payload.get("total_cents")!=3098 or payload.get("transmitted") is not False or payload.get("estimate_only") is not True or payload.get("note")!="Projet fictif":
            raise AssertionError("Incorrect unsubmitted request")
        request.unlink()
    driver.script('const e=document.getElementById("qty-s1");e.value="11";e.dispatchEvent(new Event("input",{bubbles:true}))')
    if driver.enabled("download") or driver.script('return document.getElementById("total").textContent')!="—":
        raise AssertionError("Invalid quantity leaves stale estimate exportable")
    driver.click("reset")
    if driver.enabled("download"):raise AssertionError("Reset left old request available")
    view=driver.script('return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,height:document.getElementById("download").getBoundingClientRect().height,network:performance.getEntriesByType("resource").filter(x=>/^https?:/.test(x.name)).length}')
    if (mobile and not 370<=view["width"]<=410) or view["scroll"]>view["width"]+1 or view["height"]<44 or view["network"]:
        raise AssertionError("Configured site viewport/network acceptance failed: "+str(view))
    return configured_site,view

def run():
    # This never runs automatically in production PC selftests.
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Disposable CI only')
    path = driver_path()
    if not path:
        raise RuntimeError('Preinstalled ChromeDriver unavailable')
    import build_apps, build_utilities, build_web,standalone_format,standalone_web
    with tempfile.TemporaryDirectory(prefix='flux-ui-ci-') as name:
        root = Path(name).resolve()
        sku = 'FLUX-PY-INNOV-0220E5592CCB1DCEADB263FA449C5AC759C92C98DEBCAA06067FB4F8FCCC9021'
        spec = build_utilities.CURATED_WORKFLOWS['PURCHASE-THREE-WAY-MATCH']
        app = build_apps.safe_ui_members(sku, spec, build_apps.webapp_members(sku, spec))
        app_root = unpack_fixture(root / 'app', app)
        module = {'__name__': 'flux_ui_fixture', '__file__': str(app_root / 'server.py'), '__package__': None}
        exec(compile(app['server.py'], str(app_root / 'server.py'), 'exec'), module)
        base = 'FLUX-PY-BACKUP-AGE-001'
        contract = dict(build_utilities.RULE_CONTRACTS[base], kind='rule')
        site = build_web.safe_site_members(base, contract, build_web.site_members(base, contract))
        site_root = unpack_fixture(root / 'site', site)
        fixture = json.loads(site['fixture.json'])
        standalone_root=unpack_fixture(root/'standalone',standalone_format.compile_spec(standalone_format.CONTRACT))
        standalone_site_root=unpack_fixture(root/'standalone-site',standalone_web.compile_spec(standalone_web.CONTRACT))
        configured_site=None
        # A guard on a dedicated local driver endpoint only, without opening a network listener publicly.
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        proc = subprocess.Popen([path, '--port=' + str(port), '--allowed-ips=127.0.0.1'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        driver = Driver(f'http://127.0.0.1:{port}')
        def ready():
            try:
                return driver.call('GET', '/status').get('ready')
            except OSError:
                return False
        class QuietHandler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args): pass
        handler = functools.partial(QuietHandler, directory=str(site_root))
        evidence = []
        try:
            wait_for(ready, 'ChromeDriver ready')
            with running_server(module['make_server']()) as app_url, running_server(http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)) as site_url:
                for mobile in (False, True):
                    downloads = root / ('mobile' if mobile else 'desktop')
                    downloads.mkdir()
                    version = driver.start(downloads, mobile)
                    try:
                        evidence.append(('app', mobile, drive_fixture(driver, app_url, ('data', 'result', 'download'), app['example.csv'].decode(), [spec[1].split(',')] + spec[3], downloads, mobile, do_download=not mobile)))
                        evidence.append(('site', mobile, drive_fixture(driver, site_url, ('input', 'output', 'save'), fixture['example'], [fixture['columns']] + fixture['expected'], downloads, mobile, do_download=not mobile)))
                        evidence.append(("standalone",mobile,drive_standalone(driver,(standalone_root/"index.html").as_uri(),standalone_root/"EXEMPLE.json",downloads,mobile)))
                        configured_site,site_view=drive_quote_site(driver,standalone_site_root,downloads,mobile,configured_site)
                        evidence.append(("standalone_site",mobile,site_view))
                    finally:
                        driver.stop()
            print('Native Chrome acceptance', version, evidence, flush=True)
            return evidence
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
