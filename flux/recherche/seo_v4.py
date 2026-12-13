"""Generate sitemap for existing public catalogue pages, never synthetic products."""
import pathlib, xml.etree.ElementTree as ET
def build(root):
    root=pathlib.Path(root).resolve()
    paths=[root/'index.html',root/'recherche/index.html',root/'sites/index.html',root/'metiers/index.html']
    paths+=list((root/'metiers/fiches').glob('*/index.html'))
    paths+=list((root/'sites/sites').glob('*/index.html'))
    urls=sorted({'https://levif-art.fr/flux/'+p.relative_to(root).as_posix().removesuffix('index.html') for p in paths if p.is_file()})
    ns='http://www.sitemaps.org/schemas/sitemap/0.9'; ET.register_namespace('',ns)
    out=root/'recherche/seo'; out.mkdir(parents=True,exist_ok=True)
    index=ET.Element('{'+ns+'}sitemapindex')
    for i in range(0,len(urls),10000):
        name=f'sitemap-{i//10000+1}.xml'; node=ET.Element('{'+ns+'}urlset')
        for url in urls[i:i+10000]: ET.SubElement(ET.SubElement(node,'{'+ns+'}url'),'{'+ns+'}loc').text=url
        ET.ElementTree(node).write(out/name,encoding='utf-8',xml_declaration=True)
        ET.SubElement(ET.SubElement(index,'{'+ns+'}sitemap'),'{'+ns+'}loc').text='https://levif-art.fr/flux/recherche/seo/'+name
    ET.ElementTree(index).write(out/'sitemap.xml',encoding='utf-8',xml_declaration=True)
    print('SEO URLs:',len(urls))
if __name__=='__main__': build(pathlib.Path(__file__).resolve().parents[1])
