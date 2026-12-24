import base64, hashlib, io, json, os, shutil, subprocess, tempfile, unittest, zipfile, zlib
from pathlib import Path
from unittest.mock import patch
import archive_key_windows as keys, factory, heritage_recovery as h

ENCRYPT="""const c=require('crypto'),fs=require('fs');const o=JSON.parse(fs.readFileSync(0,'utf8'));const k=c.randomBytes(32),v=c.randomBytes(12);const e=c.createCipheriv('aes-256-gcm',k,v);e.setAAD(Buffer.from('LEVIF-FLUX-HERITAGE-V1'));const b=Buffer.concat([e.update(Buffer.from(o.zip,'base64')),e.final()]);const wrap=c.publicEncrypt({key:c.createPublicKey({key:o.pub,format:'jwk'}),oaepHash:'sha256',padding:c.constants.RSA_PKCS1_OAEP_PADDING},k);const B=x=>x.toString('base64');process.stdout.write(JSON.stringify({v:1,recipient:o.id,wrapped:B(wrap),iv:B(v),tag:B(e.getAuthTag()),ciphertext:B(b)}));"""
def zip_bytes(items):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in items.items():z.writestr(name,value)
    return out.getvalue()
@unittest.skipUnless(shutil.which('node'),'Node needed for cryptographic interoperability')
class HeritageTests(unittest.TestCase):
    def pack(self,public,bundle):
        payload={'pub':public,'id':h.pub_id(public),'zip':base64.b64encode(bundle).decode()}
        return subprocess.check_output(['node','-e',ENCRYPT],input=h.canonical(payload),timeout=10)
    def test_exact_intake_no_execution_no_clobber(self):
        with tempfile.TemporaryDirectory() as td,patch('node_runtime.verified_node',return_value=True),patch.object(keys,'private_path',side_effect=lambda p:Path(p).resolve() if Path(p).resolve().is_relative_to(Path(td).resolve()) else (_ for _ in ()).throw(ValueError('outside fixture'))):
            target=Path(td).resolve()/'originals';private=h.node(h.KEYGEN);public=json.loads(h.node(h.PUBLIC,private))
            x=zip_bytes({'README.txt':'original','app.py':'print("not executed")'});y=zip_bytes({'test.py':'raise RuntimeError("never executed")'})
            bundle=zip_bytes({'A.zip':x,'B.zip':y});approved={'A':h.sha(x),'B':h.sha(y)};raw=self.pack(public,bundle)
            self.assertNotIn(b'not executed',raw);self.assertEqual(h.unpack(raw,private,public,approved,target,factory.inspect_members,factory.privacy_gate),2)
            self.assertEqual(h.count_exact(target,approved),2);self.assertEqual((target/'A.zip').read_bytes(),x)
            self.assertEqual(h.unpack(raw,private,public,approved,target,factory.inspect_members,factory.privacy_gate),2)
            (target/'B.zip').write_bytes(b'changed')
            with self.assertRaises(ValueError):h.unpack(raw,private,public,approved,target,factory.inspect_members,factory.privacy_gate)
            self.assertEqual((target/'B.zip').read_bytes(),b'changed')
            altered=json.loads(raw);v=bytearray(base64.b64decode(altered['tag']));v[0]^=1;altered['tag']=base64.b64encode(v).decode()
            with self.assertRaises(ValueError):h.unpack(h.canonical(altered),private,public,approved,target,factory.inspect_members,factory.privacy_gate)
            with self.assertRaises(ValueError):h.unpack(raw,private,public,{'A':h.sha(x),'B':'0'*64},Path(td)/'wrong',factory.inspect_members,factory.privacy_gate)
            self.assertFalse((Path(td)/'wrong').exists())
    def test_public_receipt_bound(self):
        with patch('node_runtime.verified_node',return_value=True):
            private=h.node(h.KEYGEN);pub=json.loads(h.node(h.PUBLIC,private));proof={'v':1,'kind':'heritage_recipient','t':1798119000,'n':pub['n'],'e':pub['e'],'received':107,'expected':107}
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
            self.assertNotIn('PRIVATE',json.dumps(proof))
    @unittest.skipUnless(os.name=='nt','Windows DPAPI')
    def test_windows_persistent_isolated_key(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();profile=root/'profile';profile.mkdir();state=root/'flux-state';state.mkdir()
            with patch.dict(os.environ,{'LOCALAPPDATA':str(profile)}),patch('node_runtime.verified_node',return_value=True):
                p,pub=h.recipient(state,True);p2,pub2=h.recipient(state,True)
                self.assertEqual(p,p2);self.assertEqual(pub,pub2);self.assertNotIn(b'PRIVATE KEY',h.recipient_path(state).read_bytes())
                self.assertIsNone(h.recipient(root/'different-flux-state')[0])

if __name__=='__main__':unittest.main()
