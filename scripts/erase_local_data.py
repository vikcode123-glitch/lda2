"""Offline erase tool: requires a UI-issued ticket, exact confirmation, and server shutdown."""
import argparse
from app.operations.ui_data import erase

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ticket",required=True)
    p.add_argument("--confirm",required=True)
    args=p.parse_args()
    try:
        print("Removed:",", ".join(erase(args.ticket,args.confirm)) or "No database files")
        print("Reinitialize assistant.db with your existing Alembic migration before starting Lumi.")
    except Exception as exc:
        p.exit(1,"Erase stopped: "+str(exc)+"\n")
if __name__=="__main__":main()
