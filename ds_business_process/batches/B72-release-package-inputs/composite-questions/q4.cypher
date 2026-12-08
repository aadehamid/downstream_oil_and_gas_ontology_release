// title: The impact of a late source system: the tables, data products and KPIs that depend on it, on both graphs
// param: system | required | The system's code. Case is ignored.
// language-tagged: label
//
// One row per thing that depends on the system. The KPI Store graph gives the replica tables that copy the
// system and everything built from them. The governance graph gives the tables the system holds and, where it
// records lineage, the tables built from those.
//
// Part 1, KPI Store graph. The replica tables that copy the system, the tables built from them through at most
// 6 steps of lineage, and the data products and KPIs the built tables serve. A table more than 6 steps away is
// not found. A system the ontology does not hold gives an empty list here, and the governance graph still answers.
CALL () {
  USE graph.byName($reference_graph)
  OPTIONAL MATCH (s:{{label:ontology_system.node}})
  WHERE toLower(s.{{property:ontology_system.code}}) = toLower($system)
  OPTIONAL MATCH (replica:{{label:platform_table.node}})-[:{{relationship:platform_table.copies_system}}]->(s)
  OPTIONAL MATCH (built:{{label:platform_table.node}})-[:{{relationship:platform_table.derived_from}}*1..6]->(replica)
  OPTIONAL MATCH (built)-[:{{relationship:platform_table.in_layer}}]->(l:{{label:layer.node}})
  OPTIONAL MATCH (built)-[:{{relationship:platform_table.part_of}}]->(p:{{label:data_product.node}})
  OPTIONAL MATCH (built)-[:{{relationship:platform_table.serves_measure}}]->(m:{{label:measure.node}})
  // Four lists in one shape (kind, name, label, layer), so the rows of both graphs fit one table. An entry with
  // no name comes from an optional match that found nothing, or from a node with no name. The RETURN drops it.
  WITH collect(DISTINCT {kind: 'replica table', name: replica.{{property:platform_table.full_name}},
                         label: null, layer: 'replica'})
     + collect(DISTINCT {kind: CASE l.{{property:layer.code}} WHEN 'metric-view' THEN 'metric view'
                                    ELSE l.{{property:layer.code}} + ' table' END,
                         name: built.{{property:platform_table.full_name}},
                         label: null, layer: l.{{property:layer.code}}})
     + collect(DISTINCT {kind: 'data product', name: p.{{property:data_product.code}},
                         label: p.{{property:data_product.name}}, layer: null})
     + collect(DISTINCT {kind: 'kpi', name: m.{{property:measure.code}},
                         label: m.{{property:measure.name}}, layer: null}) AS things
  RETURN [thing IN things WHERE thing.name IS NOT NULL | thing {.*, graph: 'kpi store'}] AS in_kpi_store
}
// Part 2, governance graph. The tables the system holds. The four variants below differ in two things only:
// whether the governance graph records lineage (then the tables built from those are listed too), and whether
// its tables have a layer property (then each row shows the layer).
CALL () {
  USE graph.byName($governance_graph)
  OPTIONAL MATCH (g:{{label:system.node}})
  WHERE toLower(g.{{property:system.code}}) = toLower($system)
  OPTIONAL MATCH heldRoute = (g){{path:system_to_table}}(t:{{label:table.node}})
  WHERE any(route IN $system_to_table_paths WHERE size(relationships(heldRoute)) = size(route)
            AND all(i IN range(0, size(route) - 1)
                    WHERE route[i][0] IN labels(nodes(heldRoute)[i])
                      AND route[i][1] = type(relationships(heldRoute)[i])
                      AND route[i][2] IN labels(nodes(heldRoute)[i + 1])))
//#if table.derived_from
  OPTIONAL MATCH (built:{{label:table.node}})-[:{{relationship:table.derived_from}}*1..6]->(t)
//#if table.layer
  WITH collect(DISTINCT {kind: 'table', name: t.{{property:table.qualified_name}}, label: null,
                         layer: t.{{property:table.layer}}})
     + collect(DISTINCT {kind: 'derived table', name: built.{{property:table.qualified_name}}, label: null,
                         layer: built.{{property:table.layer}}}) AS things
//#else
  WITH collect(DISTINCT {kind: 'table', name: t.{{property:table.qualified_name}}, label: null, layer: null})
     + collect(DISTINCT {kind: 'derived table', name: built.{{property:table.qualified_name}}, label: null,
                         layer: null}) AS things
//#endif
//#else
//#if table.layer
  WITH collect(DISTINCT {kind: 'table', name: t.{{property:table.qualified_name}}, label: null,
                         layer: t.{{property:table.layer}}}) AS things
//#else
  WITH collect(DISTINCT {kind: 'table', name: t.{{property:table.qualified_name}}, label: null, layer: null})
       AS things
//#endif
//#endif
  RETURN [thing IN things WHERE thing.name IS NOT NULL | thing {.*, graph: 'governance'}] AS in_governance
}
// One row per thing. The KPI Store's rows come first, in the order of the chain from replica table to KPI.
UNWIND in_kpi_store + in_governance AS thing
RETURN thing.graph AS graph, thing.kind AS kind, thing.name AS name, thing.label AS label, thing.layer AS layer
ORDER BY graph DESC, CASE kind WHEN 'replica table' THEN 1 WHEN 'silver table' THEN 2 WHEN 'gold table' THEN 3
                               WHEN 'metric view' THEN 4 WHEN 'data product' THEN 5 WHEN 'kpi' THEN 6
                               WHEN 'table' THEN 7 ELSE 8 END, name
