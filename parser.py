"""
parser.py
=========
Stream-based Verilog netlist parser.

Strategy
--------
Uses PyVerilog for robust AST parsing, then bulk-inserts every design
element into the VeriMergeDB instance in a single pass.

All data is inserted under a given `source` label ('golden' or 'revised')
so the database layer can perform set-based SQL comparisons.

Public API
----------
    parse_and_load(verilog_file, source, db) -> None
"""

from pyverilog.vparser.parser import parse as pv_parse
from pyverilog.vparser.ast import (
    ModuleDef, InstanceList, Decl,
    Input, Output, Wire,
)
from pyverilog.ast_code_generator.codegen import ASTCodeGenerator

from database import VeriMergeDB


# ── helpers ────────────────────────────────────────────────────────────────────

_codegen = ASTCodeGenerator()


def _net_name(argname_node) -> str:
    """Convert a PyVerilog argname AST node to a plain net string."""
    return _codegen.visit(argname_node)


# ── main entry point ───────────────────────────────────────────────────────────

def parse_and_load(verilog_file: str, source: str, db: VeriMergeDB) -> None:
    """
    Parse `verilog_file`, label every record with `source`, and bulk-insert
    into `db`.  Idempotent: re-parsing the same source overwrites existing rows
    (INSERT OR REPLACE semantics in the DB layer).

    Parameters
    ----------
    verilog_file : path to the .v file
    source       : 'golden' | 'revised'
    db           : open VeriMergeDB instance
    """
    print(f"  [parser] Parsing {source}: {verilog_file}")

    ast, _ = pv_parse([verilog_file])

    for item in ast.description.definitions:
        if not isinstance(item, ModuleDef):
            continue

        module_name = item.name
        inputs: list[tuple[str, int]] = []   # (name, position)
        outputs: list[tuple[str, int]] = []
        wires: list[str] = []
        instances: list[dict] = []

        port_position = 0

        for subitem in item.items:

            # ── Declarations ──────────────────────────────────────────────────
            if isinstance(subitem, Decl):
                for decl in subitem.list:
                    if isinstance(decl, Input):
                        inputs.append((decl.name, port_position))
                        port_position += 1
                    elif isinstance(decl, Output):
                        outputs.append((decl.name, port_position))
                        port_position += 1
                    elif isinstance(decl, Wire):
                        wires.append(decl.name)

            # ── Instances ─────────────────────────────────────────────────────
            elif isinstance(subitem, InstanceList):
                for inst in subitem.instances:
                    port_map: dict[str, str] = {}
                    for conn in inst.portlist:
                        pin = conn.portname
                        net = _net_name(conn.argname)
                        port_map[pin] = net

                    instances.append({
                        "name":      inst.name,
                        "cell_type": inst.module,
                        "port_map":  port_map,
                    })

        # ── Bulk insert ───────────────────────────────────────────────────────

        # port_order = ordered list used for module-header identity check
        ordered_ports = [p for p, _ in sorted(inputs + outputs, key=lambda x: x[1])]
        port_order_str = ",".join(ordered_ports)

        db.insert_module(source, module_name, port_order_str)

        for port_name, pos in inputs:
            db.insert_port(source, module_name, port_name, "input", pos)

        for port_name, pos in outputs:
            db.insert_port(source, module_name, port_name, "output", pos)

        for wire_name in wires:
            db.insert_wire(source, module_name, wire_name)

        for idx, inst in enumerate(instances):
            db.insert_instance(
                source, module_name, inst["name"], inst["cell_type"], idx
            )
            for pin, net in inst["port_map"].items():
                db.insert_connection(
                    source, module_name, inst["name"], pin, net
                )

    print(f"  [parser] Done loading '{source}'")