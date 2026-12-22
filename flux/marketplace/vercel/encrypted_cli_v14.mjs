import {stageArchive} from './encrypted_staging_v13.mjs';
import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
export async function run(args,env){
 if(args.length!==5&&!(args.length===7&&args[5]==='--resume-exact'))throw Error('Usage: source output checkout sku version');
 if(env.FLUX_ENCRYPTED_STAGING_ENABLED!=='true')throw Error('Encrypted staging disabled');
 const secret=env.FLUX_ARCHIVE_MASTER_HEX;
 if(!/^[a-fA-F0-9]{64}$/.test(secret||''))throw Error('Missing 256-bit archive master');
 const [source,output,checkout,sku,version,mode,expectedSha256]=args;
 return stageArchive({source:resolve(source),output:resolve(output),checkout:resolve(checkout),sku,version,resumeExact:mode==='--resume-exact',expectedSha256,master:Buffer.from(secret,'hex')});
}
if(process.argv[1]&&resolve(process.argv[1])===resolve(fileURLToPath(import.meta.url))){
 try{console.log(JSON.stringify(await run(process.argv.slice(2),process.env)));}catch(e){console.error('FLUX staging failed:',e.code||e.message);process.exitCode=1;}
}
