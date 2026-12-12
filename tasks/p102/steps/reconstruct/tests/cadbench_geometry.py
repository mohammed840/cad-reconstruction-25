"""CADBench geometry functions, revision 95207e09bfcbd4a150a2bd203238eef3123b4304.
See CADBench-LICENSE.txt. This valid-solid path requires mesh Booleans to succeed.
"""
from typing import Tuple
from tempfile import TemporaryDirectory
from pathlib import Path
import cadquery as cq
import numpy as np
import open3d as o3d
import pymeshlab as pml
import trimesh
from scipy.spatial import cKDTree

def process_mesh(mesh: trimesh.Trimesh, num_points: int = 10000):
    
    verts = mesh.vertices
    tris = mesh.faces
    
    mesh = o3d.geometry.TriangleMesh()

    mesh.vertices = o3d.utility.Vector3dVector(verts)
    mesh.triangles = o3d.utility.Vector3iVector(tris)
    
    pcd = mesh.sample_points_uniformly(number_of_points=num_points)
    
    points = np.asarray(pcd.points)
    
    return points, verts, tris

mesh_to_points = process_mesh


def iou(shape_1, shape_2):
    return shape_1.intersection(shape_2).mass / shape_1.union(shape_2).mass

def alpha_wrap(mesh: trimesh.Trimesh,
               alpha_fraction: float = 1e-3,
               offset_fraction: float = 1e-4) -> trimesh.Trimesh:
    """CGAL `alpha_wrap_3` via pymeshlab — guaranteed watertight,
    non-self-intersecting outer wrap. Apply at input boundaries before any
    volumetric work (IoU, mass properties)."""
    ms = pml.MeshSet()
    ms.add_mesh(pml.Mesh(
        vertex_matrix=np.ascontiguousarray(mesh.vertices, dtype=np.float64),
        face_matrix=np.ascontiguousarray(mesh.faces, dtype=np.int32),
    ))
    last_err = None
    for kwargs in (
        {"alpha_fraction": alpha_fraction, "offset_fraction": offset_fraction},
        {"alpha_relative": alpha_fraction, "offset_relative": offset_fraction},
        {},
    ):
        try:
            ms.apply_filter("generate_alpha_wrap", **kwargs)
            cm = ms.current_mesh()
            v = np.asarray(cm.vertex_matrix(), dtype=np.float64)
            f = np.asarray(cm.face_matrix(), dtype=np.int64)
            return trimesh.Trimesh(vertices=v, faces=f, process=False)
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"alpha_wrap failed: {last_err}")

def compute_mass_properties(mesh : trimesh.Trimesh) -> Tuple[float, np.ndarray, np.ndarray]:
    """Compute mass properties such as volume (interpreted as mass for unit density)
    and the center of mass of the given shape."""
    mass = mesh.mass
    center_of_mass = mesh.center_mass
    matrix_of_inertia = mesh.moment_inertia
    P = trimesh.inertia.principal_axis(matrix_of_inertia)[1].T[:,::-1]
    
    return mass, center_of_mass, matrix_of_inertia, P

def normalize_shape_bounding_box(shape : trimesh.Trimesh) -> trimesh.Trimesh:
    """Normalize the shape to fit in [-1, 1] along the largest dimension."""
    bbox = shape.bounds
    center = (bbox[0] + bbox[1]) / 2
    shape = shape.apply_translation(-center)
    scale = float(2 / (bbox[1] - bbox[0]).max())
    shape = shape.apply_scale(scale)
    return shape

def align_shapes(source : trimesh.Trimesh, target : trimesh.Trimesh) -> Tuple[trimesh.Trimesh, float]:
    """Align source to target using the center of mass and the principal axes of inertia. also return normalized IOU"""
    
    m1, c1, mat1, v1 = compute_mass_properties(target)
    m2, c2, mat2, v2 = compute_mass_properties(source)

    s1 = np.sqrt(np.linalg.trace(mat1)/m1)
    s2 = np.sqrt(np.linalg.trace(mat2)/m2)

    translation_vector = -c1
    shape_1 = target.copy()
    shape_1 = shape_1.apply_translation(translation_vector)
    shape_1 = shape_1.apply_scale(1/s1)
    
    translation_vector = -c2
    shape_2 = source.copy()
    shape_2 = shape_2.apply_translation(translation_vector)
    shape_2 = shape_2.apply_scale(1/s2)

    Rs = np.zeros((4,3,3))
    Rs[0] = v1 @ v2.T

    for i in range(3):
        # all possible 2 out of 3 permutations
        alignment = 1 - 2 * np.array([i>0, (i+1)%2, i%3<=1])
        Rs[i+1] = v1 @ (alignment[None,:] * v2).T
    
    best_IOU = iou(shape_1, shape_2)
    best_T = np.eye(3)
    best_T = np.pad(best_T, ((0,1),(0,1)), mode='constant', constant_values=0)
    best_T[3,3] = 1
    
    for i in range(4):
        R = Rs[i]
        R = np.pad(R, ((0,1),(0,1)), mode='constant', constant_values=0)
        R[3,3] = 1
        shape_2_aligned = shape_2.copy()
        shape_2_aligned = shape_2_aligned.apply_transform(R)
        
        IOU = iou(shape_1, shape_2_aligned)
        
        if IOU > best_IOU and IOU <= 1.0:
            best_IOU = IOU
            best_T = R
        
    # rotation to align 2 on 1
    R = best_T
    shape_2 = shape_2.apply_transform(R)
    shape_2 = shape_2.apply_scale(s1)
    translation_vector = c1
    shape_2 = shape_2.apply_translation(translation_vector)
    
    return shape_2, best_IOU

def surface_iou(shape_1 : trimesh.Trimesh, shape_2 : trimesh.Trimesh, n_points : int = 10000, threshold : float = 0.02) -> float:
    """Compute Surface IoU as the percentage of points with Chamfer Distance < threshold.
    
    Args:
        shape_1: First mesh
        shape_2: Second mesh
        n_points: Number of points to sample from each mesh
        threshold: Distance threshold for considering a point as matching (default: 0.02)
    
    Returns:
        Percentage of points (0-1) with distance < threshold
    """
    pc_1 = mesh_to_points(shape_1, num_points=n_points)[0]
    pc_2 = mesh_to_points(shape_2, num_points=n_points)[0]
    
    tree_1 = cKDTree(pc_1)
    tree_2 = cKDTree(pc_2)
    
    # Get nearest neighbor distances from pc_2 to pc_1
    distances_2to1, _ = tree_1.query(pc_2, k=1)
    # Get nearest neighbor distances from pc_1 to pc_2
    distances_1to2, _ = tree_2.query(pc_1, k=1)
    
    # Count points with distance < threshold
    points_below_threshold_2to1 = np.sum(distances_2to1 < threshold)
    points_below_threshold_1to2 = np.sum(distances_1to2 < threshold)
    
    # Average the percentage from both directions
    total_points = n_points * 2
    total_below_threshold = points_below_threshold_2to1 + points_below_threshold_1to2
    
    return float(total_below_threshold / total_points)

def measure(part, reference):
    o3d.utility.random.seed(42)
    meshes = []
    for shape in (part, reference):
        with TemporaryDirectory() as tmp:
            stl = Path(tmp) / "bracket.stl"
            cq.Workplane(obj=shape).export(str(stl))
            mesh = trimesh.load(stl)
        meshes.append(normalize_shape_bounding_box(alpha_wrap(mesh)))
    candidate, gold = meshes
    aligned, volume = align_shapes(candidate, gold)
    return {"volume_iou": float(volume), "surface_iou": surface_iou(aligned, gold)}
