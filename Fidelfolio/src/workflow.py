"""
LangGraph Workflow
------------------
Nodes:  validate → (conditional) → compliance → send
State carries: row, valid, validation_msg, compliance, status, compliance_flag
"""

from langgraph.graph import StateGraph, END
from validator import validate_row
from compliance_agent import compliance_check
from scheduler import schedule_message
from logger import log_event

from typing import TypedDict


class WorkflowState(TypedDict, total=False):
    row: dict
    valid: bool
    validation_msg: str
    compliance: str
    status: str           # "Scheduled" | "Sent" | "Failed" | "Blocked" | "Invalid" | "Duplicate"
    compliance_flag: str  # "Approved" | "Rejected" | "Requires Review" | "N/A"
    timer: object         # threading.Timer for future-scheduled messages, else None



# ---------------------------------------------------------------------------
# Node 1 – Validation
# ---------------------------------------------------------------------------
def validation_node(state: WorkflowState) -> WorkflowState:
    print("  ➡ [Validation]")

    row = state.get("row", {})

    if not row:
        log_event("Validation skipped — row missing")
        return {**state, "valid": False, "validation_msg": "Missing row",
                "status": "Invalid", "compliance_flag": "N/A"}

    valid, msg = validate_row(row)
    print(f"  {'✅' if valid else '❌'} Validation: {msg}")
    log_event(f"Validation for {row.get('Name')}: {valid} — {msg}")

    result = {**state, "valid": valid, "validation_msg": msg}

    if not valid:
        result["status"] = "Invalid"
        result["compliance_flag"] = "N/A"

    return result


# ---------------------------------------------------------------------------
# Node 2 – Compliance Guardrail
# ---------------------------------------------------------------------------
def compliance_node(state: WorkflowState) -> WorkflowState:
    print("  ➡ [Compliance]")

    message = state["row"].get("Message", "")

    result = compliance_check(message)
    print(f"  🔍 Compliance: {result}")
    log_event(f"Compliance for {state['row'].get('Name')}: {result}")

    return {**state, "compliance": result, "compliance_flag": result}


# ---------------------------------------------------------------------------
# Node 3 – Decision / Send
# ---------------------------------------------------------------------------
def send_node(state: WorkflowState) -> WorkflowState:
    print("  ➡ [Decision]")

    compliance = state.get("compliance", "")

    if compliance == "Approved":
        result = schedule_message(state["row"])

        # For future messages: returns ("Scheduled", timer_object)
        # For immediate/duplicate: returns a plain string
        if isinstance(result, tuple):
            delivery_status, timer = result
            return {**state, "status": delivery_status, "timer": timer}
        else:
            return {**state, "status": result, "timer": None}
    else:
        print(f"  🚫 Message blocked — {compliance}")
        log_event(f"Message blocked for {state['row'].get('Name')} — {compliance}")
        return {**state, "status": "Blocked"}


# ---------------------------------------------------------------------------
# Conditional Router
# ---------------------------------------------------------------------------
def route_after_validation(state: WorkflowState) -> str:
    """Skip compliance+send if validation failed."""
    if state.get("valid"):
        return "compliance"
    print(f"  ⛔ Skipping compliance (invalid row: {state.get('validation_msg')})")
    log_event(f"Row skipped (invalid): {state['row'].get('Name')} — {state.get('validation_msg')}")
    return END


# ---------------------------------------------------------------------------
# Build Graph
# ---------------------------------------------------------------------------
def build_graph():
    graph = StateGraph(WorkflowState)

    graph.add_node("validate",   validation_node)
    graph.add_node("compliance", compliance_node)
    graph.add_node("send",       send_node)

    graph.set_entry_point("validate")

    graph.add_conditional_edges(
        "validate",
        route_after_validation,
        {"compliance": "compliance", END: END}
    )

    graph.add_edge("compliance", "send")

    return graph.compile()