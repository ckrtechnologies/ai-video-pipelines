"""
Stateful canvas evolution engine.

Maintains persistent nodes, edges, camera coordinates, telemetry, and packet flows
across beats so each beat applies a clean delta on top of the previous diagram state.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BeatSnapshot:
    beat_index: int
    chapter: str
    narration: str
    nodes: dict[str, dict[str, Any]]
    edges: dict[str, dict[str, Any]]
    newly_added_nodes: set[str] = field(default_factory=set)
    newly_added_edges: set[str] = field(default_factory=set)
    packets: list[dict[str, Any]] = field(default_factory=list)
    prev_camera: dict[str, float] = field(default_factory=lambda: {"cx": 960.0, "cy": 540.0, "zoom": 1.0})
    camera: dict[str, float] = field(default_factory=lambda: {"cx": 960.0, "cy": 540.0, "zoom": 1.0})
    prev_telemetry: dict[str, Any] = field(default_factory=dict)
    telemetry: dict[str, Any] = field(default_factory=dict)
    callout: dict[str, Any] | None = None
    overlay: dict[str, Any] | None = None
    fullscreen: dict[str, Any] | None = None
    scene_type: str = "canvas"
    raw_beat: dict[str, Any] = field(default_factory=dict)
    is_chapter_start: bool = False
    chapter_index: int = 1
    highlight_nodes: set[str] = field(default_factory=set)
    highlight_edges: set[str] = field(default_factory=set)


def flatten_beats(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Supports either top-level `beats[]` or `chapters[] -> beats[]`."""
    if "chapters" in data and isinstance(data["chapters"], list):
        flat: list[dict[str, Any]] = []
        for ch in data["chapters"]:
            ch_title = ch.get("title", "")
            for b in ch.get("beats", []):
                b_copy = copy.deepcopy(b)
                b_copy.setdefault("chapter", ch_title)
                flat.append(b_copy)
        return flat
    return [copy.deepcopy(b) for b in data.get("beats", [])]


def build_state_timeline(data: dict[str, Any]) -> list[BeatSnapshot]:
    """Resolves every beat into a complete cumulative CanvasState snapshot."""
    beats = flatten_beats(data)
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[str, dict[str, Any]] = {}
    camera = {"cx": 960.0, "cy": 540.0, "zoom": 1.0}
    telemetry: dict[str, Any] = {}
    current_chapter = ""
    chapter_index = 0
    snapshots: list[BeatSnapshot] = []

    for idx, b in enumerate(beats, start=1):
        is_chapter_start = False
        if b.get("chapter") and str(b["chapter"]) != current_chapter:
            current_chapter = str(b["chapter"])
            chapter_index += 1
            is_chapter_start = chapter_index >= 2 or bool(b.get("chapter_slate"))
        elif b.get("chapter_slate"):
            is_chapter_start = True

        prev_camera = dict(camera)
        prev_telemetry = copy.deepcopy(telemetry)
        newly_added_nodes: set[str] = set()
        newly_added_edges: set[str] = set()

        # Reset canvas if explicitly requested (e.g., new independent chapter)
        if b.get("reset_canvas"):
            nodes.clear()
            edges.clear()

        for nid in b.get("remove_nodes", []):
            nodes.pop(nid, None)
            # Also drop dangling edges attached to removed node
            for eid in [k for k, e in edges.items() if e.get("from") == nid or e.get("to") == nid]:
                edges.pop(eid, None)

        for eid in b.get("remove_edges", []):
            edges.pop(eid, None)

        for n in b.get("add_nodes", []):
            nid = n["id"]
            nodes[nid] = copy.deepcopy(n)
            nodes[nid].setdefault("kind", "server")
            nodes[nid].setdefault("status", "healthy")
            nodes[nid].setdefault("sublabel", "")
            newly_added_nodes.add(nid)

        for nid, patch in b.get("update_nodes", {}).items():
            if nid in nodes:
                nodes[nid].update(copy.deepcopy(patch))

        for e in b.get("add_edges", []):
            eid = e.get("id") or f"{e['from']}->{e['to']}"
            e_copy = copy.deepcopy(e)
            e_copy["id"] = eid
            e_copy.setdefault("status", "healthy")
            e_copy.setdefault("label", "")
            e_copy.setdefault("style", "solid")
            edges[eid] = e_copy
            newly_added_edges.add(eid)

        for eid, patch in b.get("update_edges", {}).items():
            if eid in edges:
                edges[eid].update(copy.deepcopy(patch))

        if "camera" in b and isinstance(b["camera"], dict):
            cam = b["camera"]
            camera = {
                "cx": float(cam.get("cx", camera["cx"])),
                "cy": float(cam.get("cy", camera["cy"])),
                "zoom": float(cam.get("zoom", camera["zoom"])),
            }

        if "telemetry" in b and isinstance(b["telemetry"], dict):
            for k, v in b["telemetry"].items():
                telemetry[k] = copy.deepcopy(v)

        snapshots.append(
            BeatSnapshot(
                beat_index=idx,
                chapter=current_chapter,
                narration=b.get("narration", ""),
                nodes=copy.deepcopy(nodes),
                edges=copy.deepcopy(edges),
                newly_added_nodes=newly_added_nodes,
                newly_added_edges=newly_added_edges,
                packets=copy.deepcopy(b.get("packets", [])),
                prev_camera=prev_camera,
                camera=dict(camera),
                prev_telemetry=prev_telemetry,
                telemetry=copy.deepcopy(telemetry),
                callout=copy.deepcopy(b.get("callout")),
                overlay=copy.deepcopy(b.get("overlay")),
                fullscreen=copy.deepcopy(b.get("fullscreen")),
                scene_type=("fullscreen" if b.get("fullscreen") else b.get("type", "canvas")),
                raw_beat=copy.deepcopy(b),
                is_chapter_start=is_chapter_start,
                chapter_index=max(1, chapter_index),
                highlight_nodes=set(b.get("highlight_nodes", [])),
                highlight_edges=set(b.get("highlight_edges", [])),
            )
        )

    return snapshots


