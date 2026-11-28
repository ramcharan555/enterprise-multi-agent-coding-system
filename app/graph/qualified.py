"""Conservative static dependency graph for versioned Python indexes."""

import ast
from collections import defaultdict
from pathlib import PurePosixPath

import networkx as nx


FIELDS = {'imports': 'IMPORTS', 'inherits_from': 'INHERITS_FROM', 'calls': 'CALLS', 'tests': 'TESTS'}


def module_name(path, source_prefix):
    relative = PurePosixPath(path)
    if source_prefix and relative.is_relative_to(source_prefix):
        relative = relative.relative_to(source_prefix)
    parts = relative.with_suffix('').parts
    return '.'.join(parts[:-1] if parts[-1] == '__init__' else parts)


def imported_names(tree, module, package_file):
    """Only module-level imports establish bindings. Multiple definitions stay ambiguous."""
    package = module.split('.') if package_file else module.split('.')[:-1]
    bindings = defaultdict(set)
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                key = alias.asname or alias.name.split('.')[0]
                bindings[key].add(alias.name if alias.asname else key)
        elif isinstance(node, ast.ImportFrom) and (not node.level or node.level <= len(package)):
            prefix = package[:len(package) - node.level + 1] if node.level else []
            if node.module:
                prefix = [*prefix, node.module]
            for alias in node.names:
                if alias.name != '*':
                    bindings[alias.asname or alias.name].add('.'.join([*prefix, alias.name]))
    return bindings


def build_qualified_graph(chunks, sources, source_prefix='src'):
    graph = nx.MultiDiGraph(schema_version=2)
    by_id = {c['chunk_id']: c for c in chunks}
    modules = {path: module_name(path, source_prefix) for path in sources}
    imports = {}
    for path, raw in sources.items():
        try:
            imports[path] = imported_names(ast.parse(raw), modules[path], path.endswith('__init__.py'))
        except SyntaxError:
            imports[path] = {}
    index, tests, names = defaultdict(list), defaultdict(list), {}

    def qualified(chunk):
        if chunk['chunk_id'] not in names:
            parent = by_id.get(chunk.get('parent'))
            base = qualified(parent) if parent else modules[chunk['file_path']]
            names[chunk['chunk_id']] = base if chunk['chunk_type'] == 'module' else '.'.join(filter(None, (base, chunk['name'])))
        return names[chunk['chunk_id']]

    for chunk in chunks:
        name = qualified(chunk)
        index[name].append(chunk['chunk_id'])
        if chunk['chunk_type'] in ('function', 'method') and chunk['name'].startswith('test_'):
            tests[chunk['name']].append(chunk['chunk_id'])
        chunk['qualified_name'] = name
        graph.add_node(chunk['chunk_id'], **{k: chunk[k] for k in ('name', 'file_path', 'start_line', 'end_line')},
                       node_type=chunk['chunk_type'], qualified_name=name)

    def resolve(chunk, raw, relation):
        path, head, _, tail = chunk['file_path'], *raw.partition('.')
        module = modules[path]
        parent = by_id.get(chunk.get('parent'))
        if relation == 'TESTS' and raw.startswith('test_'):
            return tests[raw]
        if head in ('self', 'cls') and parent and tail:
            return index[qualified(parent) + '.' + tail]
        if relation == 'IMPORTS':
            name = raw
            if raw.startswith('.'):
                package = module.split('.') if path.endswith('__init__.py') else module.split('.')[:-1]
                dots = len(raw) - len(raw.lstrip('.'))
                if dots > len(package):
                    return []
                name = '.'.join([*package[:len(package) - dots + 1], raw.lstrip('.')]).rstrip('.')
            return index[name]
        local = index['.'.join(filter(None, (module, raw)))]
        aliases = imports[path].get(head, ())
        if aliases:
            candidates = {cid for alias in aliases for cid in index[alias + ('.' + tail if tail else '')]}
            # A binding with multiple imports or a local shadow must not become a unique edge by coincidence.
            if len(aliases) != 1 or local:
                return [*sorted(candidates), *local, None]
            return sorted(candidates)
        return local

    for chunk in chunks:
        source = chunk['chunk_id']
        if chunk.get('parent') in by_id:
            graph.add_edge(source, chunk['parent'], key='DEFINED_IN', relationship='DEFINED_IN', resolution='internal')
        for field, relation in FIELDS.items():
            refs = set(chunk.get(field, ()))
            if relation == 'IMPORTS' and chunk['chunk_type'] == 'module':
                refs.update(name for bound in imports[chunk['file_path']].values() for name in bound)
            if relation == 'TESTS' and chunk['chunk_type'] in ('function', 'method') and chunk['name'].startswith('test_'):
                refs.update(chunk.get('calls', ()))
            for raw in sorted(refs):
                candidates = resolve(chunk, raw, relation)
                if len(candidates) == 1 and candidates[0] is not None:
                    if candidates[0] == source:
                        continue
                    graph.add_edge(source, candidates[0], key=relation, relationship=relation, resolution='internal')
                else:
                    state = 'ambiguous' if candidates else 'unresolved'
                    target = f'reference:{source}:{relation}:{raw}'
                    graph.add_node(target, node_type='reference', name=raw, resolution=state,
                                   candidates=sorted({cid for cid in candidates if cid}))
                    graph.add_edge(source, target, key=relation, relationship=relation, resolution=state)
    return graph
