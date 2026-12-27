/* FLUX visitor navigation: public routes only; no tracking or account state. */
(() => {
  "use strict";
  if (!location.pathname.startsWith("/flux/") || document.querySelector(".flux-route-nav")) return;
  const rawPath = location.pathname.replace(/index\.html$/, "");
  const path = rawPath.endsWith(".html") ? rawPath : rawPath.replace(/\/?$/, "/");
  const groups = [
    { label: "Découvrir", links: [
      ["/flux/", "Accueil"], ["/flux/recherche/", "Trouver une solution"],
      ["/flux/metiers/", "Mon métier"], ["/flux/studio/", "Studio interactif"]
    ] },
    { label: "Choisir", links: [
      ["/flux/marketplace/", "Marketplace"], ["/flux/produits/", "Automatisations Python"],
      ["/flux/offres/", "Python et Make"], ["/flux/sites/", "Sites professionnels"],
      ["/flux/telechargements/", "Essais gratuits"]
    ] },
    { label: "Comprendre", links: [
      ["/flux/programme/", "Toute l’offre FLUX"], ["/flux/machine/", "Les machines à monstres"],
      ["/flux/titan-next/", "Solutions en développement"], ["/flux/relation-client/", "Assistance"],
      ["/flux/marketplace/compte.html", "Mon espace FLUX"]
    ] }
  ];
  const all = groups.flatMap(group => group.links);
  const primary = [all[1], all[2], all[3], all[4]];
  const found = all.find(([href]) => href === path);
  const current = found?.[1] || ({"/flux/industrial/":"Suivi industriel", "/flux/marketplace/produit.html":"Un produit FLUX", "/flux/marketplace/commande.html":"Commande FLUX"}[path]) || (path.startsWith("/flux/titan-catalogue/") ? "Catalogue en qualification" : "FLUX");
  const makeLink = ([href, label]) => {
    const link = document.createElement("a");
    link.href = href; link.textContent = label;
    if (path === href) link.setAttribute("aria-current", "page");
    return link;
  };
  const existing = document.querySelector("header.top > nav, .flux-masthead > .flux-masthead-links");
  const shell = document.createElement("nav");
  shell.className = "flux-route-nav";
  shell.setAttribute("aria-label", "Navigation principale FLUX");
  const primaryList = document.createElement("div");
  primaryList.className = "frn-primary";
  primary.forEach(entry => primaryList.append(makeLink(entry)));
  const menu = document.createElement("details");
  menu.className = "frn-menu";
  const summary = document.createElement("summary");
  summary.textContent = "Tous les espaces";
  menu.append(summary);
  const panel = document.createElement("div");
  panel.className = "frn-panel";
  for (const group of groups) {
    const section = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = group.label;
    section.append(title, ...group.links.map(makeLink)); panel.append(section);
  }
  // Existing unique public links remain available, including older deep links.
  if (existing) {
    const known = new Set(all.map(([href]) => href));
    const extra = [...existing.querySelectorAll("a[href]")].filter(a => !known.has(a.getAttribute("href")));
    if (extra.length) {
      const section = document.createElement("div"); const heading = document.createElement("strong");
      heading.textContent = "Autres raccourcis"; section.append(heading);
      extra.forEach(a => section.append(a.cloneNode(true))); panel.append(section);
    }
  }
  menu.append(panel);
  const breadcrumb = document.createElement("div");
  breadcrumb.className = "frn-location";
  const label = document.createElement("span"); label.textContent = "Vous êtes ici : ";
  const page = document.createElement("strong"); page.textContent = current;
  breadcrumb.append(label, page);
  shell.append(primaryList, menu, breadcrumb);
  if (existing) existing.replaceWith(shell);
  else if (document.querySelector(".flux-masthead")) document.querySelector(".flux-masthead").append(shell);
  else {
    const wrap = document.createElement("div"); wrap.className = "frn-standalone";
    const brand = makeLink(all[0]); brand.className = "frn-brand"; brand.textContent = "FLUX · Les machines à monstres";
    wrap.append(brand, shell); document.body.prepend(wrap);
  }
  const main = document.querySelector("main, [role=main]") || document.querySelector("h1");
  if (main && !document.querySelector(".levif-skip,.frn-skip")) {
    if (!main.id) main.id = "flux-contenu";
    if (!main.hasAttribute("tabindex")) main.setAttribute("tabindex", "-1");
    const skip = document.createElement("a"); skip.className = "levif-skip frn-skip"; skip.href = "#" + main.id;
    skip.textContent = "Aller au contenu";
    skip.addEventListener("click", () => { main.focus({preventScroll:true}); main.scrollIntoView({block:"start"}); });
    document.body.prepend(skip);
  }
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.open) { menu.open = false; summary.focus(); }
  });
  document.addEventListener("pointerdown", event => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  panel.addEventListener("click", event => { if (event.target.closest("a")) menu.open = false; });
})();
