'use strict';
module.exports = async function handler(req,res) {
  res.setHeader('Cache-Control','no-store');
  res.setHeader('X-Content-Type-Options','nosniff');
  if(req.method!=='GET') {res.setHeader('Allow','GET');return res.status(405).json({error:'method_not_allowed'});}
  if(process.env.FLUX_MARKET_READ_ONLY!=='true'||!process.env.FLUX_MARKET_DATABASE_URL)
    return res.status(503).json({error:'catalogue_not_configured',checkout:null});
  let h;
  try {const mod=await import('../../flux/marketplace/vercel/catalogue.mjs');h=mod.makeHandler('catalogue');}
  catch {return res.status(503).json({error:'catalogue_unavailable',checkout:null});}
  return h(req,res);
};
