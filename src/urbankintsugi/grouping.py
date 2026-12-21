"""Regroupement : composantes connexes du graphe des paires vérifiées géométriquement."""
import networkx as nx


def group_images(pairs, min_inliers=50, min_size=3) -> list[list[str]]:
    """pairs : itérable de (image_a, image_b, nombre_d_inliers)."""
    graph = nx.Graph()
    graph.add_edges_from((a, b) for a, b, n in pairs if n >= min_inliers)
    groups = [sorted(c) for c in nx.connected_components(graph) if len(c) >= min_size]
    return sorted(groups, key=lambda g: (-len(g), g[0]))
