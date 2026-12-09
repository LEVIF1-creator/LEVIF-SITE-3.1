import tkinter as tk
from tkinter import filedialog,messagebox,ttk
import subprocess,sys
from pathlib import Path
def main():
    rule=int(sys.argv[1])
    root=tk.Tk()
    root.title(f"FLUX | LEVIF PRODUCTION — D1438-{rule:02}")
    root.geometry("650x330")
    root.configure(bg="#10202b")
    tk.Label(root,text="FLUX  /  LEVIF PRODUCTION",bg="#10202b",fg="#72e0cb",font=("Arial",20,"bold")).pack(pady=24)
    tk.Label(root,text="Analyse métier locale — sélectionnez vos données JSON",bg="#10202b",fg="white").pack()
    status=tk.StringVar(value="Prêt")
    def run():
        source=filedialog.askopenfilename(filetypes=[("Données JSON","*.json")])
        if not source:return
        target=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Rapport JSON","*.json")])
        if not target:return
        if Path(target).exists():
            messagebox.showwarning("Rapport","Choisissez un nouveau fichier.");return
        try:
            p=subprocess.run([sys.executable,str(Path(__file__).with_name("run.py")),"--rule",str(rule),source,target],capture_output=True,text=True,timeout=120)
            status.set("Analyse terminée" if p.returncode==0 else "Analyse avec erreurs — vérifier les données")
            messagebox.showinfo("FLUX",status.get())
        except (OSError,subprocess.TimeoutExpired):
            status.set("Exécution interrompue")
    ttk.Button(root,text="Analyser un fichier",command=run).pack(pady=30)
    tk.Label(root,textvariable=status,bg="#10202b",fg="white").pack()
    root.mainloop()
if __name__=="__main__":main()
