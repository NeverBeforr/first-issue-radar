"""First Issue Radar's read-only GitHub collector.

Run python -m collector from the project root. config/source.json sets the
repository and label budgets. The collector rechecks claims and linked PRs,
keeps recovery state in local SQLite, and exports three public JSON files.
"""
