"""
main.py
=======
Entry point for VeriMerge.

Usage
-----
    python main.py golden.v revised.v [--output merged.v] [--db :memory:]

Arguments
---------
    golden       Path to the golden Verilog netlist
    revised      Path to the revised Verilog netlist
    --output     Output file path  (default: merged.v)
    --db         DuckDB path       (default: :memory:  — fastest)
                 Pass a file path (e.g. verimerge.db) to persist the DB.

Merge Rule Hierarchy
--------------------
    1. IDENTITY   — name + cell_type + all pin connections identical → GOLDEN
    2. DIFFERENCE — name matches but any detail differs              → REVISED
    3. DELETION   — exists only in golden                            → removed
    4. ADDITION   — exists only in revised                           → included (REVISED)
    5. Same rules apply at module and port level.
"""

import argparse
import sys
import time

from database import VeriMergeDB
from parser import parse_and_load
from writer import write_merged


# ── banner ─────────────────────────────────────────────────────────────────────

_BANNER = """
╔══════════════════════════════════════════════════╗
║           VeriMerge — Netlist Merge Tool         ║
║  Golden + Revised  →  Merged Verilog             ║
╚══════════════════════════════════════════════════╝
"""


# ── CLI ────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="verimerge",
        description="Merge a golden and revised Verilog netlist into a single merged.v",
    )
    p.add_argument("golden",          help="Path to golden.v")
    p.add_argument("revised",         help="Path to revised.v")
    p.add_argument(
        "--output", "-o",
        default="merged.v",
        metavar="FILE",
        help="Output file path (default: merged.v)",
    )
    p.add_argument(
        "--db",
        default=":memory:",
        metavar="PATH",
        help="DuckDB path — ':memory:' (default, fastest) or a file path",
    )
    return p


# ── pipeline ───────────────────────────────────────────────────────────────────

def run(golden_file: str, revised_file: str, output_file: str, db_path: str) -> None:
    print(_BANNER)
    t0 = time.perf_counter()

    # Step 1 — open DB
    print(f"[1/4] Initialising database  ({db_path})")
    db = VeriMergeDB(db_path)

    # Step 2 — parse & load both designs
    print("[2/4] Parsing designs")
    parse_and_load(golden_file,  "golden",  db)
    parse_and_load(revised_file, "revised", db)

    # Step 3 — report summary
    print("[3/4] Computing merge decisions")
    _print_merge_summary(db)

    # Step 4 — write output
    print(f"[4/4] Writing output")
    write_merged(db, output_file)

    db.close()

    elapsed = time.perf_counter() - t0
    print(f"\n✅  Done in {elapsed:.2f}s  →  {output_file}\n")


def _print_merge_summary(db: VeriMergeDB) -> None:
    """Print a human-readable summary of merge decisions per module."""
    module_list = db.get_merged_module_list()

    total_golden = total_revised = total_deleted = total_added = 0

    for module_name, mod_src in module_list:
        instances = db.get_merged_instances(module_name)

        n_golden  = sum(1 for _, _, s in instances if s == "golden")
        n_revised = sum(1 for _, _, s in instances if s == "revised")

        # Deletions = golden instances not appearing in merged output
        gold_names = {
            r[0] for r in db.con.execute(
                "SELECT inst_name FROM instances WHERE source='golden' AND module_name=?",
                [module_name],
            ).fetchall()
        }
        merged_names = {i[0] for i in instances}
        n_deleted = len(gold_names - merged_names)

        total_golden  += n_golden
        total_revised += n_revised
        total_deleted += n_deleted
        total_added   += sum(
            1 for _, _, s in instances
            if s == "revised" and _ not in gold_names
        )

        print(
            f"   Module [{module_name:<30}]  "
            f"GOLDEN={n_golden:3d}  REVISED={n_revised:3d}  DELETED={n_deleted:3d}"
        )

    print(
        f"\n   TOTAL  GOLDEN={total_golden}  REVISED={total_revised}"
        f"  DELETED={total_deleted}\n"
    )


# ── entry ──────────────────────────────────────────────────────────────────────

def main() -> None:
    args = build_parser().parse_args()
    try:
        run(args.golden,args.revised,args.output,args.db)
    except FileNotFoundError as exc:
        print(f"\n❌ File not found: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"\n❌ Error: {exc}", file=sys.stderr)
        raise

if __name__ == "__main__":
    main()

'''
To run the project just use the below command

1. Install virtual environment if not install :  
--> python3 -m venv venv or python -m venv venv

2. Activate the virual environment : 
-->  source venv/bin/activate or venv\Scripts\activate.bat

3.Import the libraries :
--> pip install -r Requirements.txt

4. Run the main file in different way : 
--> I) If you want to not create the db then :  python3 Main.py golden.v revised.v
--> II) If you want to create the db : python3 Main.py golden.v revised.v --db verimerge.db


python3 Main.py golden.v revised.v --db verimerge.db

        1_SameDesign
        python3 Main.py ./testcases/1_SameDesign/golden.v ./testcases/1_SameDesign/revised.v --db verimerge.db
        2_InstanceNameChanged
        python3 Main.py ./testcases/2_InstanceNameChanged/golden.v ./testcases/2_InstanceNameChanged/revised.v --db verimerge.db
        3_GateChanged
        python3 Main.py ./testcases/3_GateChanged/golden.v ./testcases/3_GateChanged/revised.v --db verimerge.db
        4_ExtraGate
        python3 Main.py ./testcases/4_ExtraGate/golden.v ./testcases/4_ExtraGate/revised.v --db verimerge.db
        5_OutputInverterRemoved
        python3 Main.py ./testcases/5_OutputInverterRemoved/golden.v ./testcases/5_OutputInverterRemoved/revised.v --db verimerge.db
        6_internalWiringChange
        python3 Main.py ./testcases/6_internalWiringChange/golden.v ./testcases/6_internalWiringChange/revised.v --db verimerge.db
        7_MissingModule
        python3 Main.py ./testcases/7_MissingModule/golden.v ./testcases/7_MissingModule/revised.v --db verimerge.db
        8_ChekingPinsInSubmodule
        python3 Main.py ./testcases/8_ChekingPinsInSubmodule/golden.v ./testcases/8_ChekingPinsInSubmodule/revised.v --db verimerge.db
        9_ExtraModule
        python3 Main.py ./testcases/9_ExtraModule/golden.v ./testcases/9_ExtraModule/revised.v --db verimerge.db
        

 

'''