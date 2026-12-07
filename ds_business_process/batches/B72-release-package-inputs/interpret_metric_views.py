"""Read direct dependency evidence from saved Databricks metric-view definitions."""

from dataclasses import asdict, dataclass
import json

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope
import yaml


class DefinitionError(ValueError):
    """An observation could not be interpreted as a metric-view definition."""


@dataclass
class MetricView:
    name: str
    source: str
    source_is_sql: bool
    tables: list[str]
    filter: str
    dimensions: list[dict]
    measures: list[dict]
    measure_columns: list[str]
    source_name: str | None

    def reads_column(self, column):
        """Check authored expressions for a named column without inferring its source table."""
        texts = [field["expr"] for field in self.dimensions + self.measures] + [self.filter]
        return any(name == column.lower() for text in texts for _, name in columns_in_sql(text))


def statements(sql):
    try:
        return [tree for tree in sqlglot.parse(sql, read="databricks") if tree is not None]
    except sqlglot.errors.SqlglotError:
        raise DefinitionError("Cannot parse the Databricks SQL.") from None


def qualify(table, catalog, schema):
    if not isinstance(table.this, exp.Identifier):
        raise DefinitionError("Cannot resolve a dynamic or non-table source.")
    parts = (table.catalog or catalog, table.db or schema, table.name)
    if not all(parts):
        raise DefinitionError("Cannot resolve a source without a catalog and schema.")
    return ".".join(parts).lower()


def tables_in_sql(sql, catalog=None, schema=None):
    queries = statements(sql)
    if len(queries) != 1 or not isinstance(queries[0], exp.Query):
        raise DefinitionError("Expected a single Databricks SQL query.")
    tree, = queries
    cte_references = set()
    try:
        for scope in traverse_scope(tree):
            cte_names = {name.lower() for name in scope.cte_sources}
            cte_references.update(id(table) for table in scope.tables
                                  if not table.db and not table.catalog and table.name.lower() in cte_names)
    except sqlglot.errors.SqlglotError:
        raise DefinitionError("Cannot resolve the query's common table expressions.") from None
    return sorted({qualify(table, catalog, schema) for table in tree.find_all(exp.Table)
                   if id(table) not in cte_references})


def expression_tree(expression):
    if not expression:
        return None
    trees = statements(expression)
    if len(trees) != 1:
        raise DefinitionError("Expected a single Databricks SQL expression.")
    return trees[0]


def columns_in_sql(expression):
    """Return (qualifier, column) pairs for names used in one expression."""
    tree = expression_tree(expression)
    if tree is None:
        return []
    return sorted({(column.table.lower(), column.name.lower())
                   for column in tree.find_all(exp.Column) if column.name})


def measure_references(expression):
    tree = expression_tree(expression)
    if tree is None:
        return []
    return [argument.sql(dialect="databricks")
            for function in tree.find_all(exp.Anonymous, bfs=False) if function.name.upper() == "MEASURE"
            for argument in function.expressions if isinstance(argument, exp.Column)]


def source_tables(source, catalog, schema):
    if len(statements(source)) != 1:
        raise DefinitionError("Expected one table name or SQL query as the source.")
    try:
        table = sqlglot.parse_one(source, read="databricks", into=exp.Table)
    except sqlglot.errors.ParseError:
        return True, tables_in_sql(source, catalog, schema)
    if any(value is not None for key, value in table.args.items() if key not in {"catalog", "db", "this"}):
        raise DefinitionError("Expected an unadorned table name as the source.")
    return False, [qualify(table, catalog, schema)]


def text(value):
    if not isinstance(value, str):
        raise DefinitionError("Expected a text value in the metric-view definition.")
    return value


def join_sources(joins, ancestors=()):
    if not isinstance(joins, list) or id(joins) in ancestors:
        raise DefinitionError("Expected a list of metric-view joins without recursive aliases.")
    for join in joins:
        yield text(join["source"])
        yield from join_sources(join.get("joins", []), (*ancestors, id(joins)))


def fields(items, *, measure=False):
    if not isinstance(items, list):
        raise DefinitionError("Expected a list of metric-view fields.")
    for item in items:
        expr = text(item["expr"])
        expression_tree(expr)
        field = {key: item[key] for key in ("display_name", "synonyms", "format", "comment") if key in item}
        field.update(name=text(item.get("name", "")), expr=expr)
        if measure:
            field["measure_refs"] = measure_references(expr)
        yield field


def interpret_definition(table, observation):
    """Interpret the checked DESCRIBE evidence without modifying the original report."""
    try:
        document = yaml.safe_load(observation["view_text"])
    except yaml.YAMLError:
        raise DefinitionError("The metric-view definition is not valid YAML.") from None
    if not isinstance(document, dict) or "source" not in document:
        raise DefinitionError("The metric-view definition names no source.")
    if str(document.get("version")) not in {"0.1", "1.1"}:
        raise DefinitionError("Unsupported metric-view YAML version.")
    catalog, schema, name = (table[field] for field in ("table_catalog", "table_schema", "table_name"))
    source = text(document["source"]).strip()
    is_sql, tables = source_tables(source, catalog, schema)
    for join in join_sources(document.get("joins", [])):
        tables.extend(source_tables(join, catalog, schema)[1])
    if "fields" in document and "dimensions" in document:
        raise DefinitionError("Use one of fields or dimensions in a metric view.")
    declared_fields = document.get("fields", document.get("dimensions", []))
    filter_expression = text(document.get("filter", ""))
    expression_tree(filter_expression)
    return MetricView(
        name=".".join((catalog, schema, name)),
        source=source,
        source_is_sql=is_sql,
        tables=sorted(set(tables)),
        filter=filter_expression,
        dimensions=list(fields(declared_fields)),
        measures=list(fields(document.get("measures", []), measure=True)),
        measure_columns=observation["measure_columns"],
        source_name=observation["source_name"],
    )


def interpret_discovery(report):
    """Return parsed definitions and explicitly retain failures from the raw observations."""
    results = {}
    for key, observation in sorted(report["metric_views"].items()):
        if observation["status"] != "observed":
            results[key] = dict(observation)
            continue
        try:
            view = asdict(interpret_definition(report["tables"][key], observation))
            json.dumps(view, allow_nan=False)
        except DefinitionError as error:
            results[key] = {"status": "uninterpretable_definition", "reason": str(error)}
        except (AttributeError, KeyError, RecursionError, TypeError, ValueError):
            results[key] = {"status": "uninterpretable_definition", "reason": "Malformed metric-view definition."}
        else:
            results[key] = {"status": "interpreted", **view}
    return results
