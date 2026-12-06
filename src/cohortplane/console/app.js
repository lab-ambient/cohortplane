import * as evidenceUI from "./evidence.js";
let selectedScope="";
import * as journey from "./journey.js";
import {icon, statusIcon} from "./icons.js";
let workflowStage="train", selectedNode="", timelineRound, selectedJob="", onlyIssues=false;
import * as visuals from "./visuals.js";
let comparisonMetric = "accuracy", comparisonCohort = "", modelView = "", trainingFeature = "0", trainingRound, inspectedRun;
const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
let token = sessionStorage.getItem("cohortplane-token") || "",
  project = "",
  me,
  data = {},
  selectedRun = "",
  busy = false;
const descriptions = {
  evidence: "Connect measurement meaning, cohort definitions and evaluation evidence to runtime eligibility.",
  validation: "Turn unresolved evidence into reviewable, budgeted evaluation jobs.",
  overview: "A shared workspace for distributed AI research.",
  runs: "Trace every execution, from pinned input to permitted output.",
  nodes: "Data stays with the people who operate each node.",
  models: "Immutable versions. Explicit features. Traceable lineage.",
  deployments: "Publish a model to authenticated, node-local inference.",
  apps: "Declare capabilities once. Enforce them at the gateway.",
  access: "Project-scoped credentials, with explicit roles and revocation.",
  audit: "An ordered record of changes and execution decisions.",
};
const titles = {
  evidence: "Evidence & applicability",
  validation: "Validation plans",
  overview: "Train models where your data lives.",
  runs: "Runs",
  nodes: "Data nodes",
  models: "Model registry",
  deployments: "Deployments",
  apps: "Applications",
  access: "Access",
  audit: "Audit trail",
};
const route = () =>
  Object.hasOwn(titles, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";
const writable = () => ["owner", "admin", "operator"].includes(me?.role);
const admin = () => ["owner", "admin"].includes(me?.role);
function notify(text, error = false) {
  $("message").textContent = text;
  $("message").className = error ? "error" : "";
  $("message").hidden = false;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => ($("message").hidden = true), 7000);
}
async function api(path, method = "GET", body, extra = {}) {
  const response = await fetch("/api" + path, {
    method,
    headers: {
      Authorization: "Bearer " + token,
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...extra,
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      typeof result.detail === "string"
        ? result.detail === "node_unavailable"
          ? "Selected node unavailable: " +
            data.nodes
              .filter(
                (n) =>
                  !n.online &&
                  [
                    ...document.querySelectorAll("input[name=nodes]:checked"),
                  ].some((c) => c.value === n.id),
              )
              .map((n) => n.name)
              .join(", ") +
            ". Bring the node online or select another available node. Use Refresh node status, then retry. Your entered values are preserved."
          : result.detail.replaceAll("_", " ")
        : "Check the form values and try again.",
    );
  return result;
}
const base = () => "/projects/" + project;
const date = (x) =>
  new Date(x * 1000).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
const state = (s) => `<span class="status ${esc(s)}">${statusIcon(s)}${esc(s)}</span>`;
const button = (label, action, id = "", style = "secondary") =>
  `<button class="${style}" data-action="${action}" data-id="${esc(id)}">${icon(({inspect:"inspect",close:"close",cancel:"close",retry:"refresh","node-toggle":"nodes","app-toggle":"apps","revoke-token":"lock","revoke-deployment":"lock","refresh-nodes":"refresh"})[action] || "plus")}<span>${esc(label)}</span></button>`;
const empty = (title, body) =>
  `<div class="empty"><h2>${title}</h2><p>${body}</p></div>`;
function table(headers, rows) {
  return `<div class="table-wrap"><table class="ledger"><thead><tr>${headers.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}
const row = (cells) => `<tr>${cells.map((c) => `<td>${c}</td>`).join("")}</tr>`;
const named = (kind, id) => data[kind]?.find((x) => x.id === id)?.name || id;
function runTable(runs) {
  return runs.length
    ? table(
        ["Experiment", "Operation", "Progress", "Status", ""],
        runs.map((r) =>
          row([
            `<strong>${esc(r.name)}</strong><br><small>${date(r.created)}</small>`,
            esc(r.operation),
            `${r.round} / ${r.rounds} rounds`,
            state(r.status),
            button("Inspect", "inspect", r.id),
          ]),
        ),
      )
    : empty(
        "No runs yet",
        "Register a model and connect a node to launch your first evaluation.",
      );
}
async function load() {
  if (!project) return;
  const kinds = ["nodes", "models", "runs", "deployments", "apps"];
  if (admin()) kinds.push("tokens");
  const results = await Promise.all(
    kinds.map(async (k) => [k, await api(base() + "/" + k)]),
  );
  data = Object.fromEntries(results);
  data.evidence = await api(base() + "/evidence-workspace");
}
async function refresh() {
  if (busy) return;
  busy = true;
  $("refresh").disabled = true;
  try {
    await load();
    await render();
    if (selectedRun && route() === "runs") await inspect(selectedRun, false);
  } catch (e) {
    notify(e.message, true);
  } finally {
    busy = false;
    $("refresh").disabled = false;
  }
}
async function connect() {
  $("message").hidden = true;
  me = await api("/me");
  const projects = await api("/projects");
  project = projects.some((p) => p.id === project)
    ? project
    : projects[0]?.id || "";
  $("project").innerHTML = projects
    .map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`)
    .join("");
  $("project").value = project;
  $("login").hidden = true;
  $("shell").hidden = false;
  sessionStorage.setItem("cohortplane-token", token);
  await refresh();
  if (!project) {
    $("content").innerHTML =
      empty(
        "Create your first workspace",
        "A workspace isolates models, nodes, runs and access.",
      ) +
      (me.role === "owner"
        ? projectForm()
        : "<p>Ask an administrator for project access.</p>");
  }
}
function projectForm() {
  return `<form class="form-panel" data-form="project"><h2>New workspace</h2><label>Workspace name<input name="name" required maxlength="100" placeholder="Research team"></label><div class="actions"><button>Create workspace</button></div></form>`;
}
async function render() {
  const r = route();
  $("title").textContent = titles[r];
  $("subtitle").textContent = descriptions[r];
  document
    .querySelectorAll("nav a")
    .forEach((a) =>
      a.setAttribute("aria-current", a.hash === "#" + r ? "page" : "false"),
    );
  $("main").classList.remove("inspecting-run");
  $("detail").hidden = true;
  let html = "";
  if (!project) {
    $("content").innerHTML =
      me?.role === "owner"
        ? projectForm()
        : empty(
            "No workspace access",
            "Ask your administrator to issue a project credential.",
          );
    return;
  }
  if (r === "overview") {
    html = evidenceUI.summary(data.evidence) + `<div id="workflow-root">${journey.workflow(data,workflowStage,writable(),admin())}</div>` + `<div id="comparison">${visuals.comparison(data, comparisonMetric, comparisonCohort)}</div><section class="section"><div class="section-head"><h2>Recent experiments</h2><a href="#runs">All runs</a></div>${runTable(data.runs.slice(0, 5))}</section>`;
  }
  if (r === "evidence") html = evidenceUI.render(data,admin(),writable(),selectedScope);
  if (r === "validation") html = evidenceUI.plans(data,writable());
  if (r === "runs") {
    html = `<div class="section-head"><h2>Experiment ledger</h2>${writable() ? button("New run", "form-run", "", "primary") : ""}</div>${runTable(data.runs)}<div class="run-analytics">${visuals.runStates(data)}<div id="comparison">${visuals.comparison(data, comparisonMetric, comparisonCohort)}</div></div>`;
  }
  if (r === "nodes") {
    html = `<div class="section-head"><h2>Data stays with its owner</h2>${admin()?button("Enroll node","form-node","","primary"):""}</div><div id="node-explorer">${journey.nodeExplorer(data,selectedNode,admin())}</div><details class="supporting-detail"><summary>${icon("nodes")}Compare all node capabilities</summary>${visuals.nodeMatrix(data)}</details>`;
  }
  if (r === "models") {
    html = `<div id="lineage-root">${journey.lineage(data,modelView)}</div><div id="model-visual">${visuals.modelWeights(data, modelView)}</div>` + `<div class="section-head"><h2>Versioned model artifacts</h2>${writable() ? button("Register model", "form-model", "", "primary") : ""}</div>${
      data.models.length
        ? table(
            ["Model", "Features", "Version", "Origin"],
            data.models.map((m) =>
              row([
                `<strong>${esc(m.name)}</strong><code>${esc(m.id)}</code>`,
                esc(m.spec.features.join(", ")),
                `<code>${esc(m.digest.slice(0, 20))}</code>`,
                m.lineage
                  ? button("Training run", "inspect", m.lineage.run_id)
                  : "Registered",
              ]),
            ),
          )
        : empty(
            "No models registered",
            "Register a bounded logistic model or a hash-pinned ONNX binary classifier provisioned by node administrators.",
          )
    }`;
  }
  if (r === "deployments") {
    html = visuals.deploymentMap(data) + `<div class="section-head"><h2>Node-local serving</h2>${writable() ? button("Create deployment", "form-deployment", "", "primary") : ""}</div><p class="notice">Inference runs at the node. Inputs are not sent to this control plane. Each request checks whether the deployment is still authorized.</p>${
      data.deployments.length
        ? table(
            ["Deployment", "Model", "Nodes", "State", ""],
            data.deployments.map((d) =>
              row([
                `<strong>${esc(d.name)}</strong><code>${esc(d.id)}</code>`,
                esc(named("models", d.model_id)) + `<br><small>${d.scope_id?"Evidence governed":"Unmanaged"}</small>`,
                String(d.node_ids.length),
                state(!d.active?"revoked":d.scope_id?(data.evidence.decisions.find(x=>x.scope_id===d.scope_id)?.status||"blocked"):data.evidence.governance.require_evidence?"blocked":"unmanaged"),
                d.active && writable()
                  ? button("Revoke", "revoke-deployment", d.id)
                  : "",
              ]),
            ),
          )
        : empty(
            "No deployments yet",
            "Publish a registered or trained model to one or more nodes.",
          )
    }`;
  }
  if (r === "apps") {
    html =
      data.apps
        .map(
          (a) =>
            `<section class="app-row"><div><h2>${icon(a.app === "federation" ? "train" : a.app === "serving" ? "deployments" : "evaluate")}${esc(a.name)}</h2>${state(a.enabled ? "enabled" : "disabled")}</div><p>${esc(a.description)}</p><div class="actions">${admin() ? button(a.enabled ? "Disable" : "Enable", "app-toggle", a.app) : ""}</div></section>`,
        )
        .join("") +
      '<p class="notice">Applications are enforced capability modules in this release, not independently sandboxed third-party code.</p>';
  }
  if (r === "access") {
    html = admin()
      ? `<div class="section-head"><h2>Project credentials</h2>${button("Issue credential", "form-token", "", "primary")}</div>${table(
          ["Name", "Role", "State", ""],
          data.tokens.map((t) =>
            row([
              esc(t.name),
              esc(t.role),
              state(t.revoked ? "revoked" : "active"),
              !t.revoked ? button("Revoke", "revoke-token", t.id) : "",
            ]),
          ),
        )}${me.role === "owner" ? projectForm() : ""}`
      : empty(
          "Administrator access required",
          "Your current credential cannot manage workspace access.",
        );
  }
  if (r === "audit") {
    const events = await api(base() + "/audit");
    html =
      visuals.auditChart(events) + `<p class="notice">First ${events.length} events. The API supports pagination with an after-sequence cursor. Hash chaining detects changes against a trusted checkpoint; it is not an external immutable log.</p>` +
      table(
        ["Sequence / time", "Action", "Actor / target", "Details"],
        events.map((e) =>
          row([
            `${e.seq}<br><small>${date(e.at)}</small>`,
            esc(e.action),
            `<code>${esc(e.actor)}</code><code>${esc(e.target)}</code>`,
            `<div class="audit-detail"><code>${esc(JSON.stringify(e.detail))}</code></div>`,
          ]),
        ),
      );
  }
  $("content").innerHTML = html;
}
function options(kind) {
  return data[kind]
    .map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`)
    .join("");
}
function checks(selected = []) {
  return `<fieldset class="wide"><legend>Nodes</legend><div class="checks">${data.nodes
    .filter((n) => n.enabled)
    .map(
      (n) =>
        `<label><input type="checkbox" name="nodes" value="${esc(n.id)}" ${selected.includes(n.id) ? "checked" : ""}>${esc(n.name)}${n.online ? "" : " (offline)"}</label>`,
    )
    .join("")}</div></fieldset>`;
}
function showForm(kind) {
  let fields = "",
    title = "";
  if (kind === "run") {
    title = "Launch an experiment";
    fields = `<label>Run name<input name="name" required maxlength="100" placeholder="Cross-node evaluation"></label><label>Operation<select name="operation"><option value="evaluate">Evaluate test cohorts</option><option value="train">Federated training</option></select></label><label>Model<select name="model_id" required>${options("models")}</select></label><label>Dataset ID<input name="dataset_id" required pattern="[a-z][a-z0-9-]{1,47}" value="${esc(data.nodes.flatMap(n=>n.datasets||[])[0]?.id || 'records')}"></label>${checks()}<label>Training rounds<input name="rounds" type="number" min="1" max="10" value="1" required></label><label>Minimum entities per node<input name="min_subjects" type="number" min="5" max="10000" value="10" required></label><p class="wide muted">Evaluation always uses the test split. Training supports logistic models only, uses the train split and requires at least two nodes with weight export enabled.</p>`;
  }
  if (kind === "node") {
    title = "Enroll a data node";
    fields =
      '<label class="wide">Node name<input name="name" required maxlength="80" placeholder="Research node"></label><p class="wide muted">The credential is shown once. Store it in the node configuration, outside version control. Local policy remains under the node operator’s control.</p>';
  }
  if (kind === "model") {
    title = "Register an immutable model";
    fields = `<label class="wide">Model name<input name="name" required maxlength="100"></label><label class="wide">Model specification (logistic or pinned ONNX)<textarea name="spec" required>{"kind":"logistic-v1","features":["radius","texture"],"weights":[0,0],"intercept":0,"threshold":0.5}</textarea></label>`;
  }
  if (kind === "deployment") {
    title = "Publish to nodes";
    fields = `<label>Deployment name<input name="name" required pattern="[a-z][a-z0-9-]{1,47}" placeholder="research-model"></label><label>Model<select name="model_id" required>${options("models")}</select></label>${checks()}`;
  }
  if (["measurement","cohort","scope","plan"].includes(kind)) {
    ({fields,title} = evidenceUI.form(kind,data));
  }
  if (kind === "token") {
    title = "Issue a project credential";
    fields =
      '<label>Credential name<input name="name" required maxlength="80"></label><label>Role<select name="role"><option value="reader">Reader</option><option value="operator">Operator</option><option value="admin">Administrator</option></select></label>';
  }
  if(kind==="deployment") fields += `<label class="wide">Evidence scope<select name="scope_id" ${data.evidence.governance.require_evidence?"required":""}><option value="">${data.evidence.governance.require_evidence?"Choose a required scope":"Unmanaged research deployment"}</option>${data.evidence.scope.map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</select></label>`;
  selectedRun="";
  $("main").classList.remove("inspecting-run");
  $("detail").hidden = false;
  $("detail").innerHTML =
    `<form class="form-panel" data-form="${kind}"><h2>${title}</h2><div class="fields">${fields}</div><div class="actions"><button>${kind === "run" ? "Launch run" : "Save"}</button>${kind === "run" ? button("Refresh node status", "refresh-nodes") : ""}${button("Close", "close")}</div></form>`;
  $("detail").scrollIntoView({ block: "start" });
  $("detail").querySelector("input,select,textarea")?.focus();
}
async function inspect(id, focus = true) {
  if (selectedRun !== id) { trainingFeature = "0"; trainingRound = undefined; timelineRound = undefined; selectedJob=""; onlyIssues=false; }
  selectedRun = id;
  const run = await api(base() + "/runs/" + id);
  inspectedRun = run;
  $("main").classList.add("inspecting-run");
  $("detail").hidden = false;
  let metrics = "";
  if (run.summary) {
    const s = run.summary;
    metrics = `<div class="measurements"><div><strong>${s.n}</strong><span>Records across ${s.nodes} nodes</span></div>${s.accuracy !== undefined ? `<div><strong>${(100 * s.accuracy).toFixed(1)}%</strong><span>Pooled test accuracy</span></div><div><strong>${s.brier.toFixed(4)}</strong><span>Brier score</span></div><div><strong>${s.log_loss.toFixed(4)}</strong><span>Log loss</span></div>` : `<div><strong>${s.rounds_completed}</strong><span>Completed training rounds</span></div>`}</div>`;
  }
  $("detail").innerHTML =
    `<div class="section-head"><div><h2>${esc(run.name)}</h2>${state(run.status)}</div><div class="actions">${writable() && run.status === "running" ? button("Cancel run", "cancel", id) : ""}${writable() && run.status === "failed" ? button("Retry failed jobs", "retry", id) : ""}${button("Close", "close")}</div></div><p>Dataset: <strong>${esc(run.dataset_id)}</strong> · Model: ${esc(named("models", run.model_id))}</p>${Object.values(run.dataset_provenance || {}).length ? `<p class="notice">${[...new Set(Object.values(run.dataset_provenance).map((p) => p.text))].map(esc).join("<br>")}</p>` : `<p class="notice">Dataset provenance was not recorded for this historical run. Verify the source before interpreting its metrics.</p>`}<div id="execution-root">${journey.execution(run,data,timelineRound,selectedJob,onlyIssues)}</div>${metrics}<div id="result-visuals">${visuals.resultCharts(run,data,trainingFeature,trainingRound)}</div>${run.output_model_id ? `<p>Trained model: <code>${esc(run.output_model_id)}</code></p>` : ""}<div class="section">${table(
      ["Node", "Round", "State", "Attempts", "Result / reason"],
      run.jobs.map((j) =>
        row([
          esc(named("nodes", j.node)),
          String(j.round),
          state(j.status),
          String(j.attempts),
          j.result
            ? `${j.result.n} records / ${j.result.subjects} entities${run.operation === "evaluate" ? "<br>Accuracy " + (((j.result.tp + j.result.tn) / j.result.n) * 100).toFixed(1) + "%" : ""}`
            : esc(j.error || "Awaiting execution"),
        ]),
      ),
    )}</div><p class="muted">Node results are supplied by trusted operators. Counts do not establish privacy guarantees or clinical validity.</p>`;
  if (focus) {
    $("detail").scrollIntoView({ block: "start" });
    $("detail").focus();
  }
}
document.addEventListener("click", async (event) => {
  const b = event.target.closest("[data-action]");
  if (!b) return;
  event.preventDefault();
  const a = b.dataset.action,
    id = b.dataset.id;
  try {
    if (a === "workflow-stage") {
      workflowStage=id;
      $("workflow-root").innerHTML=journey.workflow(data,workflowStage,writable(),admin());
      document.querySelector(`[data-action="workflow-stage"][data-id="${id}"]`)?.focus({preventScroll:true});
      return;
    }
    if (["guided-train","guided-evaluate","guided-deploy"].includes(a)) {
      if (!data.models.length || !data.nodes.length) {
        history.replaceState(null,"",data.models.length?"#nodes":"#models"); await render();
        notify(data.models.length?"Enroll and start a node before launching work.":"Register a baseline model before launching work."); return;
      }
      const deploy=a==="guided-deploy";
      history.replaceState(null,"",deploy?"#deployments":"#runs"); await render(); showForm(deploy?"deployment":"run");
      if (!deploy) { const f=$("detail").querySelector("form"); f.elements.operation.value=a==="guided-train"?"train":"evaluate"; f.elements.rounds.value=a==="guided-train"?"6":"1"; }
      return;
    }
    if (a === "open-node" || a === "select-node") {
      selectedNode=id;
      if(route()!=="nodes") { history.replaceState(null,"","#nodes"); await render(); $("main").scrollIntoView({block:"start"}); }
      else $("node-explorer").innerHTML=journey.nodeExplorer(data,selectedNode,admin());
      document.querySelector(`[data-action="select-node"][data-id="${id}"]`)?.focus({preventScroll:true});
      return;
    }
    if (a === "select-model") {
      modelView=id;
      $("lineage-root").innerHTML=journey.lineage(data,modelView);
      $("model-visual").innerHTML=visuals.modelWeights(data,modelView);
      document.querySelector(`[data-action="select-model"][data-id="${id}"]`)?.focus({preventScroll:true}); return;
    }
    if (a === "timeline-round" || a === "select-job") {
      if(a==="timeline-round") {
        timelineRound=Number(id);selectedJob="";
        if(inspectedRun.operation==="train" && visuals.roundPoints(inspectedRun,trainingFeature).some(p=>p.round===timelineRound)) {
          trainingRound=timelineRound;
          $("result-visuals").innerHTML=visuals.resultCharts(inspectedRun,data,trainingFeature,trainingRound);
        }
      } else selectedJob=id;
      $("execution-root").innerHTML=journey.execution(inspectedRun,data,timelineRound,selectedJob,onlyIssues);
      document.querySelector(`[data-action="${a}"][data-id="${id}"]`)?.focus({preventScroll:true}); return;
    }
    if (a === "viz-round") {
      trainingRound = Number(b.dataset.round);
      timelineRound=trainingRound;selectedJob="";
      $("execution-root").innerHTML=journey.execution(inspectedRun,data,timelineRound,selectedJob,onlyIssues);
      $("result-visuals").innerHTML = visuals.resultCharts(inspectedRun,data,trainingFeature,trainingRound);
      $("result-visuals").querySelector(`[data-round="${trainingRound}"]`)?.focus({preventScroll:true});
      return;
    }
    if (a.startsWith("form-")) return showForm(a.slice(5));
    if (a === "refresh-nodes") {
      const form = b.closest("form");
      const selected = [...form.querySelectorAll('input[name="nodes"]:checked')].map(n => n.value);
      await load();
      form.querySelector("fieldset").outerHTML = checks(selected);
      return;
    }
    if (a === "close") {
      $("main").classList.remove("inspecting-run");
      $("detail").hidden = true;
      selectedRun = "";
      return;
    }
    if (a === "inspect") {
      if (route() !== "runs") { history.replaceState(null, "", "#runs"); await render(); }
      return await inspect(id);
    }
    if(a==="select-scope"){selectedScope=id;await render();document.querySelector(`[data-action="select-scope"][data-id="${CSS.escape(id)}"]`)?.focus({preventScroll:true});return;}
    if(a==="evidence-run"){history.replaceState(null,"","#runs");await render();await inspect(id);return;}
    b.disabled = true;
    if(a==="execute-plan") await api(base()+"/validation-plans/"+id+"/execute","POST",{});
    if(a==="evidence-revoke") await api(base()+"/evidence-resources/"+id+"/revoke","POST",{});
    if(a==="governance") await api(base()+"/governance-policy","PUT",{require_evidence:id==="true"});
    if (a === "cancel" || a === "retry")
      await api(base() + `/runs/${id}/${a}`, "POST");
    if (a === "node-toggle") {
      const n = data.nodes.find((n) => n.id === id);
      await api(
        base() + `/nodes/${id}/${n.enabled ? "disable" : "enable"}`,
        "PUT",
      );
    }
    if (a === "app-toggle") {
      const app = data.apps.find((x) => x.app === id);
      await api(
        base() + `/apps/${id}/${app.enabled ? "disable" : "enable"}`,
        "PUT",
      );
    }
    if (a === "revoke-token") await api(base() + "/tokens/" + id, "DELETE");
    if (a === "revoke-deployment")
      await api(base() + "/deployments/" + id, "DELETE");
    await refresh();
    notify("Change saved.");
  } catch (e) {
    notify(e.message, true);
    b.disabled = false;
  }
});
document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!form.dataset.form) return;
  event.preventDefault();
  const f = new FormData(form),
    kind = form.dataset.form,
    submit = form.querySelector("button");
  submit.disabled = true;
  try {
    let result;
    if (["measurement","cohort","scope","plan"].includes(kind)) {
      const endpoint=({measurement:"measurements",cohort:"cohorts",scope:"scopes",plan:"validation-plans"})[kind];
      await api(base()+"/"+endpoint,"POST",evidenceUI.payload(kind,f));
      if(kind==="plan") history.replaceState(null,"","#validation");
    }
    if (kind === "project") {
      await api("/projects", "POST", { name: f.get("name") });
      project = "";
      await connect();
      return;
    }
    if (kind === "node")
      result = await api(base() + "/nodes", "POST", { name: f.get("name") });
    if (kind === "token")
      result = await api(base() + "/tokens", "POST", {
        name: f.get("name"),
        role: f.get("role"),
      });
    if (kind === "model")
      await api(base() + "/models", "POST", {
        name: f.get("name"),
        spec: JSON.parse(f.get("spec")),
      });
    if (kind === "deployment")
      await api(base() + "/deployments", "POST", {
        name: f.get("name"),
        model_id: f.get("model_id"),
        scope_id: f.get("scope_id") || null,
        node_ids: f.getAll("nodes"),
      });
    if (kind === "run") {
      const operation = f.get("operation");
      result = await api(
        base() + "/runs",
        "POST",
        {
          name: f.get("name"),
          operation,
          model_id: f.get("model_id"),
          dataset_id: f.get("dataset_id"),
          node_ids: f.getAll("nodes"),
          rounds: operation === "evaluate" ? 1 : Number(f.get("rounds")),
          min_subjects: Number(f.get("min_subjects")),
        },
        { "Idempotency-Key": crypto.randomUUID() },
      );
      selectedRun = result.id;
    }
    await refresh();
    if (["node", "token"].includes(kind)) {
      $("detail").hidden = false;
      $("detail").innerHTML =
        '<div class="secret"><h2>Save this credential</h2><p>This value is shown once. Keep it outside version control.</p><label>Enrollment response<textarea readonly id="issued-secret"></textarea></label></div>';
      $("issued-secret").value = JSON.stringify(result, null, 2);
      $("issued-secret").focus();
    }
    notify("Saved successfully.");
  } catch (e) {
    $("message").hidden = true;
    form.querySelector(".form-error")?.remove();
    const error = document.createElement("p");
    error.className = "form-error";
    error.setAttribute("role", "alert");
    error.tabIndex = -1;
    error.textContent = e.message;
    form.append(error);
    error.focus();
    submit.disabled = false;
  }
});
$("login-form").onsubmit = async (e) => {
  e.preventDefault();
  token = $("credential").value.trim();
  try {
    await connect();
    $("credential").value = "";
  } catch (error) {
    notify(error.message, true);
  }
};
$("logout").onclick = () => {
  sessionStorage.removeItem("cohortplane-token");
  location.reload();
};
$("project").onchange = () => {
  project = $("project").value;
  selectedRun = "";
  refresh();
};
$("refresh").onclick = refresh;
window.addEventListener("hashchange", () => {
  selectedRun = "";
  render().catch((e) => notify(e.message, true));
});
setInterval(() => {
  if (
    token &&
    project &&
    !document.hidden &&
    !document.activeElement?.closest("#detail, #workflow-root, .scope-layout, .definition-list, .validation-plan") &&
    !document.activeElement?.matches("[data-viz], [data-round]") &&
    !$("detail").querySelector("form") &&
    ["overview", "runs"].includes(route())
  )
    refresh();
}, 10000);
if (token)
  connect().catch(() => {
    sessionStorage.removeItem("cohortplane-token");
    token = "";
  });

document.addEventListener("change", event => {
 const kind = event.target.dataset.viz;
 if (!kind) return;
 if (kind === "comparison-metric" || kind === "comparison-cohort") {
   if (kind === "comparison-metric") comparisonMetric = event.target.value;
   else comparisonCohort = event.target.value;
   $("comparison").innerHTML = visuals.comparison(data, comparisonMetric, comparisonCohort);
 } else if (kind === "model") {
   modelView = event.target.value;
   $("model-visual").innerHTML = visuals.modelWeights(data,modelView);
   $("lineage-root").innerHTML=journey.lineage(data,modelView);
 } else if (kind === "feature") {
   trainingFeature = event.target.value;
   $("result-visuals").innerHTML = visuals.resultCharts(inspectedRun,data,trainingFeature,trainingRound);
 }
 document.querySelector(`[data-viz="${kind}"]`)?.focus({preventScroll:true});
});

document.addEventListener("change", event => {
 const kind=event.target.dataset.journey;
 if(kind==="lineage") {
   modelView=event.target.value;
   $("lineage-root").innerHTML=journey.lineage(data,modelView);
   $("model-visual").innerHTML=visuals.modelWeights(data,modelView);
   document.querySelector('[data-journey="lineage"]')?.focus({preventScroll:true});
 }
 if(kind==="issues") {
   onlyIssues=event.target.checked;
   $("execution-root").innerHTML=journey.execution(inspectedRun,data,timelineRound,selectedJob,onlyIssues);
   document.querySelector('[data-journey="issues"]')?.focus({preventScroll:true});
 }
});
for(const a of document.querySelectorAll('nav a')) a.insertAdjacentHTML('afterbegin',icon(a.hash.slice(1)));
for(const [id,glyph] of [['refresh','refresh'],['logout','exit']]) $(id).insertAdjacentHTML('afterbegin',icon(glyph));
