// Serverless read-only catalogue; no Stripe calls, account data or archive URLs.
const columns = 'sku,title,description,family,occupation,tier,price_cents,currency';
const pageSize = 24;
let poolPromise;
async function query(sql, values) {
  if (!poolPromise) {
    poolPromise = import('pg').then(({default: pg}) => {const pool=new pg.Pool({
      connectionString: process.env.FLUX_MARKET_DATABASE_URL,
      max: 1, connectionTimeoutMillis: 4000, idleTimeoutMillis: 5000,
      statement_timeout: 4000, query_timeout: 5000
    });pool.on('error',()=>{});return pool;}).catch(e => {poolPromise=undefined;throw e;});
  }
  return (await poolPromise).query(sql, values);
}
function input(q, key) {
  const v=q?.[key];
  if(v===undefined)return '';
  if(typeof v!=='string'||v.length>256||v.includes('\0'))throw new TypeError('invalid query');
  return v;
}
function product(row) {
  return Object.fromEntries(columns.split(',').map(k=>[k,row[k]]));
}
export function makeHandler(action,{dbQuery=query,env=process.env}={}) {
  if(!['catalogue','product'].includes(action))throw new Error('unsupported action');
  return async function(req,res) {
    res.setHeader('Cache-Control','no-store');
    res.setHeader('X-Content-Type-Options','nosniff');
    if(req.method!=='GET'){
      res.setHeader('Allow','GET');
      return res.status(405).json({error:'method_not_allowed'});
    }
    // Explicit read-only activation; payment flags cannot override this gate.
    if(env.FLUX_MARKET_READ_ONLY!=='true'||!env.FLUX_MARKET_DATABASE_URL)
      return res.status(503).json({error:'catalogue_not_configured',checkout:null});
    let sql,values;
    try{
      if(action==='product'){
        const sku=input(req.query,'sku');
        if(!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(sku))return res.status(400).json({error:'invalid_sku'});
        sql='SELECT '+columns+' FROM flux_market.products WHERE published=true AND sku=$1';
        values=[sku];
      }else{
        values=[input(req.query,'after')];
        const where=['published=true','sku COLLATE "C" > $1'];
        for(const key of ['family','occupation','tier']){
          const v=input(req.query,key);
          if(v){values.push(v);where.push(key+'=$'+values.length);}
        }
        const q=input(req.query,'q').trim();
        if(q){
          values.push(q);
          where.push("to_tsvector('simple'::regconfig,title || ' ' || description || ' ' || occupation) @@ plainto_tsquery('simple'::regconfig,$"+values.length+")");
        }
        sql='SELECT '+columns+' FROM flux_market.products WHERE '+where.join(' AND ')+' ORDER BY sku COLLATE "C" LIMIT 25';
      }
    }catch{return res.status(400).json({error:'invalid_query'});}
    try{
      const {rows}=await dbQuery(sql,values);
      if(action==='product'){
        if(!rows.length)return res.status(404).json({error:'not_found'});
        return res.status(200).json({product:product(rows[0]),checkout:null});
      }
      return res.status(200).json({items:rows.slice(0,pageSize).map(product),next:rows.length>pageSize?rows[pageSize-1].sku:null});
    }catch{
      return res.status(503).json({error:'catalogue_unavailable',checkout:null});
    }
  };
}
