(() => {"use strict";
const bouton=document.getElementById("acheter"), info=document.getElementById("paiement-etat");
const url=bouton&&window.YOSSI_STRIPE?.(bouton.dataset.produit);
if(url){bouton.href=url;bouton.hidden=false;if(info)info.hidden=true;}
})();
