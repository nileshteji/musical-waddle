const $ = (id) => document.getElementById(id);

const state = {
  stageOrder: [],
  stageGraph: {},
  task: null,
  pollMs: 5000,
  history: {
    page: 1,
    currentCursor: null,
    nextCursor: null,
    prevCursors: [],
    limit: 12,
  },
};

function taskId() {
  return $("task-id").value.trim();
}

function setPill(el, text, mode = "idle") {
  el.textContent = text;
  el.className = `pill ${mode}`;
}

function nowStamp() {
  const d = new Date();
  return d.toLocaleTimeString();
}

function setResponse(data) {
  $("response").textContent = JSON.stringify(data, null, 2);
}

function setPollingState(text, mode) {
  setPill($("poll-status"), text, mode);
  $("last-sync").textContent = `Last sync: ${nowStamp()}`;
}

function stageSummary(task, stage) {
  return ((task?.stage_summary || {})[stage] || {});
}

function dependenciesFor(stage) {
  return state.stageGraph[stage] || [];
}

function missingPrereqs(task, stage) {
  const missing = [];
  for (const dep of dependenciesFor(stage)) {
    const info = stageSummary(task, dep);
    if (!info.latest_approved_attempt_id) missing.push(dep);
  }
  return missing;
}

function updateSnapshot(task) {
  if (!task) {
    $("task-status").textContent = "-";
    $("current-stage").textContent = "-";
    $("task-name").textContent = "-";
    return;
  }
  $("task-status").textContent = task.task_status || "active";
  $("current-stage").textContent = task.current_stage || "-";
  $("task-name").textContent = task.title || task.task_id;
}

function renderBoard(task) {
  const container = $("board");
  container.innerHTML = "";
  if (!task) return;

  const runningStages = [];

  for (const stage of state.stageOrder) {
    const info = stageSummary(task, stage);
    const missing = missingPrereqs(task, stage);

    const cls = ["stage-card"];
    if (stage === task.current_stage) cls.push("current");
    if (info.latest_execution_status === "running") cls.push("running");
    if (info.latest_execution_status === "succeeded" && info.latest_review_status === "approved") cls.push("done");
    if (!cls.includes("done") && !cls.includes("current") && missing.length > 0) cls.push("blocked");

    if (info.latest_execution_status === "running") runningStages.push(stage);

    const card = document.createElement("article");
    card.className = cls.join(" ");
    card.innerHTML = `
      <div class="stage-name">${stage}</div>
      <div class="stage-tags">
        <span class="pill ${badgeMode(info.latest_execution_status)}">exec: ${info.latest_execution_status || "-"}</span>
        <span class="pill ${badgeMode(info.latest_review_status)}">review: ${info.latest_review_status || "-"}</span>
      </div>
      <div class="stage-mini">attempt ${info.latest_attempt_no || 0}</div>
      <div class="stage-mini">${missing.length ? `needs: ${missing.join(", ")}` : "ready"}</div>
    `;
    container.appendChild(card);
  }

  const procEl = $("process-indicator");
  if (runningStages.length) {
    setPill(procEl, `Running: ${runningStages.join(", ")}`, "running");
  } else {
    setPill(procEl, "No active stage run", "idle");
  }
}

function badgeMode(value) {
  if (value === "approved" || value === "succeeded") return "ok";
  if (value === "running" || value === "changes_requested") return "running";
  if (value === "failed") return "warn";
  return "idle";
}

function fillStageSelect() {
  const select = $("action-stage");
  select.innerHTML = "";
  for (const stage of state.stageOrder) {
    const option = document.createElement("option");
    option.value = stage;
    option.textContent = stage;
    select.appendChild(option);
  }
}

function setActionStage(stage) {
  const select = $("action-stage");
  if (!stage || !state.stageOrder.includes(stage)) return;
  select.value = stage;
}

function updateNextStep(task) {
  const title = $("next-step-title");
  const detail = $("next-step-detail");
  const runCurrent = $("quick-run-current");
  const advance = $("quick-advance");
  const runNext = $("quick-run-next");

  runCurrent.disabled = true;
  advance.disabled = true;
  runNext.disabled = true;

  if (!task) {
    title.textContent = "Create or load a task";
    detail.textContent = "Use task controls above to start.";
    return;
  }

  const current = task.current_stage;
  const idx = state.stageOrder.indexOf(current);
  const currentInfo = stageSummary(task, current);

  if (!current) {
    title.textContent = "Task has no active stage";
    detail.textContent = "Check task data integrity.";
    return;
  }

  if (currentInfo.latest_execution_status !== "succeeded") {
    title.textContent = `Run current stage: ${current}`;
    detail.textContent = "Current stage has not succeeded yet. Run it first.";
    runCurrent.disabled = false;
    return;
  }

  if (currentInfo.latest_review_status !== "approved") {
    title.textContent = `Review required for: ${current}`;
    detail.textContent = "Approve this stage (or request changes) before advancing.";
    runCurrent.disabled = false;
    return;
  }

  const nextStage = idx >= 0 && idx + 1 < state.stageOrder.length ? state.stageOrder[idx + 1] : null;

  if (!nextStage) {
    title.textContent = "Workflow complete";
    detail.textContent = "Final stage approved. No further action needed.";
    return;
  }

  title.textContent = `Advance to next stage: ${nextStage}`;
  detail.textContent = "Click Advance to move pointer, then Run Next Stage to execute immediately.";
  advance.disabled = false;
  runNext.disabled = false;
}

