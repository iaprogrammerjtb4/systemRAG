from __future__ import annotations


def normalize_path_slash(p: str) -> str:
    """Normaliza separadores y espacios; no fuerza minúsculas (paths pueden ser case-sensitive en algunos sistemas)."""
    return p.strip().replace("\\", "/")


def normalize_folder_prefix_for_match(prefix: str) -> str:
    """
    Convierte un prefijo de carpeta del usuario en forma comparable:
    - Siempre empieza con /
    - Termina con / para que `/Docs` no matchee `/Documents` por error (solo hijos).
    """
    p = normalize_path_slash(prefix)
    if not p.startswith("/"):
        p = "/" + p
    if not p.endswith("/"):
        p = p + "/"
    return p.lower()


def _logical_suffix_after_root(path: str) -> str:
    """
    Para rutas de Graph (`.../drive/root:/Carpeta/...`) devuelve la parte lógica tras `root:`.
    Para rutas tipo Google Drive (`/Carpeta/archivo`) devuelve la ruta sin cambios relevantes.
    """
    p = normalize_path_slash(path).lower()
    if "/root:" in p:
        return p.split("/root:", 1)[-1].lstrip("/")
    return p.lstrip("/")


def file_path_matches_folder_prefixes(file_path: str, folder_prefixes: list[str]) -> bool:
    """
    True si `file_path` cae bajo alguno de los prefijos (carpetas) indicados.
    Si `folder_prefixes` está vacío, no se filtra.
    """
    if not folder_prefixes:
        return True

    fp = normalize_path_slash(file_path).lower()
    fp_suffix = _logical_suffix_after_root(file_path)
    for raw in folder_prefixes:
        pref = normalize_folder_prefix_for_match(raw)
        base = pref.rstrip("/")
        # Coincidencia: hijos bajo la carpeta, o el archivo exactamente en esa ruta (sin trailing slash).
        if fp.startswith(pref) or fp == base:
            return True
        # También permite prefijos “cortos” (p.ej. `Documents/`) aunque el archivo venga como `/drive/root:/Documents/...`.
        raw_norm = normalize_path_slash(raw).lower()
        if "/root:" in raw_norm:
            raw_suffix = _logical_suffix_after_root(raw)
        else:
            raw_suffix = raw_norm.lstrip("/")
        if raw_suffix:
            ps = raw_suffix if raw_suffix.endswith("/") else raw_suffix + "/"
            if fp_suffix.startswith(ps) or fp_suffix == raw_suffix.rstrip("/"):
                return True
    return False
