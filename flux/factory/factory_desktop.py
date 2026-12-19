"""Read-only Windows cockpit for the existing FLUX TITAN data directory."""
import argparse, base64, json, os, subprocess, sys, time
from pathlib import Path
from datetime import datetime

HERE = Path(__file__).resolve().parent
NAME = "FLUX TITAN - Factory"
REPORTS = ("metrics", "titan-plan", "titan-selftest", "integrated-cycle",
           "titan-storage", "runner-status", "sales-preparation", "catalog-candidates")
MAX_REPORT = 16 * 1024 * 1024

def default_data():
    return Path(os.environ.get("FLUX_TITAN_DATA", str(HERE.parents[1] / "TITAN-DATA")))

def read_report(data, name):
    if name not in REPORTS:
        raise ValueError("unknown report")
    try:
        path = Path(data) / (name + ".json")
        with path.open("rb") as f:
            raw = f.read(MAX_REPORT + 1)
        if len(raw) > MAX_REPORT:
            return None
        value = json.loads(raw.decode("utf-8-sig"))
        return value if isinstance(value, dict) else None
    except (OSError, UnicodeError, ValueError):
        return None

def snapshot(data):
    return {name: read_report(data, name) for name in REPORTS}

def mapping(value):
    return value if isinstance(value, dict) else {}

def count(value):
    return f"{value:,}".replace(",", " ") if type(value) is int and value >= 0 else "—"

def stamp(value):
    try:
        return datetime.fromtimestamp(float(value)).strftime("%d/%m/%Y %H:%M:%S")
    except (ValueError, TypeError, OSError, OverflowError):
        return "—"

def summary(reports, now=None):
    metrics = mapping(reports.get("metrics"))
    plan = mapping(reports.get("titan-plan"))
    innovation = mapping(plan.get("innovation"))
    needs = mapping(innovation.get("needs"))
    tests = mapping(reports.get("titan-selftest"))
    cycle = mapping(reports.get("integrated-cycle"))
    ts = metrics.get("timestamp")
    now = time.time() if now is None else now
    try:
        age = now - float(ts)
        freshness = "Rapport récent" if 0 <= age <= 900 else "Rapport ancien ou horloge différente"
    except (ValueError, TypeError):
        freshness = "Aucun rapport de production lisible"
    return {
        "archives": count(metrics.get("unique_archives")),
        "manufactured": count(innovation.get("manufactured_products")),
        "functional": count(metrics.get("functional_candidates")),
        "approved": count(needs.get("design_approved")),
        "experimental": count(innovation.get("verified_experimental_archives")),
        "commercial": count(metrics.get("commercially_qualified")),
        "tests": (count(tests.get("tests_run")) + " réussis") if tests.get("passed") is True else ("Échec" if tests.get("passed") is False else "—"),
        "freshness": freshness,
        "updated": stamp(ts),
        "cycle_updated": stamp(cycle.get("updated_at")),
        "disk": f"{metrics['disk_free_bytes']/1024**3:.1f} Gio" if type(metrics.get("disk_free_bytes")) is int else "—",
    }

def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"

def install_shortcut(data, desktop=None):
    """Idempotent: never launch the engine or replace an existing shortcut."""
    if os.name != "nt":
        return "not_windows"
    data = Path(data).resolve()
    exe = Path(sys.executable).with_name("pythonw.exe")
    if not exe.is_file():
        raise FileNotFoundError("pythonw.exe")
    args = subprocess.list2cmdline([str(Path(__file__).resolve()), "--data", str(data)])
    folder = ("[Environment]::GetFolderPath('DesktopDirectory')" if desktop is None
              else ps_quote(Path(desktop).resolve()))
    script = (
        "$ErrorActionPreference='Stop'; $desktop=" + folder + ";"
        "if (-not $desktop -or -not (Test-Path -LiteralPath $desktop -PathType Container)) {throw 'Desktop unavailable'};"
        "$link=Join-Path $desktop " + ps_quote(NAME + ".lnk") + ";"
        "if (Test-Path -LiteralPath $link) {Write-Output 'exists'; exit 0};"
        "$shell=New-Object -ComObject WScript.Shell;"
        "$shortcut=$shell.CreateShortcut($link);"
        "$shortcut.TargetPath=" + ps_quote(exe) + ";"
        "$shortcut.Arguments=" + ps_quote(args) + ";"
        "$shortcut.WorkingDirectory=" + ps_quote(HERE) + ";"
        "$shortcut.Description='FLUX TITAN - suivi local en lecture seule';"
        "$shortcut.Save(); Write-Output 'created';"
    )
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                            capture_output=True, text=True, timeout=20, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return result.stdout.strip()