function renderHistory(tasks) {
  const container = $("history-list");
  container.innerHTML = "";

  if (!tasks.length) {
    container.innerHTML = `<div class="history-empty">No tasks found yet.</div>`;
    return;
  }

  for (const task of tasks) {
    const item = document.createElement("button");
    item.className = "history-item";
    const active = task.task_id === taskId() ? "active" : "";
    item.classList.add(active);

    item.innerHTML = `
      <div class="history-head">
        <strong>${task.task_id}</strong>
        <span class="pill ${badgeMode(task.task_status === "completed" ? "approved" : task.task_status)}">${task.task_status || "active"}</span>
      </div>
      <div class="history-title">${task.title || "Untitled task"}</div>
      <div class="history-meta">current: ${task.current_stage || "-"}</div>
    `;

    item.addEventListener("click", () => {
      $("task-id").value = task.task_id;
      $("task-title").value = task.title || task.task_id;
      $("task-prompt").value = task.task_prompt || "";
      refreshTaskViews().catch(setResponse);
    });

    container.appendChild(item);
  }
}

async function apiCommand(action, { stage = null, attempt = null, data = {} } = {}) {
  const params = new URLSearchParams({ action });
  if (taskId()) params.set("task_id", taskId());
  if (stage) params.set("stage", stage);
  if (attempt) params.set("attempt", attempt);

  const res = await fetch(`/v1/plane/command?${params.toString()}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data, actor: "ui_user" }),
  });

  const body = await res.json();
  if (!res.ok) throw body;
  return body;
}

async function apiRead(view, { stage = null, limit = 100, cursor = null } = {}) {
  const params = new URLSearchParams({ view, limit: String(limit) });
  if (!["board", "config"].includes(view) && taskId()) {
    params.set("task_id", taskId());
  }
  if (stage) params.set("stage", stage);
  if (cursor) params.set("cursor", cursor);

  const res = await fetch(`/v1/plane/task?${params.toString()}`);
  const body = await res.json();
  if (!res.ok) throw body;
  return body;
}

async function loadConfig() {
  const data = await apiRead("config");
  state.stageOrder = data.stage_order || [];
  state.stageGraph = data.stage_graph || {};
  fillStageSelect();
}

async function loadSummary({ silent = false } = {}) {
  if (!taskId()) return;
  const data = await apiRead("summary");
  state.task = data.task;
  updateSnapshot(state.task);
  renderBoard(state.task);
  updateNextStep(state.task);
  setActionStage(state.task?.current_stage || state.stageOrder[0]);
  if (!silent) setResponse(data);
}

async function loadTimeline({ silent = false } = {}) {
  if (!taskId()) return;
  const data = await apiRead("timeline", { limit: 200 });
  const timeline = $("timeline");
  timeline.innerHTML = "";

  for (const event of data.timeline || []) {
    const item = document.createElement("article");
    item.className = "timeline-item";
    item.innerHTML = `
      <div><strong>${event.event_type}</strong> ${event.stage ? `(${event.stage})` : ""}</div>
      <div class="meta">${event.created_at || ""} ${event.attempt_id ? `| ${event.attempt_id}` : ""}</div>
    `;
    timeline.appendChild(item);
  }

  if (!silent) setResponse(data);
}

async function loadHistory({ direction = "stay", silent = true } = {}) {
  if (direction === "reset") {
    state.history.page = 1;
    state.history.currentCursor = null;
    state.history.nextCursor = null;
    state.history.prevCursors = [];
  }

  if (direction === "next") {
    if (!state.history.nextCursor) return;
    state.history.prevCursors.push(state.history.currentCursor);
    state.history.currentCursor = state.history.nextCursor;
    state.history.page += 1;
  }

  if (direction === "prev") {
    if (!state.history.prevCursors.length) return;
    state.history.currentCursor = state.history.prevCursors.pop() || null;
    state.history.page = Math.max(1, state.history.page - 1);
  }

  const data = await apiRead("board", {
    limit: state.history.limit,
    cursor: state.history.currentCursor,
  });

  const tasks = data.tasks || [];
  state.history.nextCursor = data.next_cursor || null;

  renderHistory(tasks);
  $("history-page").textContent = `Page ${state.history.page}`;
  $("history-prev").disabled = state.history.prevCursors.length === 0;
  $("history-next").disabled = !state.history.nextCursor;

  if (!silent) setResponse(data);
}

async function refreshTaskViews({ silent = true } = {}) {
  await Promise.all([loadSummary({ silent }), loadTimeline({ silent })]);
}

async function createOrLoadTask() {
  const payload = {
    title: $("task-title").value.trim(),
    task_prompt: $("task-prompt").value.trim(),
    initial_context: {
      target_duration_sec: 30,
      creative_intent: "performance ad",
      campaign_goal: "signups",
    },
    brand_questionnaire_answers: {
      brand_name: $("task-title").value.trim(),
      brand_colors_hex_and_names: ["#0EA5E9 Sky Blue", "#111827 Charcoal"],
    },
  };

  const result = await apiCommand("create_task", { data: payload });
  setResponse(result);
  await refreshTaskViews({ silent: true });
  await loadHistory({ direction: "reset", silent: true });
}

async function runAction() {
  const action = $("action-type").value;
  const stage = $("action-stage").value;
  const attempt = $("action-attempt").value.trim() || "latest";
  const data = {};

  if (action === "add_feedback") {
    data.text = $("action-text").value.trim() || "Needs changes";
    data.severity = $("action-severity").value;
  }
  if (action === "review_stage") {
    data.decision = $("action-decision").value;
    data.note = $("action-text").value.trim();
  }

  const needsStage = new Set(["validate_stage", "run_stage", "add_feedback", "review_stage", "reopen_stage"]);

  setPollingState("Working...", "running");
  const result = await apiCommand(action, {
    stage: needsStage.has(action) ? stage : null,
    attempt: ["add_feedback", "review_stage", "reopen_stage"].includes(action) ? attempt : null,
    data,
  });

  setResponse(result);
  await refreshTaskViews({ silent: true });
  await loadHistory({ direction: "stay", silent: true });
}

async function runCurrentStageQuick() {
  const stage = state.task?.current_stage;
  if (!stage) return;
  $("action-stage").value = stage;
  await runActionProxy("run_stage", stage);
}

async function advanceQuick() {
  await runActionProxy("advance_stage", null);
}

async function runNextQuick() {
  const task = state.task;
  if (!task) return;

  const current = task.current_stage;
  const idx = state.stageOrder.indexOf(current);
  const nextStage = idx >= 0 && idx + 1 < state.stageOrder.length ? state.stageOrder[idx + 1] : null;
  if (!nextStage) return;

  await runActionProxy("advance_stage", null);
  $("action-stage").value = nextStage;
  await runActionProxy("run_stage", nextStage);
}

async function runActionProxy(action, stage) {
  setPollingState("Working...", "running");
  const result = await apiCommand(action, {
    stage,
    attempt: null,
    data: {},
  });
  setResponse(result);
  await refreshTaskViews({ silent: true });
  await loadHistory({ direction: "stay", silent: true });
}

async function pollTick() {
  try {
    setPollingState("Syncing...", "running");
    await Promise.all([
      refreshTaskViews({ silent: true }),
      loadHistory({ direction: "stay", silent: true }),
    ]);
    setPollingState(`Live (${state.pollMs / 1000}s)`, "ok");
  } catch (err) {
    setPollingState("Sync error", "warn");
    setResponse(err);
  }
}

$("create-task").addEventListener("click", () => createOrLoadTask().catch(setResponse));
$("refresh-board").addEventListener("click", () => refreshTaskViews({ silent: false }).catch(setResponse));
$("refresh-timeline").addEventListener("click", () => loadTimeline({ silent: false }).catch(setResponse));
$("run-action").addEventListener("click", () => runAction().catch(setResponse));
$("quick-run-current").addEventListener("click", () => runCurrentStageQuick().catch(setResponse));
$("quick-advance").addEventListener("click", () => advanceQuick().catch(setResponse));
$("quick-run-next").addEventListener("click", () => runNextQuick().catch(setResponse));
$("history-prev").addEventListener("click", () => loadHistory({ direction: "prev", silent: true }).catch(setResponse));
$("history-next").addEventListener("click", () => loadHistory({ direction: "next", silent: true }).catch(setResponse));

(async function init() {
  try {
    setPollingState("Bootstrapping...", "running");
    await apiCommand("bootstrap", { data: {} });
    await loadConfig();
    await loadHistory({ direction: "reset", silent: true });
    await refreshTaskViews({ silent: true });
    setPollingState(`Live (${state.pollMs / 1000}s)`, "ok");
    $("last-sync").textContent = `Last sync: ${nowStamp()}`;
    setInterval(() => {
      pollTick().catch(setResponse);
    }, state.pollMs);
  } catch (err) {
    setPollingState("Init error", "warn");
    setResponse(err);
  }
})();
