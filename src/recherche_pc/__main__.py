"""Ligne de commande : python -m recherche_pc run [--mode auto|complet|leger] | vider-file | tableau | appli"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from recherche_pc.config import ConfigError, charger_config
from recherche_pc.depot import vider_file
from recherche_pc.file_locale import FileLocale
from recherche_pc.nas import ClientNAS
from recherche_pc.passage import executer_passage
from recherche_pc.tableau import PORT_PAR_DEFAUT, creer_serveur

CONFIG_PAR_DEFAUT = Path(__file__).resolve().parents[2] / "config.local.json"


def _tableau(cfg, port: int) -> int:
    serveur = creer_serveur(cfg.dossier_donnees, port=port)
    print(f"Page locale : http://127.0.0.1:{port}/  (Ctrl+C pour arrêter)")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recherche-pc")
    sub = parser.add_subparsers(dest="commande", required=True)
    run = sub.add_parser("run", help="lance une passe de collecte")
    run.add_argument("--mode", choices=["auto", "complet", "leger"])
    run.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT)
    vider = sub.add_parser("vider-file", help="renvoie au NAS les lots en attente")
    vider.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT)
    tab = sub.add_parser("tableau", help="page locale : état, passage, sources, journal")
    tab.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT)
    tab.add_argument("--port", type=int, default=PORT_PAR_DEFAUT)
    args = parser.parse_args(argv)
    try:
        cfg = charger_config(args.config)
    except ConfigError as err:
        print(f"Configuration : {err}")
        return 1
    if args.commande == "vider-file":
        envoyes = vider_file(ClientNAS(cfg.nas_url, cfg.cle_pc), FileLocale(cfg.dossier_donnees / "file"))
        print(f"{envoyes} lot(s) renvoyé(s)")
        return 0
    if args.commande == "tableau":
        return _tableau(cfg, args.port)
    code, message = executer_passage(cfg, args.mode or cfg.mode)
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