def launch(data):
    import tkinter as tk
    from tkinter import ttk, messagebox
    data = Path(data).resolve()
    root = tk.Tk()
    root.title(NAME)
    root.geometry("1050x700")
    root.minsize(790, 560)
    bg, panel, fg, muted, accent = "#11151b", "#1c232d", "#f0f3f7", "#a9b5c3", "#f4ce48"
    root.configure(bg=bg)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), background=bg, foreground=fg)
    style.configure("TNotebook", background=bg, borderwidth=0)
    style.configure("TNotebook.Tab", padding=(18, 9), background=panel, foreground=fg)
    style.map("TNotebook.Tab", background=[("selected", accent)], foreground=[("selected", bg)])
    style.configure("Treeview", background=panel, fieldbackground=panel, foreground=fg, rowheight=29)
    style.configure("Treeview.Heading", background="#303a48", foreground=fg)
    style.configure("TButton", padding=8, background=panel, foreground=fg)
    style.configure("TEntry", fieldbackground=panel, foreground=fg)
    header = tk.Frame(root, bg=bg)
    header.pack(fill="x", padx=22, pady=(18, 8))
    tk.Label(header, text="FLUX TITAN", font=("Segoe UI", 24, "bold"), fg=accent, bg=bg).pack(side="left")
    tk.Label(header, text="  /  FACTORY", font=("Segoe UI", 16), fg=fg, bg=bg).pack(side="left")
    tk.Label(header, text="PILOTAGE LOCAL · LECTURE SEULE", fg=muted, bg=bg).pack(side="right")
    status = tk.StringVar(value="Lecture des rapports…")
    tk.Label(root, textvariable=status, anchor="w", fg=muted, bg=bg, wraplength=950).pack(fill="x", padx=24)
    tools = ttk.Frame(root)
    tools.pack(fill="x", padx=20, pady=10)
    def open_folder(path):
        try:
            if not path.is_dir():
                raise FileNotFoundError(str(path))
            os.startfile(str(path))
        except (OSError, AttributeError):
            messagebox.showwarning(NAME, "Dossier indisponible : " + str(path))
    ttk.Button(tools, text="Archives ZIP", command=lambda: open_folder(data/"output")).pack(side="left", padx=3)
    ttk.Button(tools, text="Données locales", command=lambda: open_folder(data)).pack(side="left", padx=3)
    ttk.Button(tools, text="Prototypes privés", command=lambda: open_folder(data/"experimental")).pack(side="left", padx=3)
    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=20, pady=(0, 10))
    overview, stages, catalog = (ttk.Frame(notebook, padding=12) for _ in range(3))
    for page, title in ((overview,"Vue générale"),(stages,"Cycles et contrôles"),(catalog,"Catalogue local")):
        notebook.add(page, text=title)
    values = {}
    cards = (("archives","Archives uniques"),("manufactured","Nouveaux produits fabriqués"),
             ("functional","Candidats fonctionnels"),("approved","Conceptions approuvées"),
             ("experimental","Prototypes vérifiés"),("commercial","Qualifiés commercialement"),
             ("tests","Autotests"),("disk","Espace libre"))
    for i,(key,title) in enumerate(cards):
        cell=tk.Frame(overview,bg=panel,padx=15,pady=13)
        cell.grid(row=i//2,column=i%2,sticky="nsew",padx=5,pady=5)
        tk.Label(cell,text=title,bg=panel,fg=muted,font=("Segoe UI",10)).pack(anchor="w")
        values[key]=tk.StringVar(value="—")
        tk.Label(cell,textvariable=values[key],bg=panel,fg=accent if key=="manufactured" else fg,font=("Segoe UI",22,"bold")).pack(anchor="w")
    for col in range(2):overview.columnconfigure(col,weight=1)
    for row in range(4):overview.rowconfigure(row,weight=1)
    detail=tk.StringVar()
    tk.Label(overview,textvariable=detail,bg=bg,fg=muted,justify="left",anchor="w",wraplength=900).grid(row=4,column=0,columnspan=2,sticky="ew",pady=8)
    def table(parent, columns, widths):
        frame=ttk.Frame(parent)
        frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(frame,columns=columns,show="headings")
        bar=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        for col,width in zip(columns,widths):
            tree.heading(col,text=col)
            tree.column(col,width=width,anchor="w")
        tree.pack(side="left",fill="both",expand=True)
        bar.pack(side="right",fill="y")
        return tree
    stage_tree=table(stages,("Étape","État rapporté","Détail"),(270,170,380))
    search=tk.StringVar()
    ttk.Entry(catalog,textvariable=search).pack(fill="x",pady=(0,6))
    tk.Label(catalog,text="Filtrer par référence ou statut",fg=muted,bg=bg).pack(anchor="w")
    cat_tree=table(catalog,("Référence","Statut","Variantes"),(430,320,90))
    cat_info=tk.StringVar()
    tk.Label(catalog,textvariable=cat_info,fg=muted,bg=bg).pack(anchor="w")
    current={}
    def render_catalog(*_):
        cat_tree.delete(*cat_tree.get_children())
        report=mapping(current.get("catalog-candidates"))
        products=report.get("products",[])
        if not isinstance(products,list):products=[]
        query=search.get().casefold().strip()
        matches=[]
        for product in products:
            if not isinstance(product,dict):continue
            sku=str(product.get("sku",""))
            state=str(product.get("status",""))
            if query not in (sku+" "+state).casefold():continue
            variants=product.get("variants",[])
            matches.append((sku,state,len(variants) if isinstance(variants,list) else "—"))
        for item in matches[:1000]:cat_tree.insert("","end",values=item)
        cat_info.set(f"{min(1000,len(matches))} / {len(matches)} résultats filtrés" if report else "Rapport catalogue indisponible")
    search.trace_add("write",render_catalog)
    def refresh():
        nonlocal current
        current=snapshot(data)
        s=summary(current)
        for key,var in values.items():var.set(s[key])
        status.set(s["freshness"]+" · Dernier inventaire : "+s["updated"]+" · "+str(data))
        detail.set("Dernière étape du cycle : "+s["cycle_updated"]+
                   "\nLa fraîcheur des rapports ne prouve pas qu'un processus tourne. Paiements non pilotés par cette interface.")
        stage_tree.delete(*stage_tree.get_children())
        plan=mapping(current.get("titan-plan"))
        for key,value in mapping(plan.get("tasks")).items():
            stage_tree.insert("","end",values=("File : "+key,count(value),"Tâches persistantes"))
        for key,value in mapping(mapping(current.get("integrated-cycle")).get("stages")).items():
            v=mapping(value)
            stage_tree.insert("","end",values=(key,v.get("status","—"),v.get("error",str(v.get("seconds","—"))+" s")))
        local=mapping(plan.get("local_design"))
        if local:stage_tree.insert("","end",values=("Ollama",local.get("status","rapport")," / ".join(str(local.get(k,"—")) for k in ("accepted","rejected","duplicate"))+" (acceptés/rejetés/doublons)"))
        sales=current.get("sales-preparation")
        stage_tree.insert("","end",values=("Préparation commerciale","Rapport présent" if sales is not None else "Non confirmé","Aucune activation depuis le cockpit"))
        render_catalog()
    ttk.Button(tools,text="Actualiser",command=refresh).pack(side="right")
    tk.Label(root,text="Actualisation toutes les 10 s · Fermer cette fenêtre ne ferme pas l'usine",bg=bg,fg=muted).pack(pady=(0,10))
    def tick():
        refresh()
        root.after(10000,tick)
    tick()
    root.mainloop()

def main():
    parser=argparse.ArgumentParser(description=NAME)
    parser.add_argument("--data",type=Path,default=default_data())
    parser.add_argument("--install-shortcut",action="store_true")
    args=parser.parse_args()
    if args.install_shortcut:
        print(install_shortcut(args.data))
    else:
        launch(args.data)

if __name__=="__main__":
    main()
