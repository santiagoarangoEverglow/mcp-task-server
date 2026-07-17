"""
Servidor MCP de Gestión de Tareas — Everglow Onboarding (Ejercicio 1)

Un servidor MCP mínimo que expone herramientas para gestionar tareas
almacenadas en una base de datos SQLite local.

Tools:
  - list_tasks:   Lee tareas con filtros opcionales (estado, prioridad)
  - add_task:     Crea una nueva tarea
  - update_task:  Actualiza el estado o prioridad de una tarea existente
  - delete_task:  Elimina una tarea por ID

El servidor usa SQLite para que los datos sean dinámicos y persistentes
entre sesiones, sin necesidad de infraestructura externa.
"""

import sqlite3
import json
import os
from datetime import datetime
from mcp.server.fastmcp import FastMCP

# ── Configuración ──────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.db")

# ── Inicialización de la base de datos ─────────────────────────────
def init_db():
    """Crea la tabla de tareas si no existe."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT    DEFAULT '',
            status      TEXT    NOT NULL DEFAULT 'pendiente',
            priority    TEXT    NOT NULL DEFAULT 'media',
            created_at  TEXT    NOT NULL,
            updated_at  TEXT    NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ── Helpers ────────────────────────────────────────────────────────
VALID_STATUSES = {"pendiente", "en_progreso", "completada"}
VALID_PRIORITIES = {"baja", "media", "alta", "urgente"}

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row)

def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")

# ── Servidor MCP ───────────────────────────────────────────────────
mcp = FastMCP("Task Manager")

# ── Tool 1: Lectura ────────────────────────────────────────────────
@mcp.tool()
def list_tasks(
    status: str | None = None,
    priority: str | None = None
) -> str:
    """
    Lista las tareas almacenadas, con filtros opcionales.

    Args:
        status: Filtrar por estado (pendiente | en_progreso | completada).
                Si no se indica, devuelve todas.
        priority: Filtrar por prioridad (baja | media | alta | urgente).
                  Si no se indica, devuelve todas.

    Returns:
        JSON con la lista de tareas encontradas.
    """
    # Validación de parámetros
    if status and status not in VALID_STATUSES:
        return json.dumps({
            "error": f"Estado inválido: '{status}'. "
                     f"Valores permitidos: {sorted(VALID_STATUSES)}"
        }, ensure_ascii=False)

    if priority and priority not in VALID_PRIORITIES:
        return json.dumps({
            "error": f"Prioridad inválida: '{priority}'. "
                     f"Valores permitidos: {sorted(VALID_PRIORITIES)}"
        }, ensure_ascii=False)

    query = "SELECT * FROM tasks WHERE 1=1"
    params: list = []

    if status:
        query += " AND status = ?"
        params.append(status)
    if priority:
        query += " AND priority = ?"
        params.append(priority)

    query += " ORDER BY id DESC"

    conn = get_conn()
    try:
        rows = conn.execute(query, params).fetchall()
        tasks = [row_to_dict(r) for r in rows]
        return json.dumps({
            "total": len(tasks),
            "tasks": tasks
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Error al consultar tareas: {e}"}, ensure_ascii=False)
    finally:
        conn.close()


# ── Tool 2: Escritura ──────────────────────────────────────────────
@mcp.tool()
def add_task(
    title: str,
    description: str = "",
    priority: str = "media"
) -> str:
    """
    Crea una nueva tarea.

    Args:
        title: Título de la tarea (obligatorio).
        description: Descripción detallada (opcional).
        priority: Prioridad (baja | media | alta | urgente). Por defecto: media.

    Returns:
        JSON con la tarea creada y su ID asignado.
    """
    if not title or not title.strip():
        return json.dumps({
            "error": "El título no puede estar vacío."
        }, ensure_ascii=False)

    if priority not in VALID_PRIORITIES:
        return json.dumps({
            "error": f"Prioridad inválida: '{priority}'. "
                     f"Valores permitidos: {sorted(VALID_PRIORITIES)}"
        }, ensure_ascii=False)

    now = now_iso()
    conn = get_conn()
    try:
        cursor = conn.execute(
            """INSERT INTO tasks (title, description, status, priority, created_at, updated_at)
               VALUES (?, ?, 'pendiente', ?, ?, ?)""",
            (title.strip(), description.strip(), priority, now, now)
        )
        conn.commit()
        task_id = cursor.lastrowid

        return json.dumps({
            "message": "Tarea creada correctamente.",
            "task": {
                "id": task_id,
                "title": title.strip(),
                "description": description.strip(),
                "status": "pendiente",
                "priority": priority,
                "created_at": now,
                "updated_at": now
            }
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Error al crear tarea: {e}"}, ensure_ascii=False)
    finally:
        conn.close()


# ── Tool 3: Actualización ─────────────────────────────────────────
@mcp.tool()
def update_task(
    task_id: int,
    status: str | None = None,
    priority: str | None = None
) -> str:
    """
    Actualiza el estado y/o la prioridad de una tarea existente.

    Args:
        task_id: ID numérico de la tarea a actualizar.
        status: Nuevo estado (pendiente | en_progreso | completada).
        priority: Nueva prioridad (baja | media | alta | urgente).

    Returns:
        JSON con la tarea actualizada, o error si no se encuentra.
    """
    if status is None and priority is None:
        return json.dumps({
            "error": "Debes indicar al menos un campo a actualizar (status o priority)."
        }, ensure_ascii=False)

    if status and status not in VALID_STATUSES:
        return json.dumps({
            "error": f"Estado inválido: '{status}'. "
                     f"Valores permitidos: {sorted(VALID_STATUSES)}"
        }, ensure_ascii=False)

    if priority and priority not in VALID_PRIORITIES:
        return json.dumps({
            "error": f"Prioridad inválida: '{priority}'. "
                     f"Valores permitidos: {sorted(VALID_PRIORITIES)}"
        }, ensure_ascii=False)

    conn = get_conn()
    try:
        # Verificar que la tarea existe
        existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not existing:
            return json.dumps({
                "error": f"No se encontró ninguna tarea con id={task_id}."
            }, ensure_ascii=False)

        # Construir UPDATE dinámico
        fields = []
        params: list = []
        if status:
            fields.append("status = ?")
            params.append(status)
        if priority:
            fields.append("priority = ?")
            params.append(priority)

        fields.append("updated_at = ?")
        params.append(now_iso())
        params.append(task_id)

        conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()

        updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return json.dumps({
            "message": "Tarea actualizada correctamente.",
            "task": row_to_dict(updated)
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Error al actualizar tarea: {e}"}, ensure_ascii=False)
    finally:
        conn.close()


# ── Tool 4: Eliminación ───────────────────────────────────────────
@mcp.tool()
def delete_task(task_id: int) -> str:
    """
    Elimina una tarea por su ID.

    Args:
        task_id: ID numérico de la tarea a eliminar.

    Returns:
        JSON confirmando la eliminación o indicando error si no existe.
    """
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not existing:
            return json.dumps({
                "error": f"No se encontró ninguna tarea con id={task_id}."
            }, ensure_ascii=False)

        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()

        return json.dumps({
            "message": f"Tarea id={task_id} eliminada correctamente.",
            "deleted_task": row_to_dict(existing)
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Error al eliminar tarea: {e}"}, ensure_ascii=False)
    finally:
        conn.close()


# ── Punto de entrada ───────────────────────────────────────────────
if __name__ == "__main__":
    mcp.run()
