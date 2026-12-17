"""Recover editable surfaces from the split vertices of ALO shadow volumes."""

import bmesh


class _Groups:
    def __init__(self, size):
        self.parents = list(range(size))

    def find(self, index):
        while self.parents[index] != index:
            self.parents[index] = self.parents[self.parents[index]]
            index = self.parents[index]
        return index

    def join(self, a, b):
        self.parents[self.find(b)] = self.find(a)


def _edges(triangle):
    a, b, c = triangle
    return ((a, b), (b, c), (c, a))


def restore_surface(positions, faces, weights=None):
    """Return original indices and faces, or None for ambiguous input.

    ALO joins adjacent faces with zero-width strips for shadow extrusion.
    Reconstruct only those seams. A global merge by distance also joins parts
    that just happen to touch, changing the topology of the shadow volume.
    """
    seams = _Groups(len(positions))
    for face in faces:
        for a, b in _edges(face):
            if tuple(positions[a]) == tuple(positions[b]) and (not weights or weights[a] == weights[b]):
                seams.join(a, b)

    # Opposite triangles on exactly the same seam cancel in a closed volume.
    # A same-winding duplicate is ambiguous, so leave it to normal validation.
    by_vertices = {}
    for face in faces:
        tri = tuple(seams.find(i) for i in face)
        if len(set(tri)) == 3:
            by_vertices.setdefault(tuple(sorted(tri)), []).append(tri)
    surface = []
    for group in by_vertices.values():
        if len(group) == 1:
            surface.append(group[0])
        elif len(group) != 2 or _edges(group[0])[0] in _edges(group[1]):
            return None
    if not surface:
        return None

    # Join corners through unambiguous edges. Two closed shells may touch
    # along one edge without being part of the same connected fan.
    uses = {}
    for face_index, face in enumerate(surface):
        for i, edge in enumerate(_edges(face)):
            uses.setdefault(tuple(sorted(edge)), []).append((face_index, i))
    corners = _Groups(3 * len(surface))
    boundaries = 0
    for links in uses.values():
        if len(links) == 2:
            (a, i), (b, j) = links
            if surface[a][i] != surface[b][(j + 1) % 3]:
                return None
            corners.join(3 * a + i, 3 * b + (j + 1) % 3)
            corners.join(3 * a + (i + 1) % 3, 3 * b + j)
        elif len(links) == 1 and len(surface) == len(by_vertices):
            # Keep existing open boundaries editable. Never cap them here or
            # allow a cancelled triangle pair to open a new hole.
            boundaries += 1
        elif len(links) % 2:
            return None

    vertices, result, indices, directed = [], [], {}, set()
    for face_index, face in enumerate(surface):
        triangle = []
        for i, source in enumerate(face):
            corner = corners.find(3 * face_index + i)
            if corner not in indices:
                indices[corner] = len(vertices)
                vertices.append(source)
            triangle.append(indices[corner])
        for edge in _edges(triangle):
            if edge in directed:
                return None
            directed.add(edge)
        result.append(triangle)
    if sum((b, a) not in directed for a, b in directed) != boundaries:
        return None
    return vertices, result


def fill_holes(mesh, limit):
    """Opt-in repair. Only write back a closed, consistently wound surface."""
    if limit < 3:
        return 0
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        boundary = [edge for edge in bm.edges if edge.is_boundary]
        if not boundary:
            return 0
        caps = bmesh.ops.holes_fill(bm, edges=boundary, sides=limit)['faces']
        count = len(caps)
        if not count:
            return 0
        bmesh.ops.triangulate(bm, faces=caps)
        if not all(e.is_contiguous for e in bm.edges) or not all(v.is_manifold for v in bm.verts):
            return 0
        bm.to_mesh(mesh)
        return count
    finally:
        bm.free()
