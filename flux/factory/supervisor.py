"""Delegate historic START only to the independently verified existing task."""
import argparse, os, subprocess, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
INSTALLED_DATA=Path(r"D:\LEVIF-SITE-3.1-main\TITAN-DATA")


def select_data(explicit):
    candidate=explicit or os.environ.get("FLUX_TITAN_DATA")
    if candidate:
        choices=[Path(candidate).absolute()]
    else:
        choices=list(dict.fromkeys(p.absolute() for p in (INSTALLED_DATA,ROOT/"TITAN-DATA") if p.is_dir()))
    if len(choices)!=1:raise ValueError("Dossier TITAN-DATA absent ou ambigu; indiquer --data.")
    p=choices[0]
    if not p.is_dir() or p.resolve()!=p or any(getattr(q.lstat(),"st_file_attributes",0)&0x400 for q in (p,*p.parents) if q.exists()):
        raise ValueError("Dossier TITAN-DATA non verifie.")
    return p


def local_runtime(data):
    import python_runtime as runtime
    arch=runtime.architecture()
    if arch not in runtime.ASSETS:return None
    dest=runtime.destination(runtime.install_root(data,ROOT),arch)
    if not runtime.valid_core(dest,arch):return None
    exe=dest/"python"/"python.exe"
    if runtime.foreign(exe):return None
    return exe


def report(result):
    print({
        "start_requested":"Demarrage demande au planificateur; attendre le prochain rapport moteur.",
        "already_running":"Lanceur deja en cours; aucun doublon.",
        "worker_present":"Moteur deja present; aucun doublon.",
        "runner_busy":"Verrou occupe; aucun doublon.",
        "paused":"Pause conservee; utiliser DEMARRER / REPRENDRE du cockpit pour la lever.",
        "configuration_invalid":"Configuration invalide; aucune reprise.",
        "task_missing":"Tache FLUX absente. Aucun moteur ni tache cree.",
        "runtime_unverified":"Runtime FLUX independant absent ou non verifie; aucun telechargement.",
        "runner_unverified":"Lanceur FLUX non verifie; aucun demarrage.",
        "task_identity_mismatch":"Identite de la tache non conforme; aucun demarrage.",
        "task_not_ready":"Tache indisponible; aucun demarrage force.",
        "scheduler_error":"Planificateur inaccessible; aucun demarrage confirme."
    }.get(result,"Demarrage non confirme."),flush=True)
    if result in ("start_requested","already_running","worker_present","runner_busy"):return 0
    if result in ("task_missing","runtime_unverified","runner_unverified"):
        print("Installation absente/incomplete : voir README.md et RUNTIME-ISOLATION.md. Preparation explicite, puis validation et basculement controle; ne pas lancer factory.py en parallele.",flush=True)
    return 75


def windows():return os.name=="nt"

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path)
    args=parser.parse_args(argv)
    if not windows():
        print("START est reserve a Windows; voir RUNTIME-ISOLATION.md.")
        return 75
    try:
        data=select_data(args.data)
        import factory_control as control
        settings=control.load(data)
        if settings.get("invalid"):return report("configuration_invalid")
        if settings["paused"]:return report("paused")
        exe=local_runtime(data)
        if exe is None:return report("runtime_unverified")
        if Path(sys.executable).resolve().with_name("python.exe")!=exe:
            # No handoff(), since it can repair the installed runner. Only
            # the already-verified private interpreter executes the delegate.
            import python_runtime
            return subprocess.call([str(exe),"-E","-s","-S","-B",str(Path(__file__).resolve()),"--data",str(data)],
                env=python_runtime.clean_environment(True),cwd=HERE)
        import factory_desktop
        return report(factory_desktop.start_registered_factory(data,strict=True))
    except (OSError,ValueError,TypeError,subprocess.SubprocessError) as exc:
        print("Demarrage refuse :",type(exc).__name__,"; verifier --data et la procedure RUNTIME-ISOLATION.md.",flush=True)
        return 75


if __name__=="__main__":raise SystemExit(main())
