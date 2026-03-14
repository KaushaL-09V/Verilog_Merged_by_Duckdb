"""
database.py
===========
Owns the DuckDB connection, schema creation, and SQL-based merge logic.

Schema (two namespaced copies — one per design source):
    modules     (source, module_name, port_order)
    ports       (source, module_name, port_name, direction, position)
    wires       (source, module_name, wire_name)
    instances   (source, module_name, inst_name, cell_type)
    connections (source, module_name, inst_name, pin_name, net_name)

Merge rules (applied in priority order via SQL):
    1. IDENTITY   — inst identical in both  → keep GOLDEN
    2. DIFFERENCE — inst in both, any field differs → use REVISED
    3. DELETION   — inst in GOLDEN only     → DROP (omit from output)
    4. ADDITION   — inst in REVISED only    → include REVISED
    5. MODULE/PORT rules mirror instance rules at the module level.
"""

import duckdb
from typing import Optional


# ── Schema DDL ────────────────────────────────────────────────────────────────

_DDL = """
CREATE TABLE IF NOT EXISTS modules (
    source       TEXT NOT NULL,   -- 'golden' | 'revised'
    module_name  TEXT NOT NULL,
    port_order   TEXT NOT NULL,   -- comma-separated ordered port list
    PRIMARY KEY (source, module_name)
);

CREATE TABLE IF NOT EXISTS ports (
    source       TEXT NOT NULL,
    module_name  TEXT NOT NULL,
    port_name    TEXT NOT NULL,
    direction    TEXT NOT NULL,   -- 'input' | 'output'
    position     INTEGER NOT NULL,
    PRIMARY KEY (source, module_name, port_name)
);

CREATE TABLE IF NOT EXISTS wires (
    source       TEXT NOT NULL,
    module_name  TEXT NOT NULL,
    wire_name    TEXT NOT NULL,
    PRIMARY KEY (source, module_name, wire_name)
);

CREATE TABLE IF NOT EXISTS instances (
    source       TEXT NOT NULL,
    module_name  TEXT NOT NULL,
    inst_name    TEXT NOT NULL,
    cell_type    TEXT NOT NULL,
    position     INTEGER NOT NULL,
    PRIMARY KEY (source, module_name, inst_name)
);

CREATE TABLE IF NOT EXISTS connections (
    source       TEXT NOT NULL,
    module_name  TEXT NOT NULL,
    inst_name    TEXT NOT NULL,
    pin_name     TEXT NOT NULL,
    net_name     TEXT NOT NULL,
    PRIMARY KEY (source, module_name, inst_name, pin_name)
);
"""


# ── Merge-view SQL ─────────────────────────────────────────────────────────────

_MERGED_INSTANCES_SQL = """
-- Build a canonical fingerprint per instance:
-- fingerprint = cell_type + sorted concatenation of "pin=net" pairs.
-- If fingerprints match → IDENTITY (golden wins).
-- If inst_name matches but fingerprint differs → DIFFERENCE (revised wins).
-- Revised-only → ADDITION (revised wins).
-- Golden-only  → DELETION (dropped).

WITH
fingerprints AS (
    SELECT
        i.source,
        i.module_name,
        i.inst_name,
        i.cell_type,
        i.position,
        i.cell_type || '|' ||
            STRING_AGG(c.pin_name || '=' || c.net_name, ',' ORDER BY c.pin_name)
            AS fingerprint
    FROM instances i
    LEFT JOIN connections c
        ON  c.source      = i.source
        AND c.module_name = i.module_name
        AND c.inst_name   = i.inst_name
    GROUP BY i.source, i.module_name, i.inst_name, i.cell_type, i.position
),

golden_fp  AS (SELECT * FROM fingerprints WHERE source = 'golden'),
revised_fp AS (SELECT * FROM fingerprints WHERE source = 'revised'),

merged AS (
    -- IDENTITY: same fingerprint → golden
    SELECT
        g.module_name,
        g.inst_name,
        g.cell_type,
        g.position,
        'golden' AS chosen_source
    FROM golden_fp g
    INNER JOIN revised_fp r
        ON  r.module_name = g.module_name
        AND r.inst_name   = g.inst_name
        AND r.fingerprint = g.fingerprint

    UNION ALL

    -- DIFFERENCE: same inst_name, different fingerprint → revised
    SELECT
        r.module_name,
        r.inst_name,
        r.cell_type,
        r.position,
        'revised' AS chosen_source
    FROM golden_fp g
    INNER JOIN revised_fp r
        ON  r.module_name = g.module_name
        AND r.inst_name   = g.inst_name
        AND r.fingerprint <> g.fingerprint

    UNION ALL

    -- ADDITION: revised-only → revised
    SELECT
        r.module_name,
        r.inst_name,
        r.cell_type,
        r.position,
        'revised' AS chosen_source
    FROM revised_fp r
    WHERE NOT EXISTS (
        SELECT 1 FROM golden_fp g
        WHERE  g.module_name = r.module_name
        AND    g.inst_name   = r.inst_name
    )
    -- DELETION: golden-only → omitted (no UNION branch)
)

SELECT * FROM merged
ORDER BY module_name, position
"""


