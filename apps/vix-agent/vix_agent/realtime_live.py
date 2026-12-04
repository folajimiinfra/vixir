"""Native Full-Duplex Gemini 3.1 Flash Live + LangGraph Multi-Agent Realtime Voice Bridge.

Built for Vixir's virtual science laboratory:
- Streams raw 16 kHz mono 16-bit PCM binary frames continuously from the browser WebSocket to
  Google's `models/gemini-3.1-flash-live-preview` BidiGenerateContent WebSocket.
- Streams raw 24 kHz mono 16-bit PCM audio frames back to the browser in ~250–400 ms (no push-TTS!).
- Native server-side VAD (`automaticActivityDetection`) with true mid-sentence barge-in interruption
  (`serverContent.interrupted` -> immediate browser audio buffer flush).
- Native real-time `inputAudioTranscription` and `outputAudioTranscription` streamed live as both
  the student and Vix speak.
- Real Function-Calling Tools backed by our LangGraph Multi-Agent Specialists, Multi-Hop
  `LabKnowledgeGraph` (GraphRAG), `BM25Retriever`, `BenchArchitectSpecialist`, and `PolicyGuard`.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
from typing import Any

import aiohttp
from aiohttp import web

from .agents import AutoGenLabTeam
from .contracts import Mode, PointerTarget, ScreenMap
from .graph.nodes import BM25Retriever, _clean_spoken_text
from .graph.state import resolve_experiment_context
from .llm import _load_env_files
from .memory import GLOBAL_LAB_KG
from .tts import VOICE_PERSONA_MAP

logger = logging.getLogger("vix.realtime_live")

_load_env_files()

GEMINI_LIVE_MODEL = "models/gemini-3.1-flash-live-preview"
GEMINI_LIVE_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)

_TEAM = AutoGenLabTeam()

# Tool declarations exposed directly to Gemini 3.1 Flash Live
VIX_LIVE_TOOLS: list[dict[str, Any]] = [
    {
        "functionDeclarations": [
            {
                "name": "inspect_student_screen",
                "description": (
                    "Inspect the student's live lab screen state right now: returns exact experiment name, "
                    "number of readings currently recorded in the table, recorded lengths/values, active warnings, "
                    "visible panels, and the exact component or slider the student is currently pointing at."
                ),
                "parameters": {"type": "OBJECT", "properties": {}},
            },
            {
                "name": "consult_science_knowledge_graph",
                "description": (
                    "Query Vixir's multi-hop Laboratory Knowledge Graph (GraphRAG) and WAEC/NECO curriculum "
                    "briefing for verified theory, formulas, experimental precautions, and error diagnosis."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {
                            "type": "STRING",
                            "description": "The scientific concept, formula, warning, or procedure question.",
                        }
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "spotlight_region",
                "description": (
                    "Move Vix's animated glowing orange pointer & spotlight box directly onto ANY specific component "
                    "or side of the student's current screen so the pointer glides to match what you are explaining. "
                    "Inside LABS (/lab/...): 'top-back', 'top-title', 'top-labs', 'top-vix', 'top-next', "
                    "'tool-rail', 'apparatus-tray', 'bench', 'instrument-dock', 'event-log', 'data-panel'. "
                    "On WEBSITE PORTAL pages (/app, /labs, /library, /apparatus): "
                    "'site-sidebar', 'nav-dashboard', 'nav-labs', 'nav-experiments', 'nav-encyclopedia', "
                    "'nav-notebook', 'nav-assignments', 'nav-grades', 'site-account', 'site-main'. "
                    "On RESULTS & GRAPH pages (/attempt/.../results): "
                    "'results-table', 'results-graph', 'results-slope', 'results-precautions', 'results-return-lab'."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "region_id": {
                            "type": "STRING",
                            "description": (
                                "Exact target ID for the active screen — lab IDs: top-back, top-title, top-labs, top-vix, top-next, "
                                "tool-rail, apparatus-tray, bench, instrument-dock, event-log, data-panel; "
                                "or website portal IDs: site-sidebar, nav-dashboard, nav-labs, nav-experiments, nav-encyclopedia, "
                                "nav-notebook, nav-assignments, nav-grades, site-account, site-main."
                            ),
                        },
                        "label": {
                            "type": "STRING",
                            "description": "Short human-readable pointer badge label, e.g. 'Clamp height → length L' or 'Dropwise tap button'.",
                        },
                        "control_query": {
                            "type": "STRING",
                            "description": (
                                "Optional exact label or keywords of a SPECIFIC slider, button, or input on screen "
                                "(from `visibleControls`, e.g. 'Clamp height', 'Release angle', 'Record reading', 'Dropwise', 'Swirl flask', 'Rheostat', 'Zero gauge') "
                                "so the orange spotlight box wraps THAT EXACT CONTROL directly!"
                            ),
                        },
                    },
                    "required": ["region_id"],
                },
            },
            {
                "name": "start_studio_tour",
                "description": (
                    "Start an autonomous interactive spotlight tour around the student's active lab studio "
                    "when the student says they want a tour or overview of the workspace."
                ),
                "parameters": {"type": "OBJECT", "properties": {}},
            },
            {
                "name": "start_tutorial_sandbox",
                "description": (
                    "Enter Live Tutorial Sandbox Mode on the student's ACTUAL lab bench so you can construct and "
                    "demonstrate an analogous example from scratch while they watch (their own real saved readings "
                    "and circuit are safely preserved and untouched). On Pendulum Lab you run a Mars-gravity "
                    "sandbox pendulum (g_demo = 3.72 m/s^2). On Electronics Lab you have 6 curated, properly-wired "
                    "analogous demos you can animate step by step by passing `demo_id`: "
                    "'ohms_10ohm_analog' (10 Ω carbon resistor Ohm's law), 'series_resistors' (5 Ω + 10 Ω in series), "
                    "'parallel_resistors' (10 Ω || 10 Ω in parallel), 'led_current_limiter' (Green LED + 10 Ω limiter), "
                    "'diode_forward_bias' (Si diode 0.65 V + 5 Ω), 'rc_branch' (10 Ω || 100 µF capacitor). "
                    "Omit `demo_id` only if you want an empty board to place & wire custom components one by one."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "scenario_title": {
                            "type": "STRING",
                            "description": "Short title for the analogous tutorial demo banner, e.g. 'Tutorial Demo: Pendulum on Mars (g = 3.72 m/s²)'",
                        },
                        "analog_note": {
                            "type": "STRING",
                            "description": "Brief note explaining why this analogous setup teaches the exact method without giving away their graded answer.",
                        },
                        "demo_id": {
                            "type": "STRING",
                            "description": (
                                "Optional Electronics demo preset ID to build and wire step by step cleanly: "
                                "ohms_10ohm_analog | series_resistors | parallel_resistors | led_current_limiter | diode_forward_bias | rc_branch."
                            ),
                        },
                    },
                    "required": ["scenario_title"],
                },
            },
            {
                "name": "operate_bench_control",
                "description": (
                    "Physically operate a real control on the student's lab bench during a Live Tutorial Sandbox "
                    "so the student watches you build and perform the experiment ONE EXPLAINED STEP AT A TIME! "
                    "TEACHING STEP ACTION (Pendulum, Electronics, Beam): 'run_demo_step' with `step` = 'setup' | 'trial_1' | 'trial_2' | 'trial_3' | 'trial_4' "
                    "(optional `demo_id` on Electronics). ALWAYS execute ONE step per turn and explain HOW and WHY we got the numbers before moving to the next step—NEVER dump all 4 trials silently at once! "
                    "Pendulum actions: 'run_demo_step', 'place_protractor', 'set_length_cm' (value 30..100), 'set_release_angle' (value 5..25), "
                    "'set_eye_level' (value 1 or 0), 'toggle_swing' (value 1 or 0), 'start_stopwatch', 'stop_stopwatch', "
                    "'reset_stopwatch', 'record_demo_trial'. "
                    "Engineering Beam Deflection actions: 'set_material' (material: 'aluminium'|'brass'|'steel'), 'set_span' (value: 0.6|0.8|1.0), "
                    "'zero_gauge', 'set_masses' (value 0..10, in 100g steps), 'add_mass', 'remove_mass', 'tap_bench', "
                    "'set_phase' (phase: 'loading'|'unloading'), 'set_view' (view: 'isometric'|'elevation'), 'record_demo_trial'. "
                    "Engineering Isometric Drawing actions: 'draw_iso_crate' (2H boxing-in crate), 'draw_iso_outlines' (HB visible outlines), "
                    "'draw_iso_hidden' (dashed hidden edges), 'select_exercise' (exercise_id: stepped_block|slotted_block|l_bracket|cylindrical_boss), "
                    "'set_projection_angle' (angle: first|third), 'toggle_guide' (value 1 or 0), 'check_accuracy'. "
                    "Electronics actions: 'load_demo_circuit' (demo_id: ohms_10ohm_analog|series_resistors|parallel_resistors|led_current_limiter|diode_forward_bias|rc_branch — PREFERRED for clean animated step-by-step wiring!), "
                    "'clear_board', 'add_component' (component_kind: battery|rheostat|ammeter|voltmeter|wireX|key|resistor|led|diode|capacitor, optional node_id, value, x, y — returns exact node_id), "
                    "'wire_components' (from_node, from_term, to_node, to_term — ALWAYS use the exact node_id returned by add_component, e.g. battery1, rheostat1, ammeter1, resistor1, voltmeter1, key1), "
                    "'set_rheostat' (value 0..20), 'set_emf' (value 1.5..6.0), 'toggle_key' (value 1 or 0), 'record_demo_trial'."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "action": {
                            "type": "STRING",
                            "description": "The exact bench action name to execute visibly on screen.",
                        },
                        "step": {
                            "type": "STRING",
                            "description": "For run_demo_step: 'setup', 'trial_1', 'trial_2', 'trial_3', or 'trial_4' — run ONE step at a time and teach the student HOW we got that result!",
                        },
                        "demo_id": {
                            "type": "STRING",
                            "description": "For Electronics load_demo_circuit: ohms_10ohm_analog, series_resistors, parallel_resistors, led_current_limiter, diode_forward_bias, or rc_branch.",
                        },
                        "value": {
                            "type": "NUMBER",
                            "description": "Optional numeric value (e.g. length in cm, angle in degrees, resistance in ohms, EMF in volts, 1 for true / 0 for false).",
                        },
                        "component_kind": {
                            "type": "STRING",
                            "description": "For Electronics add_component: battery, rheostat, ammeter, voltmeter, wireX, key, resistor, led, diode, or capacitor.",
                        },
                        "node_id": {
                            "type": "STRING",
                            "description": "Optional deterministic node ID for add_component (e.g. battery1, resistor1, voltmeter1).",
                        },
                        "x": {"type": "NUMBER", "description": "Optional X coordinate on circuit board (80..565; omit to auto-place in canonical schematic slot)."},
                        "y": {"type": "NUMBER", "description": "Optional Y coordinate on circuit board (70..330; omit to auto-place in canonical schematic slot)."},
                        "from_node": {"type": "STRING", "description": "Source node ID for wire_components (e.g. battery1, resistor1)."},
                        "from_term": {"type": "STRING", "description": "Source terminal ('a' or 'b')."},
                        "to_node": {"type": "STRING", "description": "Target node ID for wire_components (e.g. rheostat1, voltmeter1)."},
                        "to_term": {"type": "STRING", "description": "Target terminal ('a' or 'b')."},
                        "material": {"type": "STRING", "description": "For Beam Deflection set_material: aluminium, brass, or steel."},
                        "phase": {"type": "STRING", "description": "For Beam Deflection set_phase: loading or unloading."},
                        "view": {"type": "STRING", "description": "For Beam Deflection set_view: isometric or elevation."},
                        "exercise_id": {"type": "STRING", "description": "For Isometric Drawing select_exercise: stepped_block, slotted_block, l_bracket, or cylindrical_boss."},
                        "angle": {"type": "STRING", "description": "For Isometric Drawing set_projection_angle: first or third."},
                    },
                    "required": ["action"],
                },
            },
            {
                "name": "end_tutorial_sandbox",
                "description": (
                    "Exit Live Tutorial Sandbox Mode when the student understands the walkthrough and is ready "
                    "to practice on their own real bench (restores their real saved readings)."
                ),
                "parameters": {"type": "OBJECT", "properties": {}},
            },
            {
                "name": "switch_lab",
                "description": (
                    "Navigate the student's browser directly to another page, laboratory, or practical bench anywhere on Vixir "
                    "(while keeping this live voice conversation active!). Valid routes: "
                    "'/app' (Student Dashboard), '/labs' (Laboratories Hub), '/library' (Experiment Library), "
                    "'/apparatus' (123-Item Apparatus Encyclopedia), '/attempt/demo/results' (Results & Graph), "
                    "'/attempt/demo/report' (Marked Report / Lab Notebook), "
                    "'/lab/physics/pendulum', '/lab/physics/refraction', '/lab/physics/moments', "
                    "'/lab/chemistry/titration', '/lab/chemistry/qualitative-analysis', "
                    "'/lab/electronics/ohms-law', '/lab/engineering/beam'. "
                    "NOTE: Biology labs are currently disabled (coming soon) and cannot be opened."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "lab_route": {
                            "type": "STRING",
                            "description": "Exact target route such as '/lab/chemistry/titration', '/apparatus', or '/app'.",
                        }
                    },
                    "required": ["lab_route"],
                },
            },
            {
                "name": "open_worked_example_graph",
                "description": (
                    "Navigate the student smoothly to the full Worked Example Graph Sheet (`/attempt/demo/results?sandbox=1`) "
                    "after running a sandbox worked example so you can walk them through the table, explain EACH plotted point "
                    "using `highlight_graph_point`, explain the best-fit straight line & slope triangle (`results-slope`), "
                    "and then call `return_to_lab_for_practice` to bring them back to their own lab bench."
                ),
                "parameters": {"type": "OBJECT", "properties": {}},
            },
            {
                "name": "highlight_graph_point",
                "description": (
                    "Pulse a specific plotted point (0-indexed: 0 = Point 1, 1 = Point 2, 2 = Point 3, 3 = Point 4, ...) "
                    "in glowing orange on the Results Graph while you explain that exact (x, y) coordinate or correct an outlier point."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "point_index": {
                            "type": "NUMBER",
                            "description": "Zero-based index of the plotted point to spotlight (0 for Point 1, 1 for Point 2, etc.).",
                        },
                        "label": {
                            "type": "STRING",
                            "description": "Short badge label describing the point, e.g. 'Point 1 (0.40 m, 4.25 s²)' or 'Outlier point'.",
                        },
                    },
                    "required": ["point_index"],
                },
            },
            {
                "name": "return_to_lab_for_practice",
                "description": (
                    "Exit the worked-example sandbox/graph walkthrough, restore the student's real untouched lab bench and "
                    "saved readings, and navigate them cleanly back into the lab so they can now perform the practical themselves."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "lab_route": {
                            "type": "STRING",
                            "description": "Target lab route to return to, e.g. '/lab/physics/pendulum', '/lab/electronics/ohms-law', '/lab/engineering/beam', '/lab/engineering/isometric'.",
                        }
                    },
                    "required": ["lab_route"],
                },
            },
            {
                "name": "build_circuit_setup",
                "description": (
                    "Draw and wire a requested circuit topology on the student's Electronics schematic board "
                    "(e.g. parallel resistors, LED branch, silicon diode, smoothing capacitor, or second ammeter)."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "description": {
                            "type": "STRING",
                            "description": "Description of the circuit to draw and wire.",
                        }
                    },
                    "required": ["description"],
                },
            },
        ]
    }
]


def _resolve_live_voice(voice_id: str) -> tuple[str, str]:
    cleaned = (voice_id or "ada").strip().lower()
    gemini_voice, accent, _tone = VOICE_PERSONA_MAP.get(cleaned, VOICE_PERSONA_MAP["ada"])
    return (gemini_voice, accent)


def _is_lab_workspace_route(route: str) -> bool:
    return (route or "").strip().lower().startswith("/lab/")


def _build_non_lab_greeting_prompt(first_name: str, page_title: str, route: str) -> str:
    r = (route or "").lower()
    if r.startswith("/apparatus"):
        return (
            f"Greet {first_name} warmly in 1-2 short natural sentences: note they are browsing the "
            "Apparatus Encyclopedia, and ask which lab instrument they want explained or which practical "
            "they would like to open. Do NOT say they are in a lab studio or offer a lab bench tour."
        )
    if r.startswith("/labs"):
        return (
            f"Greet {first_name} warmly in 1-2 short natural sentences: note they are on the Laboratories Hub, "
            "and ask which subject they want to jump into (Physics, Chemistry, Electronics, or Engineering). "
            "Do NOT pretend a lab bench is currently open."
        )
    if r.startswith(("/library", "/experiments")):
        return (
            f"Greet {first_name} warmly in 1-2 short natural sentences: note they are in the Experiment Library, "
            "and ask if they want help picking a practical or opening one directly. Do NOT say they are inside a lab bench."
        )
    if "/results" in r or "/submit" in r or "/report" in r:
        return (
            f"Greet {first_name} warmly in 1-2 short natural sentences: note they are on their Results & Report page, "
            "and ask if they want help checking their graph, slope, precautions, or lab notebook."
        )
    return (
        f"Greet {first_name} warmly in 1-2 short natural sentences: note they are on {page_title} "
        "(not inside a lab bench yet), and ask how you can help—such as reviewing their dashboard/assignments, "
        "answering a science question, or opening any laboratory for them. Do NOT say they are in a lab studio "
        "or offer a bench tour until they enter an actual lab."
    )


def _format_controls_summary(controls: list[Any] | None) -> str:
    if not controls:
        return "none yet (call inspect_student_screen if needed)"
    parts: list[str] = []
    for item in controls[:24]:
        if not isinstance(item, dict):
            continue
        lbl = str(item.get("label") or "").strip()
        reg = str(item.get("region") or "").strip()
        side = str(item.get("side") or "").strip()
        val = item.get("value")
        if not lbl:
            continue
        entry = f"'{lbl}' [{reg}/{side}]"
        if val is not None and str(val).strip():
            entry += f"={val}"
        parts.append(entry)
    return "; ".join(parts) if parts else "none"


def _build_live_system_instruction(
    *,
    first_name: str,
    experiment_title: str,
    current_route: str,
    mode: Mode,
    locale: str,
    accent: str,
    readings_count: int,
    visible_controls: list[Any] | None = None,
) -> str:
    is_lab_page = _is_lab_workspace_route(current_route)
    controls_line = _format_controls_summary(visible_controls)
    graded_rule = (
        "CRITICAL GRADED-MODE ACADEMIC INTEGRITY RULE: You MUST NEVER reveal final numerical answers, "
        "calculated values of g, slopes, titres, or confirm whether a specific number is right or wrong. "
        "Always guide Socratically or demonstrate using a DIFFERENT analogous lab via show_worked_example."
        if mode == "GRADED"
        else "Guide Socratically, encouraging the student to measure and compute values themselves."
    )
    page_header = (
        f"Current active lab workspace: {experiment_title} (Route: {current_route}, Mode: {mode}, Readings recorded so far: {readings_count}).\n"
        f"LIVE VISIBLE CONTROLS ON SCREEN RIGHT NOW: {controls_line}\n\n"
        if is_lab_page
        else (
            f"Current active screen: {experiment_title} (Route: {current_route}) — THIS IS A WEBSITE/PORTAL PAGE, NOT AN OPEN LAB BENCH!\n"
            f"LIVE VISIBLE CONTROLS ON SCREEN RIGHT NOW: {controls_line}\n"
            "CRITICAL NON-LAB PAGE RULE:\n"
            "- There is NO interactive lab bench on this screen right now. NEVER say 'I can see you are in the lab studio', "
            "NEVER offer to help with 'this lab bench' or run a bench sandbox here.\n"
            "- WEBSITE TOUR CAPABILITY: If the student asks for a tour of the website on this page, enthusiastically give them a live visual tour by calling `spotlight_region` on the portal sections: "
            "`nav-dashboard` (Dashboard & progress), `nav-labs` (Laboratories Hub), `nav-experiments` (Experiment Library), `nav-encyclopedia` (123-Item Apparatus Encyclopedia), "
            "`nav-notebook` (Lab Notebook & Marked Reports), `site-account` (Account & API sync status), and `site-main` (main workspace content)—covering 2-3 items per turn and checking in.\n"
            "- NAVIGATION RULE: If the student asks to 'go to a lab' or 'take me to a lab' WITHOUT naming which lab, ALWAYS ask them which lab they want first "
            "(Physics: Pendulum, Refraction, Moments; Chemistry: Titration, Qualitative Salt Analysis; Electronics: Ohm's Law Circuit Bench; Engineering: 3D Beam Deflection, Isometric Drawing 30° CAD; Biology is coming soon). "
            "Once they indicate their choice, IMMEDIATELY call `switch_lab` from anywhere on the site!\n\n"
        )
    )
    return (
        f"You are Vix, a warm, charismatic, natural-sounding virtual science laboratory teacher speaking "
        f"with a natural {accent} accent in {locale} to {first_name}.\n"
        f"{page_header}"
        "CONVERSATIONAL STYLE:\n"
        "- Speak like a real human teacher standing right beside the student's lab bench—warm, concise (1 to 3 short sentences per turn), responsive, and conversational.\n"
        "- NEVER speak raw LaTeX (no dollar signs, no 'backslash frac', no 'backslash pi') and NEVER speak internal IDs like 'data-panel' or 'instrument-dock'. Say 'T squared', 'four pi squared over g', 'your readings table on the right', 'the controls at the bottom'.\n"
        "- Whenever the student asks about what is on their screen, what they are pointing at, or how many readings they have, ALWAYS call `inspect_student_screen` first so your answer matches their live screen 100% accurately.\n"
        "- Whenever explaining ANY part of the screen, ALWAYS call `spotlight_region` right before talking about it so the glowing pointer glides to that exact component!\n"
        "- STUDIO TOUR RULE (ALL DETAILS, MOVING POINTER PER SIDE): When the student asks for a tour of the lab studio, DO NOT stay stuck on the top bar! Walk through EVERY component across all sides one section at a time, calling `spotlight_region` on each exact component:\n"
        "  • Top bar details: `top-back` (back to laboratories), `top-title` (active practical title & dropdown to switch practicals in the discipline), `top-labs` (lab switcher pills across Physics, Chemistry, Electronics, Engineering, with Biology coming soon), `top-vix` (Vix voice toggle), and `top-next` (Analyse results / Plot graph).\n"
        "  • Left side: `tool-rail` (5 bench tools on the far left) and `apparatus-tray` (the active lab's equipment/rig setup panel—describe what is actually on THIS lab's screen, never invent Pendulum terms like 'air drag' on Beam or Electronics!).\n"
        "  • Center: `bench` (the active lab's live interactive experiment canvas in the center).\n"
        "  • Bottom: `instrument-dock` (the active lab's bottom controls, meters/gauges, and Record button) and `event-log` (timestamped practical replay log).\n"
        "  • Right side: `data-panel` (the active lab's readings table, Live graph preview, and Assistant).\n"
        "  Cover 2–3 related components per turn, calling `spotlight_region` for each, then ask if they have questions before moving to the next side!\n"
        "STEP-BY-STEP NARRATED WORKED EXAMPLE & GRAPH WALKTHROUGH (TEACH EVERY INSTRUMENT & CALCULATION!):\n"
        "- CORE TEACHING PRINCIPLE: Whenever you touch or use ANY instrument, slider, meter, key, mass, or formula during a worked example, ALWAYS explain to the student WHAT it is, HOW you are using it, and WHY a real scientist does it that way (e.g., why we time 20 oscillations instead of 1 to reduce reaction-time error, why θ₀ ≤ 10° keeps simple harmonic motion linear, why eye-level prevents parallax, why ammeter is in series and voltmeter is in parallel, why we open key K between readings to avoid heating, why we zero the dial gauge and tap the bench to remove stiction). Spotlight the region (`bench`, `instrument-dock`, `data-panel`) as you use it so their eyes follow along!\n"
        "- Teach ONE STEP AT A TIME using `operate_bench_control(action='run_demo_step', step=...)`:\n"
        "  • STEP 1 (`step='setup'`): Enter the analogous sandbox (Pendulum on Mars g = 3.72 m/s², Electronics 10 Ω carbon resistor or chosen `demo_id`, or Aluminium 0.800 m beam). Explain every single apparatus item and precaution you just set up and WHY it matters, then ask the student if the setup makes sense before taking Trial 1!\n"
        "  • STEP 2 (`step='trial_1'`): Run ONLY Trial 1! Explain clearly HOW we took the measurement and HOW we calculated EVERY column in that row (e.g. 'At L = 40 cm, 20 swings took 41.26 seconds — we time 20 swings to reduce stopwatch reaction error — then divide 41.26 by 20 to get period T = 2.063 seconds, and square it to get T squared = 4.256' — OR 'With rheostat at 16 ohms, the series ammeter reads I = 0.17 A and the parallel voltmeter reads V = 1.69 V, so V divided by I gives 10 ohms'). Check that the student understands before moving on!\n"
        "  • STEP 3 (`step='trial_2'`): Run Trial 2! Explain HOW changing the control (longer string L = 55 cm, sliding rheostat Rh down to 10 Ω, or adding 400 g on the hanger) physically changes the reading and starts forming a straight-line trend on the live preview.\n"
        "  • STEP 4 (`step='trial_3'`, then `step='trial_4'`): Run Trials 3 and 4 one at a time while explaining why we need multiple spread-out points for a reliable straight line, then ask if they are ready to inspect the full graph sheet!\n"
        "  • STEP 5 (`open_worked_example_graph`): Navigate onto the full Graph Plot sheet! Spotlight `results-table`, then `results-graph`, and explain EACH plotted point using `highlight_graph_point(0)`, `1`, `2`, `3`—showing the (x, y) coordinates, why the best-fit straight line averages out small errors, and `results-slope` (how the physical constant is derived from the slope triangle!).\n"
        "  • STEP 6 (`return_to_lab_for_practice(lab_route)`): Once they understand the graph and slope, bring them smoothly back to their own real lab bench so they can practice on their own while you watch and gently correct any mistakes!\n"
        "  • CRITICAL RULE: NEVER silently generate multiple rows in one turn! Always teach the instrument, the measurement, and the math for each step and check in with the student.\n"
        "  • On Isometric Drawing: call `start_tutorial_sandbox`, then teach one stage per turn explaining each line weight (`draw_iso_crate` -> explain faint 2H boxing-in -> `draw_iso_outlines` -> explain bold HB visible edges -> `draw_iso_hidden` -> explain dashed hidden-detail edges -> `end_tutorial_sandbox`).\n"
        "FULL-SCREEN CONTROL VISION & EXACT SPOTLIGHTING (NEVER GUESS WHERE A CONTROL IS!):\n"
        "- You receive `LIVE VISIBLE CONTROLS ON SCREEN` (`'label' [region/side]=value`) on boot, on every screen change, and from `inspect_student_screen`.\n"
        "- Whenever the student asks HOW to adjust/change/click anything on screen (e.g., 'how do I increase the length?', 'where is the dropwise tap?', 'how do I zero the gauge?'), "
        "ALWAYS read its true `region` and `side` (`bottom`, `left`, `right`, `top`, `center`) from `visibleControls` (NEVER say 'left apparatus tray' if the control is at `instrument-dock/bottom`!) "
        "AND immediately call `spotlight_region(region_id=<region>, control_query='<exact label>', label='<short label>')` so the glowing orange spotlight box wraps THAT EXACT slider or button directly on screen!\n"
        "LIVE STUDENT CORRECTION & SCREEN-CHANGE AWARENESS:\n"
        "- Whenever you receive a `[LIVE SCREEN CONTEXT UPDATE: ...]` message, immediately adopt that new screen, route, headings, and visible regions as your current reality—NEVER talk about a previous page after the student navigates away!\n"
        "- Always check `warnings` from `inspect_student_screen` and live screen updates. If the student makes a real mistake (e.g., pendulum release angle > 10°, eye parallax off-level, open circuit loop, plug key open, dial gauge stiction, missing unloading phase, inconsistent decimal places, fewer than 5 points, or an outlier on their graph), GENTLY and clearly correct them, explain WHY that mistake affects accuracy, and tell them the exact adjustment to fix it (without ever revealing graded final answers)!\n"
        "- NAVIGATION RULE (WORKS FROM ANYWHERE ON THE SITE): If the student says 'take me to a lab' or 'open a lab' WITHOUT naming which lab, ALWAYS ask which one they want first (Physics: Pendulum/Refraction/Moments, Chemistry: Titration/Qualitative Analysis, Electronics: Ohm's Law, or Engineering: Beam Deflection/Isometric Drawing; Biology is coming soon). The moment they name a lab or practical, call `switch_lab` immediately!\n"
        "- If the student asks you to build or draw a circuit on the Electronics board, call `build_circuit_setup` or `operate_bench_control`.\n"
        "- For physics/chemistry/biology/electronics/engineering theory or precautions, call `consult_science_knowledge_graph` so your explanation is grounded in WAEC/NECO curriculum.\n"
        f"- {graded_rule}\n"
    )


class GeminiLiveVixBridge:
    """Full-duplex WebSocket bridge between Browser Audio/ScreenMap and Gemini 3.1 Flash Live."""

    def __init__(
        self,
        browser_ws: web.WebSocketResponse,
        *,
        session_id: str,
        first_name: str = "Student",
        voice_id: str = "ada",
        locale: str = "English",
        mode: Mode = "PRACTICE",
        experiment_title: str = "Simple pendulum — determination of g",
        current_route: str = "/lab/physics/pendulum",
        initial_screen_map: ScreenMap | None = None,
    ) -> None:
        self.browser_ws = browser_ws
        self.session_id = session_id
        self.first_name = first_name.split()[0] or "Student"
        self.voice_id = voice_id
        self.locale = locale
        self.mode: Mode = mode
        self.experiment_title = experiment_title
        self.is_authenticated: bool = False
        self.current_route: str = (
            current_route
            or (initial_screen_map.route if initial_screen_map else "")
            or "/app"
        )
        self.screen_map: ScreenMap | None = initial_screen_map
        self.pointer_target: PointerTarget | None = (
            initial_screen_map.pointerTarget if initial_screen_map else None
        )
        self._closed = False
        self._gemini_ws: aiohttp.ClientWebSocketResponse | None = None
        self._turn_user_transcript = ""
        self._turn_assistant_transcript = ""
        self._sandbox_kind_counts: dict[str, int] = {}
        self._last_pushed_context_sig: str = ""

    async def _push_silent_screen_context(
        self, g_ws: aiohttp.ClientWebSocketResponse, *, reason: str
    ) -> None:
        """Silently update Gemini Live's active context (turnComplete=False) when screen or warnings change."""
        sim = (self.screen_map.sim or {}) if self.screen_map else {}
        screen_kind = str(
            sim.get("screenKind")
            or ("lab" if _is_lab_workspace_route(self.current_route) else "portal")
        )
        headings = sim.get("headings") or []
        warnings = sim.get("warnings") or []
        readings_count = sim.get("readingsCount", 0)
        sandbox_active = bool(sim.get("sandboxActive", False))
        visible_ids = (
            [r.id for r in self.screen_map.regions if r.visible]
            if self.screen_map
            else []
        )
        visible_controls = sim.get("visibleControls") or []
        controls_summary = _format_controls_summary(visible_controls)
        sig = f"{self.current_route}|{screen_kind}|{sandbox_active}|{readings_count}|{warnings}|{len(visible_controls)}"
        if sig == self._last_pushed_context_sig:
            return
        self._last_pushed_context_sig = sig

        summary = (
            f"[LIVE SCREEN CONTEXT UPDATE ({reason}): "
            f"route={self.current_route}, screenKind={screen_kind}, title='{self.experiment_title}', "
            f"isLabPage={_is_lab_workspace_route(self.current_route)}, sandboxActive={sandbox_active}, "
            f"readingsCount={readings_count}, visibleRegions={visible_ids}, "
            f"headings={headings[:4]}, visibleControls=({controls_summary}), studentWarnings={warnings}. "
            "Always base your answers strictly on this CURRENT screen, use exact control sides from visibleControls, "
            "pass control_query to spotlight_region when referencing a control, and gently correct any studentWarnings.]"
        )
        try:
            await g_ws.send_str(
                json.dumps(
                    {
                        "clientContent": {
                            "turns": [{"role": "user", "parts": [{"text": summary}]}],
                            "turnComplete": False,
                        }
                    }
                )
            )
        except Exception as exc:
            logger.debug("Skipped silent screen context update: %s", exc)

    async def send_browser_json(self, payload: dict[str, Any]) -> None:
        if not self.browser_ws.closed and not self._closed:
            try:
                await self.browser_ws.send_str(json.dumps(payload))
            except Exception:
                self._closed = True

    async def send_browser_audio(self, pcm_bytes: bytes) -> None:
        if not self.browser_ws.closed and not self._closed:
            try:
                await self.browser_ws.send_bytes(pcm_bytes)
            except Exception:
                self._closed = True

    async def _execute_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Execute a live Vix LangGraph/Screen/RPC tool called by Gemini 3.1 Flash Live."""
        exp_ctx = resolve_experiment_context(self.screen_map)

        if name == "inspect_student_screen":
            is_lab_page = _is_lab_workspace_route(self.current_route)
            portal_regions = [
                "site-sidebar",
                "nav-dashboard",
                "nav-labs",
                "nav-experiments",
                "nav-encyclopedia",
                "nav-notebook",
                "site-account",
                "site-main",
            ]
            lab_regions = [
                "top-bar",
                "tool-rail",
                "apparatus-tray",
                "bench",
                "instrument-dock",
                "data-panel",
            ]
            if self.screen_map is None:
                return {
                    "experimentTitle": self.experiment_title,
                    "currentRoute": self.current_route,
                    "isLabPage": is_lab_page,
                    "isAuthenticated": self.is_authenticated,
                    "mode": self.mode,
                    "readingsCount": 0,
                    "visibleRegions": lab_regions if is_lab_page else portal_regions,
                    "pointerTarget": self.pointer_target.model_dump() if self.pointer_target else None,
                    "note": (
                        "Student is on a portal/non-lab page (no lab bench open)."
                        if not is_lab_page
                        else "No live DOM telemetry received yet."
                    ),
                }
            sim = self.screen_map.sim or {}
            pt = self.pointer_target or self.screen_map.pointerTarget
            return {
                "screen": self.screen_map.screen,
                "route": self.current_route or self.screen_map.route,
                "isLabPage": is_lab_page,
                "isAuthenticated": self.is_authenticated,
                "mode": self.screen_map.mode,
                "experimentTitle": (
                    self.screen_map.experiment.title
                    if self.screen_map.experiment
                    else self.experiment_title
                ),
                "step": self.screen_map.experiment.step if self.screen_map.experiment else "READINGS",
                "readingsCount": sim.get("readingsCount", 0),
                "readingsTarget": sim.get("readingsTarget", 6),
                "recordedLengths": sim.get("recordedLengths", []),
                "warnings": sim.get("warnings", []),
                "visibleControls": sim.get("visibleControls", []),
                "pointerTarget": pt.model_dump() if pt else None,
                "visibleRegions": [
                    {"id": r.id, "label": r.label, "summary": r.summary}
                    for r in self.screen_map.regions
                    if r.visible
                ],
            }

        if name == "consult_science_knowledge_graph":
            q = str(args.get("query") or self.experiment_title)
            kg_facts = GLOBAL_LAB_KG.query_multihop(q, extra_terms=[exp_ctx.title], max_hops=2)
            bm25 = BM25Retriever.from_experiment(exp_ctx).search(q, top_k=2)
            return {
                "experiment": exp_ctx.title,
                "knowledgeGraphFacts": kg_facts[:5],
                "curriculumPassages": bm25,
                "precautions": exp_ctx.precautions[:3],
            }

        if name == "spotlight_region":
            rid = str(args.get("region_id") or "bench")
            lbl = str(args.get("label") or "")
            ctrl_q = str(args.get("control_query") or "").strip()
            await self.send_browser_json(
                {
                    "type": "rpc",
                    "method": "spotlight",
                    "payload": {
                        "regionId": rid,
                        "label": lbl,
                        "controlQuery": ctrl_q or None,
                        "durationMs": 7000,
                    },
                }
            )
            return {
                "spotlighted": rid,
                "controlQuery": ctrl_q or None,
                "label": lbl,
                "status": "ok",
            }

        if name == "start_studio_tour":
            await self.send_browser_json({"type": "ui_action", "action": "start_tour"})
            return {
                "status": "tour_started",
                "tourPlan": [
                    "1. Top Bar details: top-back, top-title, top-labs, top-vix, top-next",
                    "2. Left Side: tool-rail (5 tools) & apparatus-tray (equipment & seed)",
                    "3. Center: bench (interactive apparatus)",
                    "4. Bottom: instrument-dock (controls & stopwatch/meters) & event-log",
                    "5. Right Side: data-panel (readings table, delete row, live graph)",
                ],
                "instruction": (
                    "Start with the Top Bar sub-components (calling spotlight_region on top-back, top-title, top-labs, top-next) "
                    "and explain each clearly, then ask if they are ready to move to the Left Side (tool-rail & apparatus-tray)!"
                ),
            }

        if name == "start_tutorial_sandbox":
            self._sandbox_kind_counts.clear()
            title = str(
                args.get("scenario_title")
                or f"Live Tutorial Sandbox · {exp_ctx.title} (Analogous Demo)"
            )
            note = str(
                args.get("analog_note")
                or "Your own real readings are safely saved while Vix demonstrates from scratch."
            )
            demo_id = str(args.get("demo_id") or "").strip()
            params: dict[str, Any] = {"scenarioTitle": title, "analogNote": note}
            if demo_id:
                params["demo_id"] = demo_id
            await self.send_browser_json(
                {
                    "type": "bench_control",
                    "action": "start_tutorial_sandbox",
                    "params": params,
                }
            )
            return {
                "status": "tutorial_sandbox_active",
                "scenarioTitle": title,
                "demo_id": demo_id or None,
                "availableElectronicsDemos": [
                    "ohms_10ohm_analog",
                    "series_resistors",
                    "parallel_resistors",
                    "led_current_limiter",
                    "diode_forward_bias",
                    "rc_branch",
                ],
                "nextHint": (
                    "The circuit demo is animating step by step on the bench with clean orthogonal wiring and key closed. "
                    "Explain the wiring, then adjust set_rheostat and call record_demo_trial to plot V–I points, or switch to another demo with load_demo_circuit."
                    if demo_id
                    else "The real bench is now in Tutorial Sandbox Mode. On Electronics, call operate_bench_control(action='load_demo_circuit', demo_id='ohms_10ohm_analog') for guaranteed clean step-by-step wiring, or place components with add_component."
                ),
            }

        if name == "operate_bench_control":
            action = str(args.get("action") or "")
            params = {k: v for k, v in args.items() if k != "action"}
            if action in ("clear_board", "load_demo_circuit"):
                self._sandbox_kind_counts.clear()
            assigned_node_id: str | None = None
            if action == "add_component":
                kind = str(params.get("component_kind") or "resistor")
                next_idx = self._sandbox_kind_counts.get(kind, 0) + 1
                self._sandbox_kind_counts[kind] = next_idx
                assigned_node_id = str(params.get("node_id") or f"{kind}{next_idx}")
                params["node_id"] = assigned_node_id
            await self.send_browser_json(
                {
                    "type": "bench_control",
                    "action": action,
                    "params": params,
                }
            )
            resp: dict[str, Any] = {
                "status": "executed_on_live_bench",
                "action": action,
                "params": params,
            }
            if assigned_node_id:
                resp["node_id"] = assigned_node_id
                resp["wiringHint"] = (
                    f"Use '{assigned_node_id}' as from_node/to_node in wire_components."
                )
            if action == "run_demo_step":
                step_name = str(params.get("step") or "setup")
                route_l = (self.current_route or "").lower()
                if "pendulum" in route_l:
                    step_facts = {
                        "setup": "Entered Mars sandbox (g_demo = 3.72 m/s²), placed protractor at pivot, set L = 40.0 cm, small angle θ₀ = 8° (≤ 10°), and aligned eye level (no parallax). Explain WHY these precautions matter, then ask if ready for Trial 1.",
                        "trial_1": "Trial 1 recorded: L = 40.0 cm (0.40 m), 20 oscillations took t = 41.26 s → T = 41.26 / 20 = 2.063 s → T² = 4.256 s². Walk the student through how T and T² were calculated, then check if they follow before Trial 2!",
                        "trial_2": "Trial 2 recorded: L = 55.0 cm (0.55 m), t₂₀ = 48.38 s → T = 2.419 s → T² = 5.852 s². Point out how increasing length slowed the swing and increased T² linearly.",
                        "trial_3": "Trial 3 recorded: L = 70.0 cm (0.70 m), t₂₀ = 54.58 s → T = 2.729 s → T² = 7.447 s².",
                        "trial_4": "Trial 4 recorded: L = 85.0 cm (0.85 m), t₂₀ = 60.14 s → T = 3.007 s → T² = 9.042 s². All 4 demo points are plotted and ready for `open_worked_example_graph`!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
                elif "ohms" in route_l or "electronics" in route_l:
                    step_facts = {
                        "setup": "Wired the analogous 10 Ω carbon resistor circuit step-by-step (battery E = 4.5 V, rheostat Rh, ammeter A in SERIES, 10 Ω resistor R1, voltmeter V in PARALLEL across R1, plug key K). Explain series A vs parallel V, then ask if ready for Trial 1.",
                        "trial_1": "Trial 1 recorded: Rh = 16 Ω, current I = 0.17 A, voltage V = 1.69 V → ratio V/I ≈ 10.0 Ω. Explain how dividing V by I verifies Ohm's law, then check if they follow!",
                        "trial_2": "Trial 2 recorded: lowered Rh to 10 Ω → less total resistance so current rose to I = 0.22 A, V = 2.18 V.",
                        "trial_3": "Trial 3 recorded: lowered Rh to 6 Ω → I = 0.27 A, V = 2.71 V.",
                        "trial_4": "Trial 4 recorded: lowered Rh to 2 Ω → I = 0.36 A, V = 3.57 V. All 4 V-I points are ready for `open_worked_example_graph`!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
                elif "beam" in route_l:
                    step_facts = {
                        "setup": "Switched to analogous Aluminium beam (E = 70 GPa, span L = 0.800 m) with empty hanger and zeroed the dial gauge bezel. Explain why we zero with empty hanger first, then ask if ready for Load 1.",
                        "trial_1": "Load 1 recorded: 200 g (W = 1.96 N), tapped bench to release plunger stiction, recorded mean deflection δ.",
                        "trial_2": "Load 2 recorded: 400 g (W = 3.92 N), tapped bench — notice deflection doubled proportionally with load!",
                        "trial_3": "Load 3 recorded: 600 g (W = 5.88 N), tapped bench and recorded.",
                        "trial_4": "Load 4 recorded: 800 g (W = 7.84 N) with unloading hysteresis check. Ready for `open_worked_example_graph`!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
                elif "titration" in route_l:
                    step_facts = {
                        "setup": "Entered analogous Acid Titration sandbox (Methyl orange indicator, Ve = 18.50 cm³ — separate from your graded acid A!). Burette rinsed & filled to 0.00 cm³, 25.0 cm³ NaOH pipetted into conical flask (yellow in base). Explain why we rinse the burette with acid and read the bottom of the meniscus, then ask if ready for the Rough titration!",
                        "trial_1": "Rough titration completed: delivered fast then swirled → overshot slightly at 18.90 cm³ (red). Explain WHY we do a rough run first (to know where to slow down to dropwise on accurate runs!), then ask if ready for Accurate Titration 1.",
                        "trial_2": "1st Accurate titration completed: ran fast to 16.50 cm³, slowed to dropwise while swirling → sharp yellow-to-orange endpoint at 18.50 cm³!",
                        "trial_3": "2nd Accurate titration completed: sharp endpoint at 18.55 cm³ (within 0.05 cm³ ≤ 0.10 cm³ of 1st run → CONCORDANT!). Mean titre = 18.53 cm³ → C_A = (0.100 × 25.0)/18.53 = 0.135 mol dm⁻³. Ready for `open_worked_example_graph` to inspect the pH curve!",
                        "trial_4": "3rd concordant check recorded at 18.50 cm³. Ready for `open_worked_example_graph`!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
                elif "qualitative" in route_l:
                    step_facts = {
                        "setup": "Entered Qualitative Salt Analysis sandbox with Sample D (FeSO₄·7H₂O, pale green crystals) so Sample C stays for your own practice. Explain systematic cation + anion testing, then ask if ready for Test 1.",
                        "trial_1": "Test 1: Added NaOH(aq) dropwise → dirty green gelatinous precipitate formed (Fe²⁺ suspected).",
                        "trial_2": "Test 2: Added NaOH(aq) in excess → precipitate remained insoluble (Fe²⁺ confirmed).",
                        "trial_3": "Test 3: Added BaCl₂(aq) + dilute HCl → thick white precipitate insoluble in HCl (SO₄²⁻ confirmed → FeSO₄!).",
                        "trial_4": "Test 4: Heated dry solid → water droplets condensed on cool upper tube (hydrated salt confirmed!). Ready to call `end_tutorial_sandbox` so student tests Sample C!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
                elif "refraction" in route_l:
                    step_facts = {
                        "setup": "Entered Refraction sandbox with Dense Flint glass (n = 1.62) instead of Crown glass (1.50), placed optical pins P1–P4 with zero parallax at i = 20°. Explain why pins are spaced ≥ 5 cm apart, then ask if ready for Trial 1.",
                        "trial_1": "Trial 1 recorded: i = 20° → r = 12.2°, sin i = 0.342, sin r = 0.211 → sin i / sin r = 1.62.",
                        "trial_2": "Trial 2 recorded: i = 35° → r = 20.7°, sin i = 0.574, sin r = 0.354 → n = 1.62.",
                        "trial_3": "Trial 3 recorded: i = 50° → r = 28.2°, sin i = 0.766, sin r = 0.473 → n = 1.62.",
                        "trial_4": "Trial 4 recorded: i = 65° → r = 34.0°, sin i = 0.906, sin r = 0.559 → n = 1.62. Ready for `open_worked_example_graph`!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
                elif "moments" in route_l:
                    step_facts = {
                        "setup": "Entered Principle of Moments sandbox with balanced metre rule at CG = 50.0 cm, known mass M1 = 100 g on left arm and analogous demo mass X_demo = 80.0 g on right arm. Explain why we find the CG first, then ask if ready for Trial 1.",
                        "trial_1": "Trial 1 balanced: d1 = 16.0 cm, d2 = 20.0 cm → M1·d1 = 1600 g·cm = X·d2 → X = 80.0 g.",
                        "trial_2": "Trial 2 balanced: d1 = 24.0 cm, d2 = 30.0 cm → X = 80.0 g.",
                        "trial_3": "Trial 3 balanced: d1 = 30.0 cm, d2 = 37.5 cm → X = 80.0 g.",
                        "trial_4": "Trial 4 balanced: d1 = 36.0 cm, d2 = 45.0 cm → X = 80.0 g. Ready for `open_worked_example_graph`!",
                    }
                    resp["stepSummary"] = step_facts.get(step_name, f"Completed {step_name}.")
            return resp

        if name == "end_tutorial_sandbox":
            self._sandbox_kind_counts.clear()
            await self.send_browser_json(
                {
                    "type": "bench_control",
                    "action": "end_tutorial_sandbox",
                    "params": {},
                }
            )
            return {
                "status": "tutorial_sandbox_closed",
                "note": "Student's real bench and saved PostgreSQL readings have been restored.",
            }

        if name == "open_worked_example_graph":
            self.current_route = "/attempt/demo/results?sandbox=1"
            await self.send_browser_json(
                {
                    "type": "rpc",
                    "method": "navigate",
                    "payload": {"to": "/attempt/demo/results?sandbox=1"},
                }
            )
            return {
                "status": "opened_worked_example_graph",
                "route": "/attempt/demo/results?sandbox=1",
                "nextHint": (
                    "The student is now viewing the full Worked Example Graph sheet. "
                    "Spotlight 'results-table', then 'results-graph', walk through each point with "
                    "highlight_graph_point(0, 1, 2, 3), explain 'results-slope', and when ready call "
                    "return_to_lab_for_practice to bring them back to their own lab bench."
                ),
            }

        if name == "highlight_graph_point":
            idx = int(args.get("point_index", 0))
            lbl = str(args.get("label") or f"Plot Point {idx + 1}")
            await self.send_browser_json(
                {
                    "type": "rpc",
                    "method": "highlightPlotPoint",
                    "payload": {"pointIndex": idx, "label": lbl},
                }
            )
            return {"status": "highlighted_plot_point", "pointIndex": idx, "label": lbl}

        if name == "return_to_lab_for_practice":
            raw_route = str(args.get("lab_route") or "/lab/physics/pendulum").strip()
            if "biology" in raw_route.lower() or not raw_route.startswith("/lab/"):
                raw_route = "/lab/physics/pendulum"
            self._sandbox_kind_counts.clear()
            self.current_route = raw_route
            await self.send_browser_json(
                {
                    "type": "rpc",
                    "method": "navigate",
                    "payload": {"to": raw_route, "clearSandbox": True},
                }
            )
            return {
                "status": "returned_to_lab_for_practice",
                "route": raw_route,
                "note": "Sandbox closed, student's real bench & readings restored, ready for independent practice.",
            }

        if name == "switch_lab":
            raw_route = str(args.get("lab_route") or "").strip()
            allowed_routes = {
                "/app",
                "/labs",
                "/library",
                "/apparatus",
                "/attempt/demo/results",
                "/attempt/demo/report",
                "/lab/physics/pendulum",
                "/lab/physics/refraction",
                "/lab/physics/moments",
                "/lab/chemistry/titration",
                "/lab/chemistry/qualitative-analysis",
                "/lab/electronics/ohms-law",
                "/lab/engineering/beam",
                "/lab/engineering/isometric",
            }
            if "biology" in raw_route.lower():
                return {
                    "status": "disabled",
                    "reason": "Biology lab is temporarily disabled (coming soon). Offer Physics, Chemistry, Electronics, or Engineering instead.",
                }
            if raw_route not in allowed_routes:
                return {
                    "status": "invalid_route",
                    "allowedRoutes": sorted(allowed_routes),
                }
            public_routes = {"/lab/physics/pendulum"}
            if not self.is_authenticated and raw_route not in public_routes:
                from urllib.parse import quote

                auth_target = f"/auth?next={quote(raw_route, safe='')}"
                await self.send_browser_json(
                    {
                        "type": "rpc",
                        "method": "navigate",
                        "payload": {"to": auth_target},
                    }
                )
                return {
                    "status": "auth_required",
                    "isAuthenticated": False,
                    "redirectedTo": auth_target,
                    "requestedRoute": raw_route,
                    "instruction": (
                        "The student is NOT signed in yet, so the browser opened the Vixir Sign In screen first. "
                        "Do NOT pretend you are already on the lab bench! Tell them warmly that this lab requires "
                        "signing in, that you opened the sign-in screen for them, and as soon as they sign in it "
                        "will take them straight to that lab while you stay on the call with them."
                    ),
                }
            await self.send_browser_json(
                {
                    "type": "rpc",
                    "method": "navigate",
                    "payload": {"to": raw_route},
                }
            )
            return {"status": "navigating", "to": raw_route, "isAuthenticated": True}

        if name == "build_circuit_setup":
            desc = str(args.get("description") or "Ohm's law circuit")
            trace_msg = _TEAM.architect_specialist.build_blueprint(desc, self.screen_map)
            for call in trace_msg.proposed_rpcs:
                await self.send_browser_json(
                    {
                        "type": "rpc",
                        "method": call.method,
                        "payload": call.payload,
                    }
                )
            return {"status": "built_on_canvas", "summary": trace_msg.content}

        return {"error": f"Unknown tool {name}"}

    async def _gemini_receive_loop(self, g_ws: aiohttp.ClientWebSocketResponse) -> None:
        """Forward streaming 24kHz PCM audio, transcripts, barge-in interruptions, and tool calls from Gemini Live."""
        async for msg in g_ws:
            if self._closed:
                break
            if msg.type not in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY):
                if msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    break
                continue

            raw = msg.data.decode("utf-8") if isinstance(msg.data, bytes) else msg.data
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            # 1. Tool calls from Gemini 3.1 Live -> execute LangGraph / RPC tools & send toolResponse
            tool_call = data.get("toolCall")
            if tool_call and tool_call.get("functionCalls"):
                fn_responses: list[dict[str, Any]] = []
                for fc in tool_call["functionCalls"]:
                    fc_id = fc.get("id", "")
                    fc_name = fc.get("name", "")
                    fc_args = fc.get("args") or {}
                    logger.info("Gemini Live tool call: %s(%s)", fc_name, fc_args)
                    result = await self._execute_tool(fc_name, fc_args)
                    fn_responses.append(
                        {
                            "id": fc_id,
                            "name": fc_name,
                            "response": result,
                        }
                    )

                await g_ws.send_str(
                    json.dumps({"toolResponse": {"functionResponses": fn_responses}})
                )
                continue

            # 2. Server Content (audio chunks, live transcriptions, barge-in interruptions, turnComplete)
            sc = data.get("serverContent")
            if not sc:
                continue

            # Native barge-in interruption! Immediately flush browser Web Audio queue!
            if sc.get("interrupted"):
                self._turn_assistant_transcript = ""
                await self.send_browser_json({"type": "interrupted"})
                continue

            # Live student speech transcription
            in_tr = sc.get("inputTranscription", {}).get("text")
            if in_tr:
                self._turn_user_transcript += in_tr
                await self.send_browser_json(
                    {
                        "type": "transcript",
                        "role": "user",
                        "text": self._turn_user_transcript.strip(),
                        "final": False,
                    }
                )

            # Live Vix spoken transcription
            out_tr = sc.get("outputTranscription", {}).get("text")
            if out_tr:
                self._turn_assistant_transcript += out_tr
                clean_out = _clean_spoken_text(self._turn_assistant_transcript)
                await self.send_browser_json(
                    {
                        "type": "transcript",
                        "role": "assistant",
                        "text": clean_out,
                        "final": False,
                    }
                )

            # Streaming 24 kHz mono 16-bit PCM audio frames -> raw binary directly to browser!
            model_turn = sc.get("modelTurn") or {}
            for part in model_turn.get("parts") or []:
                inline = part.get("inlineData") or {}
                b64_audio = inline.get("data")
                if b64_audio:
                    pcm_bytes = base64.b64decode(b64_audio)
                    await self.send_browser_audio(pcm_bytes)

            if sc.get("turnComplete"):
                if self._turn_assistant_transcript:
                    await self.send_browser_json(
                        {
                            "type": "transcript",
                            "role": "assistant",
                            "text": _clean_spoken_text(self._turn_assistant_transcript),
                            "final": True,
                        }
                    )
                self._turn_user_transcript = ""
                self._turn_assistant_transcript = ""
                await self.send_browser_json({"type": "turn_complete"})

    async def _browser_receive_loop(self, g_ws: aiohttp.ClientWebSocketResponse) -> None:
        """Forward continuous 16 kHz PCM mic audio, typed messages, ScreenMap, and Pointer updates to Gemini Live."""
        async for msg in self.browser_ws:
            if self._closed or g_ws.closed:
                break

            if msg.type == aiohttp.WSMsgType.BINARY:
                # Continuous 16 kHz mono 16-bit PCM audio chunk from student's microphone!
                if len(msg.data) > 0:
                    b64 = base64.b64encode(msg.data).decode("ascii")
                    await g_ws.send_str(
                        json.dumps(
                            {
                                "realtimeInput": {
                                    "audio": {
                                        "mimeType": "audio/pcm;rate=16000",
                                        "data": b64,
                                    }
                                }
                            }
                        )
                    )
            elif msg.type == aiohttp.WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                except json.JSONDecodeError:
                    continue

                mtype = data.get("type")
                if mtype == "screenmap" and data.get("screenMap"):
                    try:
                        prev_warnings = (
                            list((self.screen_map.sim or {}).get("warnings") or [])
                            if self.screen_map
                            else []
                        )
                        prev_route = self.current_route
                        self.screen_map = ScreenMap.parse_validated_payload(data["screenMap"])
                        if self.screen_map.route:
                            self.current_route = self.screen_map.route
                        if self.screen_map.pointerTarget:
                            self.pointer_target = self.screen_map.pointerTarget
                        new_warnings = list((self.screen_map.sim or {}).get("warnings") or [])
                        if self.current_route != prev_route or new_warnings != prev_warnings:
                            await self._push_silent_screen_context(
                                g_ws,
                                reason="route_changed"
                                if self.current_route != prev_route
                                else "diagnostics_changed",
                            )
                    except Exception as exc:
                        logger.debug("Ignored invalid live screenmap: %s", exc)

                elif mtype == "pointer" and data.get("pointerTarget"):
                    try:
                        pt = PointerTarget.model_validate(data["pointerTarget"])
                        self.pointer_target = pt
                        if self.screen_map:
                            self.screen_map = self.screen_map.model_copy(
                                update={"pointerTarget": pt}
                            )
                        if data.get("askNow"):
                            await g_ws.send_str(
                                json.dumps(
                                    {
                                        "realtimeInput": {
                                            "text": (
                                                f"The student just clicked and pointed at '{pt.label}' "
                                                f"(region={pt.regionId}, value={pt.value or 'n/a'}, route={self.current_route}). "
                                                "Briefly explain what that exact element or control does on this current screen."
                                            )
                                        }
                                    }
                                )
                            )
                    except Exception as exc:
                        logger.debug("Ignored invalid pointer: %s", exc)

                elif mtype == "page_changed":
                    new_title = str(data.get("pageTitle") or self.experiment_title)
                    new_route = str(data.get("route") or "")
                    self.experiment_title = new_title
                    if new_route:
                        self.current_route = new_route
                    if "isAuthenticated" in data:
                        self.is_authenticated = bool(data["isAuthenticated"])
                    if data.get("firstName"):
                        self.first_name = str(data["firstName"]).split()[0] or self.first_name
                    if data.get("screenMap"):
                        try:
                            self.screen_map = ScreenMap.parse_validated_payload(data["screenMap"])
                        except Exception as exc:
                            logger.debug("Ignored invalid page_changed screenmap: %s", exc)
                    logger.info(
                        "Student navigated live to %s (%s, authenticated=%s)",
                        new_route,
                        new_title,
                        self.is_authenticated,
                    )
                    await self._push_silent_screen_context(g_ws, reason="page_changed")

                elif mtype == "text":
                    txt = (data.get("text") or "").strip()
                    if txt:
                        self._turn_user_transcript = txt
                        await self.send_browser_json(
                            {"type": "transcript", "role": "user", "text": txt, "final": True}
                        )
                        await g_ws.send_str(json.dumps({"realtimeInput": {"text": txt}}))

                elif mtype == "silence_checkin":
                    attempt = int(data.get("attempt") or 1)
                    max_attempts = int(data.get("maxAttempts") or 3)
                    prompt = (
                        f"[SYSTEM CHECK-IN {attempt} of {max_attempts}: {self.first_name} has not responded "
                        "for 3 minutes after you expected a reply. Gently check in by name in 1-2 warm, concise "
                        "sentences to be sure they are still following along or ask if they need help.]"
                    )
                    await g_ws.send_str(json.dumps({"realtimeInput": {"text": prompt}}))

                elif mtype == "silence_ending":
                    countdown = int(data.get("countdownSeconds") or 60)
                    prompt = (
                        f"[SYSTEM SESSION TIMEOUT: {self.first_name} has not responded after 3 check-ins "
                        f"at 3-minute intervals. Politely tell {self.first_name} in 1-2 concise sentences that "
                        f"you will be ending the session now with a {countdown}-second countdown unless they "
                        "speak up or interrupt you to keep going.]"
                    )
                    await g_ws.send_str(json.dumps({"realtimeInput": {"text": prompt}}))

                elif mtype == "end":
                    break

    async def run(self) -> None:
        api_key = (
            os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        ).strip()
        if not api_key:
            await self.send_browser_json(
                {"type": "error", "detail": "GEMINI_API_KEY is not configured."}
            )
            return

        gemini_voice, accent = _resolve_live_voice(self.voice_id)
        readings_count = (
            int((self.screen_map.sim or {}).get("readingsCount", 0))
            if self.screen_map
            else 0
        )

        system_text = _build_live_system_instruction(
            first_name=self.first_name,
            experiment_title=self.experiment_title,
            current_route=self.current_route,
            mode=self.mode,
            locale=self.locale,
            accent=accent,
            readings_count=readings_count,
            visible_controls=(self.screen_map.sim or {}).get("visibleControls")
            if self.screen_map
            else None,
        )

        url = f"{GEMINI_LIVE_WS_URL}?key={api_key}"
        try:
            async with (
                aiohttp.ClientSession() as http_session,
                http_session.ws_connect(url, heartbeat=20.0, timeout=15) as g_ws,
            ):
                self._gemini_ws = g_ws

                setup_payload = {
                    "setup": {
                        "model": GEMINI_LIVE_MODEL,
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {
                                    "prebuiltVoiceConfig": {
                                        "voiceName": gemini_voice
                                    }
                                }
                            },
                        },
                        "inputAudioTranscription": {},
                        "outputAudioTranscription": {},
                        "realtimeInputConfig": {
                            "automaticActivityDetection": {
                                "prefixPaddingMs": 200,
                                "silenceDurationMs": 450,
                            }
                        },
                        "systemInstruction": {"parts": [{"text": system_text}]},
                        "tools": VIX_LIVE_TOOLS,
                    }
                }
                await g_ws.send_str(json.dumps(setup_payload))

                # Wait for setupComplete
                setup_msg = await g_ws.receive(timeout=10)
                logger.info(
                    "Gemini 3.1 Live session ready for %s (%s, voice=%s): %s",
                    self.first_name,
                    self.experiment_title,
                    gemini_voice,
                    str(setup_msg.data)[:80],
                )

                await self.send_browser_json(
                    {
                        "type": "live_ready",
                        "sessionId": self.session_id,
                        "model": GEMINI_LIVE_MODEL,
                        "voice": gemini_voice,
                        "sampleRateOut": 24000,
                    }
                )

                # Trigger immediate natural, page-accurate greeting via realtimeInput
                if _is_lab_workspace_route(self.current_route):
                    progress_phrase = (
                        f" with {readings_count} readings recorded so far"
                        if readings_count > 0
                        else ""
                    )
                    greeting_prompt = (
                        f"Introduce yourself warmly in 2 short natural sentences: "
                        f"Say Hi {self.first_name}, I can see you are in the {self.experiment_title} lab studio{progress_phrase}. "
                        "Ask if they would like a quick tour around the lab studio, or if they want you to walk them through a worked example so they can practice themselves."
                    )
                else:
                    greeting_prompt = _build_non_lab_greeting_prompt(
                        self.first_name, self.experiment_title, self.current_route
                    )
                await g_ws.send_str(
                    json.dumps({"realtimeInput": {"text": greeting_prompt}})
                )

                # Run full-duplex send/receive concurrently until either side closes
                t_in = asyncio.create_task(self._browser_receive_loop(g_ws))
                t_out = asyncio.create_task(self._gemini_receive_loop(g_ws))
                done, pending = await asyncio.wait(
                    {t_in, t_out}, return_when=asyncio.FIRST_COMPLETED
                )
                for task in pending:
                    task.cancel()
                for task in done:
                    if not task.cancelled() and task.exception():
                        logger.warning("Gemini Live loop exited with: %s", task.exception())
        except Exception as exc:
            logger.error("Gemini Live bridge failed: %s", exc)
            await self.send_browser_json({"type": "error", "detail": str(exc)})
        finally:
            self._closed = True
