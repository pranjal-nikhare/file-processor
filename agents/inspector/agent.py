
from __future__ import annotations
import asyncio
import json
import logging
import sys
import tempfile
from pathlib import Path

from agents.state import AgentState, PlanStep
from agents.llm import call_llm

logger = logging.getLogger(__name__)

def _build_user_prompt(
    file_name: str,
    step: "PlanStep",
    state: AgentState,
) -> str:
    prompt = f"step_description = {step.description!r}"

    file_info = next(
        (f for f in state.FileInfoList if f.name == file_name), None
    )

    entry: dict = {"name": file_name}
    if file_info:
        entry["extension"] = file_info.extension
        if file_info.size_bytes is not None:
            entry["size_bytes"] = file_info.size_bytes

    prompt += "\n\n" + json.dumps({"FileInfoList": [entry]}, indent=2)

    return prompt



class FileInspectorAgent:

    async def run(self, state: AgentState, step: PlanStep) -> AgentState:
        from agents.inspector.prompt import SYSTEM_PROMPT

        files_dir = Path(state.files_dir) if state.files_dir else None
        if not files_dir or not state.files:
            return state

        inspection_results: list[dict] = []

        for file_ctx in state.files:
            file_path = files_dir / file_ctx.file_name
            if not file_path.exists():
                logger.warning("FileInspector: file not found at %s — skipping", file_path)
                continue

            user_msg = _build_user_prompt(file_ctx.file_name, step, state)

            try:
                code = await call_llm(
                    messages=[{"role": "user", "content": user_msg}],
                    system=SYSTEM_PROMPT,
                )
                code = code.strip().removeprefix("```python").removeprefix("```").removesuffix("```").strip()
            except Exception as exc:
                logger.exception("FileInspector: LLM call failed for %s", file_ctx.file_name)
                inspection_results.append({"file": file_ctx.file_name, "error": str(exc)})
                continue

            result = await _run_inspection_code(code, file_ctx.file_name)
            inspection_results.append(result)

        updated_steps = [
            s.model_copy(update={"step_result": {"inspections": inspection_results}})
            if s.step_id == step.step_id else s
            for s in state.plan.steps
        ]
        updated_plan = state.plan.model_copy(update={"steps": updated_steps})
        return state.model_copy(update={"plan": updated_plan})


async def _run_inspection_code(code: str, file_name: str) -> dict:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = tmp.name

    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, tmp_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        output = stdout.decode("utf-8", errors="replace").strip()
        if proc.returncode != 0:
            err = stderr.decode("utf-8", errors="replace").strip()
            logger.error("FileInspector: script failed for %s: %s", file_name, err)
            return {"file": file_name, "error": err}
        return json.loads(output)
    except asyncio.TimeoutError:
        proc.kill()
        return {"file": file_name, "error": "inspection timed out after 60s"}
    except json.JSONDecodeError as exc:
        return {"file": file_name, "error": f"invalid JSON output: {exc}", "raw": output}
    except Exception as exc:
        logger.exception("FileInspector: unexpected error for %s", file_name)
        return {"file": file_name, "error": str(exc)}
    finally:
        os.unlink(tmp_path)