_MERGED_MODULES_SQL = """
-- Module-level merge:
-- IDENTITY   → golden
-- DIFFERENCE (port_order changed) → revised
-- ADDITION   → revised
-- DELETION   → omitted

SELECT
    COALESCE(g.module_name, r.module_name) AS module_name,
    CASE
        WHEN g.module_name IS NULL THEN 'revised'   -- addition
        WHEN r.module_name IS NULL THEN 'golden'    -- deletion → keep golden header only
        WHEN g.port_order  = r.port_order THEN 'golden'   -- identity
        ELSE 'revised'                                      -- difference
    END AS chosen_source
FROM
    (SELECT * FROM modules WHERE source = 'golden')  AS g
FULL OUTER JOIN
    (SELECT * FROM modules WHERE source = 'revised') AS r
    ON r.module_name = g.module_name
ORDER BY COALESCE(g.module_name, r.module_name)
"""


# ── DB class ──────────────────────────────────────────────────────────────────

class VeriMergeDB:
    """
    Central DuckDB handle for the merge tool.
    Uses an in-memory database by default (fast); pass a file path for
    persistence / very large netlists.
    """

    def __init__(self, db_path: str = ":memory:"):
        self.con = duckdb.connect(db_path)
        self._init_schema()

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def _init_schema(self) -> None:
        self.con.execute(_DDL)

    def close(self) -> None:
        self.con.close()

    # ── bulk insert helpers ───────────────────────────────────────────────────

    def insert_module(self, source: str, module_name: str, port_order: str) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO modules VALUES (?, ?, ?)",
            [source, module_name, port_order],
        )

    def insert_port(
        self,
        source: str,
        module_name: str,
        port_name: str,
        direction: str,
        position: int,
    ) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO ports VALUES (?, ?, ?, ?, ?)",
            [source, module_name, port_name, direction, position],
        )

    def insert_wire(self, source: str, module_name: str, wire_name: str) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO wires VALUES (?, ?, ?)",
            [source, module_name, wire_name],
        )

    def insert_instance(
        self,
        source: str,
        module_name: str,
        inst_name: str,
        cell_type: str,
        position: int,
    ) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO instances VALUES (?, ?, ?, ?, ?)",
            [source, module_name, inst_name, cell_type, position],
        )

    def insert_connection(
        self,
        source: str,
        module_name: str,
        inst_name: str,
        pin_name: str,
        net_name: str,
    ) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO connections VALUES (?, ?, ?, ?, ?)",
            [source, module_name, inst_name, pin_name, net_name],
        )

    # ── query helpers ─────────────────────────────────────────────────────────

    def get_merged_module_list(self) -> list[tuple]:
        """Returns [(module_name, chosen_source), ...]"""
        return self.con.execute(_MERGED_MODULES_SQL).fetchall()

    def get_module(self, source: str, module_name: str) -> Optional[tuple]:
        return self.con.execute(
            "SELECT * FROM modules WHERE source=? AND module_name=?",
            [source, module_name],
        ).fetchone()

    def get_ports(self, source: str, module_name: str) -> list[tuple]:
        return self.con.execute(
            """SELECT port_name, direction
               FROM   ports
               WHERE  source=? AND module_name=?
               ORDER  BY position""",
            [source, module_name],
        ).fetchall()

    def get_wires(self, module_name: str) -> list[str]:
        """
        Wire list = UNION of golden + revised wires for this module.
        Ensures nets introduced by revised instances are always declared.
        """
        rows = self.con.execute(
            """SELECT DISTINCT wire_name
               FROM   wires
               WHERE  module_name=?
               ORDER  BY wire_name""",
            [module_name],
        ).fetchall()
        return [r[0] for r in rows]

    def get_merged_instances(self, module_name: str) -> list[tuple]:
        """
        Returns [(inst_name, cell_type, chosen_source), ...]
        applying the full merge-rule hierarchy via SQL.
        """
        rows = self.con.execute(
            f"""
            WITH merged AS ({_MERGED_INSTANCES_SQL})
            SELECT inst_name, cell_type, chosen_source
            FROM   merged
            WHERE  module_name = ?
            ORDER  BY position
            """,
            [module_name],
        ).fetchall()
        return rows

    def get_connections(
        self, source: str, module_name: str, inst_name: str
    ) -> list[tuple]:
        return self.con.execute(
            """SELECT pin_name, net_name
               FROM   connections
               WHERE  source=? AND module_name=? AND inst_name=?
               ORDER  BY pin_name""",
            [source, module_name, inst_name],
        ).fetchall()

    def get_port_order(self, source: str, module_name: str) -> list[str]:
        row = self.con.execute(
            "SELECT port_order FROM modules WHERE source=? AND module_name=?",
            [source, module_name],
        ).fetchone()
        if row and row[0]:
            return [p.strip() for p in row[0].split(",") if p.strip()]
        return []