def validate_canvas_beats(data: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Validates node/edge references, spacing, camera zoom, and narration pacing."""
    errors: list[str] = []
    warnings: list[str] = []
    beats = flatten_beats(data)
    if not beats:
        return ["No beats found in beats.json"], warnings

    snapshots = build_state_timeline(data)
    for snap in snapshots:
        b_idx = snap.beat_index
        words = len(snap.narration.split())
        if words == 0:
            errors.append(f"Beat {b_idx}: empty narration")
        elif words > 36:
            warnings.append(f"Beat {b_idx}: narration has {words} words (recommend <=30 for tight pacing)")

        # Edge endpoints must exist
        for eid, edge in snap.edges.items():
            if edge.get("from") not in snap.nodes:
                errors.append(f"Beat {b_idx}: edge '{eid}' references missing source node '{edge.get('from')}'")
            if edge.get("to") not in snap.nodes:
                errors.append(f"Beat {b_idx}: edge '{eid}' references missing target node '{edge.get('to')}'")

        # Packet edge references must exist
        for pkt in snap.packets:
            pe = pkt.get("edge", "")
            if pe not in snap.edges:
                errors.append(f"Beat {b_idx}: packet references missing edge '{pe}'")

        # Check minimum distance between nodes to prevent overlap
        node_list = list(snap.nodes.values())
        for i in range(len(node_list)):
            for j in range(i + 1, len(node_list)):
                dx = float(node_list[i]["x"]) - float(node_list[j]["x"])
                dy = float(node_list[i]["y"]) - float(node_list[j]["y"])
                dist = math.hypot(dx, dy)
                if dist < 170.0:
                    warnings.append(
                        f"Beat {b_idx}: nodes '{node_list[i]['id']}' and '{node_list[j]['id']}' are close ({dist:.0f}px)"
                    )

        zoom = snap.camera.get("zoom", 1.0)
        if not (0.35 <= zoom <= 2.5):
            warnings.append(f"Beat {b_idx}: camera zoom {zoom} outside recommended 0.35..2.5 range")

    # Hybrid pacing & visual variety checks (prevent staring at Home Canvas too long)
    consec_canvas = 0
    canvas_count = 0
    for snap in snapshots:
        if snap.scene_type == "canvas":
            consec_canvas += 1
            canvas_count += 1
            if consec_canvas == 4:
                warnings.append(
                    f"Beat {snap.beat_index}: {consec_canvas} consecutive 'canvas' beats — cut to broll/motion_card/chart for engagement"
                )
        else:
            consec_canvas = 0

    if len(snapshots) >= 10:
        canvas_pct = (canvas_count / len(snapshots)) * 100.0
        if canvas_pct > 50.0:
            warnings.append(
                f"Visual variety: {canvas_pct:.0f}% of beats are 'canvas' (target <=45%; mix in broll, motion_card, tactile_3d, web_scroll)"
            )

    seen_broll: dict[str, int] = {}
    for snap in snapshots:
        if snap.scene_type == "broll":
            q = str(snap.raw_beat.get("broll_query", "")).strip().lower()
            if q and q in seen_broll:
                warnings.append(f"Beat {snap.beat_index}: duplicate broll_query '{q}' (already used at Beat {seen_broll[q]})")
            elif q:
                seen_broll[q] = snap.beat_index

    return errors, warnings
