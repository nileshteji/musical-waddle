const $ = (id) => document.getElementById(id);

const state = {
  stageOrder: [],
  stageGraph: {},
  task: null,
  dragging: {
    type: null,
    taskId: null,
    stage: null,
  },
  boardTasksById: {},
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

function slugify(value) {
  return String(value || "task")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/(^-|-$)/g, "")
    .slice(0, 20) || "task";
}

function randomToken() {
  if (window.crypto && window.crypto.getRandomValues) {
    const bytes = new Uint8Array(3);
    window.crypto.getRandomValues(bytes);
    return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  }
  return Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, "0");
}

function generateTaskId(title) {
  const now = new Date();
  const stamp = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
    String(now.getHours()).padStart(2, "0"),
    String(now.getMinutes()).padStart(2, "0"),
    String(now.getSeconds()).padStart(2, "0"),
  ].join("");
  return `${slugify(title)}-${stamp}-${randomToken()}`;
}

function parseCommaList(value) {
  return String(value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function stringifyList(value) {
  if (!Array.isArray(value)) return "";
  return value.join(", ");
}

function applyBrandIntakeAnswers(answers = {}) {
  $("brand-summary").value = answers.brand_summary || "";
  $("target-audience").value = answers.target_audience || "";
  $("primary-goal").value = answers.primary_goal || "";
  $("tone-profile").value = stringifyList(answers.tone_profile);
  $("differentiators").value = stringifyList(answers.differentiators);
  $("constraints").value = stringifyList(answers.constraints);
}

function readBrandIntakeForCreate() {
  const draft = {
    brand_summary: $("brand-summary").value.trim(),
    target_audience: $("target-audience").value.trim(),
    primary_goal: $("primary-goal").value.trim(),
    tone_profile: parseCommaList($("tone-profile").value),
    differentiators: parseCommaList($("differentiators").value),
    constraints: parseCommaList($("constraints").value),
  };

  const missing = [];
  if (!draft.brand_summary) missing.push("brand_summary");
  if (!draft.target_audience) missing.push("target_audience");
  if (!draft.primary_goal) missing.push("primary_goal");
  if (draft.tone_profile.length === 0) missing.push("tone_profile");
  if (draft.differentiators.length === 0) missing.push("differentiators");
  if (draft.constraints.length === 0) missing.push("constraints");

  return { draft, missing };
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

function updateDragContext(text) {
  const el = $("drag-context");
  if (!el) return;
  el.textContent = text || "Drag a stage or task card into a zone.";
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
    card.draggable = true;
    card.innerHTML = `
      <div class="stage-name">${stage}</div>
      <div class="stage-tags">
        <span class="pill ${badgeMode(info.latest_execution_status)}">exec: ${info.latest_execution_status || "-"}</span>
        <span class="pill ${badgeMode(info.latest_review_status)}">review: ${info.latest_review_status || "-"}</span>
      </div>
      <div class="stage-mini">attempt ${info.latest_attempt_no || 0}</div>
      <div class="stage-mini">${missing.length ? `needs: ${missing.join(", ")}` : "ready"}</div>
    `;
    card.addEventListener("dragstart", (event) => {
      const payload = JSON.stringify({ type: "stage", stage });
      event.dataTransfer.setData("application/json", payload);
      event.dataTransfer.setData("text/plain", payload);
      event.dataTransfer.effectAllowed = "move";
      state.dragging = { type: "stage", taskId: taskId(), stage };
      updateDragContext(`Dragging stage: ${stage}`);
    });
    card.addEventListener("dragend", () => {
      state.dragging = { type: null, taskId: null, stage: null };
      updateDragContext("");
    });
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
  state.boardTasksById = {};

  if (!tasks.length) {
    container.innerHTML = `<div class="history-empty">No tasks found yet.</div>`;
    return;
  }

  for (const task of tasks) {
    state.boardTasksById[task.task_id] = task;
    const item = document.createElement("button");
    item.className = "history-item";
    const active = task.task_id === taskId() ? "active" : "";
    item.classList.add(active);
    item.draggable = true;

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

    item.addEventListener("dragstart", (event) => {
      const payload = JSON.stringify({ type: "task", taskId: task.task_id });
      event.dataTransfer.setData("application/json", payload);
      event.dataTransfer.setData("text/plain", payload);
      event.dataTransfer.effectAllowed = "move";
      state.dragging = { type: "task", taskId: task.task_id, stage: null };
      updateDragContext(`Dragging task: ${task.task_id}`);
    });
    item.addEventListener("dragend", () => {
      state.dragging = { type: null, taskId: null, stage: null };
      updateDragContext("");
    });

    container.appendChild(item);
  }
}

async function apiCommand(action, { taskIdOverride = null, stage = null, attempt = null, data = {} } = {}) {
  const params = new URLSearchParams({ action });
  const currentTaskId = taskIdOverride || taskId();
  if (currentTaskId) params.set("task_id", currentTaskId);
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

function parseDragPayload(event) {
  const raw = event.dataTransfer.getData("application/json") || event.dataTransfer.getData("text/plain");
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

async function ensureTaskLoaded(targetTaskId) {
  if (!targetTaskId) return;
  if (taskId() === targetTaskId) return;

  const row = state.boardTasksById[targetTaskId];
  $("task-id").value = targetTaskId;
  if (row) {
    $("task-title").value = row.title || targetTaskId;
    $("task-prompt").value = row.task_prompt || "";
  }
  await refreshTaskViews({ silent: true });
}

function resolveDroppedStage(payload) {
  if (payload?.type === "stage" && payload.stage) return payload.stage;
  if (payload?.type === "task") {
    const row = state.boardTasksById[payload.taskId];
    if (row?.current_stage) return row.current_stage;
  }
  return state.task?.current_stage || "";
}

async function postDropSync(result) {
  if (result) setResponse(result);
  await refreshTaskViews({ silent: true });
  await loadHistory({ direction: "stay", silent: true });
  setPollingState(`Live (${state.pollMs / 1000}s)`, "ok");
}

async function runDropZoneAction(zoneId, payload) {
  if (!payload || !payload.type) {
    throw { code: "DROP_PAYLOAD_MISSING", message: "Drag a task or stage card first." };
  }

  if (payload.type === "task" && payload.taskId) {
    await ensureTaskLoaded(payload.taskId);
  }

  if (zoneId === "drop-load-task") {
    if (payload.type !== "task") {
      throw { code: "DROP_INVALID_SOURCE", message: "Load Task requires a task card from history." };
    }
    await ensureTaskLoaded(payload.taskId);
    setResponse({ ok: true, loaded_task_id: payload.taskId });
    return;
  }

  const stage = resolveDroppedStage(payload);
  if (!stage && zoneId !== "drop-advance-task") {
    throw { code: "DROP_STAGE_REQUIRED", message: "A stage is required for this drop action." };
  }

  if (zoneId === "drop-run-stage") {
    const result = await apiCommand("run_stage", { stage });
    await postDropSync(result);
    return;
  }

  if (zoneId === "drop-approve-stage") {
    const result = await apiCommand("review_stage", {
      stage,
      attempt: "latest",
      data: { decision: "approved", note: "Approved via drag and drop." },
    });
    await postDropSync(result);
    return;
  }

  if (zoneId === "drop-request-changes") {
    const note = window.prompt("Add review note for requested changes:");
    if (!note || !note.trim()) {
      throw { code: "DROP_NOTE_REQUIRED", message: "A review note is required for request changes." };
    }
    const result = await apiCommand("review_stage", {
      stage,
      attempt: "latest",
      data: { decision: "changes_requested", note: note.trim() },
    });
    await postDropSync(result);
    return;
  }

  if (zoneId === "drop-advance-task") {
    if (payload.type === "stage" && stage !== state.task?.current_stage) {
      throw {
        code: "DROP_INVALID_STAGE",
        message: `Only current stage (${state.task?.current_stage || "-"}) can advance the task.`,
      };
    }
    const result = await apiCommand("advance_stage");
    await postDropSync(result);
  }
}

function setupDropZones() {
  const zoneIds = [
    "drop-load-task",
    "drop-run-stage",
    "drop-approve-stage",
    "drop-request-changes",
    "drop-advance-task",
  ];

  for (const zoneId of zoneIds) {
    const zone = $(zoneId);
    if (!zone) continue;
    zone.addEventListener("dragover", (event) => {
      event.preventDefault();
      zone.classList.add("over");
    });
    zone.addEventListener("dragleave", () => {
      zone.classList.remove("over");
    });
    zone.addEventListener("drop", (event) => {
      event.preventDefault();
      zone.classList.remove("over");
      setPollingState("Applying drop action...", "running");
      const payload = parseDragPayload(event) || state.dragging;
      runDropZoneAction(zoneId, payload)
        .catch((err) => {
          setPollingState("Drop action error", "warn");
          setResponse(err);
        })
        .finally(() => {
          state.dragging = { type: null, taskId: null, stage: null };
          updateDragContext("");
        });
    });
  }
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
  applyBrandIntakeAnswers(state.task?.brand_questionnaire_answers || {});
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
  const title = $("task-title").value.trim() || "Untitled task";
  const taskPrompt = $("task-prompt").value.trim();
  if (!taskPrompt) {
    throw { code: "TASK_PROMPT_REQUIRED", message: "Prompt is required to create a task." };
  }
  const intake = readBrandIntakeForCreate();
  if (intake.missing.length > 0) {
    throw {
      code: "BRAND_QUESTIONNAIRE_REQUIRED_FIELDS",
      message: `Missing required brand fields: ${intake.missing.join(", ")}`,
    };
  }

  const payload = {
    title,
    task_prompt: taskPrompt,
    initial_context: {
      target_duration_sec: 30,
      creative_intent: "performance ad",
      campaign_goal: "signups",
    },
    brand_questionnaire_answers: {
      brand_name: title,
      ...intake.draft,
    },
  };

  let result = null;
  let createdTaskId = "";
  let created = false;
  for (let i = 0; i < 3; i += 1) {
    createdTaskId = generateTaskId(title);
    result = await apiCommand("create_task", { taskIdOverride: createdTaskId, data: payload });
    if (result?.result?.created !== false) {
      created = true;
      break;
    }
  }
  if (!created) {
    throw { code: "TASK_ID_GENERATION_FAILED", message: "Could not generate a unique task id. Please retry." };
  }
  $("task-id").value = createdTaskId;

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
    setupDropZones();
    updateDragContext("");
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
