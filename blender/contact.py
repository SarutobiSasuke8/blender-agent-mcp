"""Find separate surface groups on static, unmodified meshes in world coordinates."""
from mathutils.bvhtree import BVHTree


def islands(mesh):
    # Number in descending vertex count, breaking ties by first vertex, as in regions().
    links = [[] for _ in mesh.vertices]
    for e in mesh.edges:
        i, j = e.vertices
        links[i].append(j)
        links[j].append(i)
    labels = [-1] * len(links)
    sizes = []
    for i in range(len(links)):
        if labels[i] >= 0:
            continue
        pending, count = [i], 0
        while pending:
            v = pending.pop()
            if labels[v] >= 0:
                continue
            labels[v] = len(sizes)
            count += 1
            pending.extend(links[v])
        sizes.append(count)
    order = sorted(range(len(sizes)), key=lambda k: -sizes[k])
    rank = {label:i for i, label in enumerate(order)}
    return [rank[x] for x in labels], len(sizes)


def surface(obj, triangles):
    remap, coords, faces = {}, [], []
    for tri in triangles:
        for i in tri:
            if i not in remap:
                remap[i] = len(coords)
                coords.append(obj.matrix_world @ obj.data.vertices[i].co)
        faces.append([remap[i] for i in tri])
    return BVHTree.FromPolygons(coords, faces, all_triangles=True) if faces else None


def audit(source, extras, limit=64):
    labels, count = islands(source.data)
    # Large disconnected sources are still usable as one anchor for testing added parts.
    grouped = count > limit
    parts = [[] for _ in range(1 if grouped else count)]
    for tri in source.data.loop_triangles:
        parts[0 if grouped else labels[tri.vertices[0]]].append(tuple(tri.vertices))
    trees = [surface(source, part) for part in parts]
    trees.extend(surface(o, (tuple(t.vertices) for t in o.data.loop_triangles)) for o in extras)
    adjacency = [set() for _ in trees]
    for i, tree in enumerate(trees):
        if tree is None:
            continue
        for j in range(i):
            if trees[j] and tree.overlap(trees[j]):
                adjacency[i].add(j)
                adjacency[j].add(i)

    def clusters(n):
        seen, result = set(), []
        for root in range(n):
            if root in seen:
                continue
            stack, values = [root], []
            while stack:
                v = stack.pop()
                if v in seen or v >= n:
                    continue
                seen.add(v)
                values.append(v)
                stack.extend(adjacency[v])
            result.append(sorted(values))
        return result

    base = len(parts)
    groups = clusters(len(trees))
    return dict(source_grouped=grouped,
                before=None if grouped else len(clusters(base)),
                after=None if grouped else len(groups),
                components=[dict(islands=[] if grouped else [v for v in group if v < base],
                                 details=[v-base for v in group if v >= base]) for group in groups],
                detached_details=[v-base for group in groups if group[0] >= base for v in group])
