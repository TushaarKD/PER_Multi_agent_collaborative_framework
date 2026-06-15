// Global Application State Controller
let activeTaskId = null;
let currentStatus = "IDLE";
let stateData = null;
let pollingInterval = null;

// Modal operational buffers
let modalTarget = null; // { type: 'func'|'non-func'|'risk', id: string|number }
let modalAction = 'edit'; // 'edit' | 'add'

// DOM Elements
const sidebarHistoryList = document.getElementById("history-list");
const btnNewSession = document.getElementById("btn-new-session");
const activeTaskIdDisplay = document.getElementById("active-task-id");
const statusBadge = document.getElementById("status-badge");
const loaderOverlay = document.getElementById("loader-overlay");
const loaderText = document.getElementById("loader-text");

// Screens
const screenPrompt = document.getElementById("screen-prompt");
const screenClarify = document.getElementById("screen-clarify");
const screenRequirements = document.getElementById("screen-requirements");
const screenEstimation = document.getElementById("screen-estimation");
const screenBacklog = document.getElementById("screen-backlog");

// Forms & Inputs
const inputPrompt = document.getElementById("input-prompt");
const btnSubmitPrompt = document.getElementById("btn-submit-prompt");
const clarifyForm = document.getElementById("clarify-form");
const clarifyQuestionsContainer = document.getElementById("clarify-questions-container");

// Requirements Tables
const tableFuncBody = document.querySelector("#table-functional tbody");
const tableNonFuncBody = document.querySelector("#table-non-functional tbody");

// Sliders
const slideOpt = document.getElementById("slide-opt");
const slideExp = document.getElementById("slide-exp");
const slidePess = document.getElementById("slide-pess");
const valOpt = document.getElementById("val-opt");
const valExp = document.getElementById("val-exp");
const valPess = document.getElementById("val-pess");

// Modals
const modalOverlay = document.getElementById("modal-overlay");
const modalTitle = document.getElementById("modal-title");
const modalTextarea = document.getElementById("modal-textarea");
const modalPrioritySelect = document.getElementById("modal-priority-select");
const modalPriorityContainer = document.getElementById("modal-priority-container");
const btnModalCancel = document.getElementById("btn-modal-cancel");
const btnModalSave = document.getElementById("btn-modal-save");

// Event Initialization
document.addEventListener("DOMContentLoaded", () => {
    loadSessionHistory();
    setupEventListeners();
});

// Setup Click Listeners
function setupEventListeners() {
    // Submit prompt
    btnSubmitPrompt.addEventListener("click", () => {
        const text = inputPrompt.value.trim();
        if (text) {
            startAnalysis(text);
        }
    });

    // Template chips
    document.querySelectorAll(".template-chip").forEach(chip => {
        chip.addEventListener("click", () => {
            inputPrompt.value = chip.getAttribute("data-text");
        });
    });

    // New Session action
    btnNewSession.addEventListener("click", resetWorkspace);

    // Clarification form submit
    clarifyForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const inputs = clarifyQuestionsContainer.querySelectorAll("input");
        const responses = Array.from(inputs).map(inp => inp.value.trim());
        submitClarification(responses);
    });

    // CRUD buttons for requirements
    document.getElementById("btn-add-func").addEventListener("click", () => openAddModal("func"));
    document.getElementById("btn-add-non-func").addEventListener("click", () => openAddModal("non-func"));
    document.getElementById("btn-approve-req").addEventListener("click", approveRequirements);

    // Sliders listeners
    slideOpt.addEventListener("input", (e) => valOpt.textContent = `${e.target.value} hrs`);
    slideExp.addEventListener("input", (e) => valExp.textContent = `${e.target.value} hrs`);
    slidePess.addEventListener("input", (e) => valPess.textContent = `${e.target.value} hrs`);

    // CRUD button for risks
    document.getElementById("btn-add-risk").addEventListener("click", () => openAddModal("risk"));
    document.getElementById("btn-approve-est").addEventListener("click", approveEstimations);
    
    // PDF download action
    document.getElementById("btn-download-pdf").addEventListener("click", () => {
        if (activeTaskId) {
            window.open(`/analyze/${activeTaskId}/download`, "_blank");
        }
    });

    // Modal buttons
    btnModalCancel.addEventListener("click", closeModal);
    btnModalSave.addEventListener("click", saveModalChanges);

    // Console toggle
    const liveConsole = document.getElementById("live-console");
    const btnToggleConsole = document.getElementById("btn-toggle-console");
    const consoleHeaderToggle = document.getElementById("console-header-toggle");

    function toggleConsole() {
        liveConsole.classList.toggle("minimized");
        if (liveConsole.classList.contains("minimized")) {
            btnToggleConsole.textContent = "Maximize";
        } else {
            btnToggleConsole.textContent = "Minimize";
        }
    }
    btnToggleConsole.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleConsole();
    });
    consoleHeaderToggle.addEventListener("click", toggleConsole);
}

// ----------------------------------------------------
// API Core Requests
// ----------------------------------------------------

// Load history log
async function loadSessionHistory() {
    try {
        const res = await fetch("/analyze/sessions");
        const sessions = await res.json();
        sidebarHistoryList.innerHTML = "";
        
        if (sessions.length === 0) {
            sidebarHistoryList.innerHTML = `<li class="loading-placeholder">No history sessions found.</li>`;
            return;
        }

        sessions.forEach(sess => {
            const li = document.createElement("li");
            li.setAttribute("data-id", sess.task_id);
            if (activeTaskId === sess.task_id) li.classList.add("active");
            
            // Format time nicely
            const dateStr = new Date(sess.timestamp).toLocaleDateString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
            
            li.innerHTML = `
                <div class="history-item-desc">${sess.client_request}</div>
                <div class="history-item-meta">
                    <span>${dateStr}</span>
                    <span class="badge ${sess.status.toLowerCase()}">${sess.status}</span>
                </div>
            `;
            
            li.addEventListener("click", () => selectSession(sess.task_id));
            sidebarHistoryList.appendChild(li);
        });
    } catch (e) {
        console.error("Error loading session history", e);
    }
}

// Start Prompt Analysis
async function startAnalysis(promptText) {
    showLoader("Initializing analysis thread...");
    try {
        const res = await fetch("/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ client_request: promptText })
        });
        const data = await res.json();
        activeTaskId = data.task_id;
        activeTaskIdDisplay.textContent = activeTaskId;
        
        loadSessionHistory();
        startPolling();
    } catch (e) {
        hideLoader();
        alert("Failed to start analysis: " + e.message);
    }
}

// Submit Elicitation Answers
async function submitClarification(responses) {
    showLoader("Submitting answers & refining scope...");
    try {
        const res = await fetch(`/analyze/${activeTaskId}/clarify`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ responses: responses })
        });
        startPolling();
    } catch (e) {
        hideLoader();
        alert("Failed to submit clarification answers: " + e.message);
    }
}

// Submit approved requirements
async function approveRequirements() {
    showLoader("Analyzing system files AST & RAG...");
    try {
        const res = await fetch(`/analyze/${activeTaskId}/approve-req`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ requirements: stateData.requirements })
        });
        startPolling();
    } catch (e) {
        hideLoader();
        alert("Failed to approve requirements: " + e.message);
    }
}

// Submit approved estimations
async function approveEstimations() {
    showLoader("Allocating sprint backlogs and QA auditing...");
    
    // Aggregate sliders and risks from UI
    const updatedEstimation = {
        optimistic_hours: parseInt(slideOpt.value),
        expected_hours: parseInt(slideExp.value),
        pessimistic_hours: parseInt(slidePess.value),
        confidence_rating: stateData.estimation.confidence_rating || "Medium",
        risk_register: stateData.estimation.risk_register
    };
    
    try {
        const res = await fetch(`/analyze/${activeTaskId}/approve-est`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ estimation: updatedEstimation })
        });
        startPolling();
    } catch (e) {
        hideLoader();
        alert("Failed to approve estimations: " + e.message);
    }
}

// Select a session from the history list sidebar
function selectSession(taskId) {
    activeTaskId = taskId;
    activeTaskIdDisplay.textContent = activeTaskId;
    
    // Highlight list
    document.querySelectorAll("#history-list li").forEach(li => {
        if (li.getAttribute("data-id") === taskId) {
            li.classList.add("active");
        } else {
            li.classList.remove("active");
        }
    });
    
    stopPolling();
    showLoader("Loading session state...");
    pollStatusOnce();
}

// ----------------------------------------------------
// Status Polling Engines
// ----------------------------------------------------

function startPolling() {
    stopPolling();
    pollingInterval = setInterval(pollStatusOnce, 2000);
}

function stopPolling() {
    if (pollingInterval) {
        clearInterval(pollingInterval);
        pollingInterval = null;
    }
}

async function pollStatusOnce() {
    if (!activeTaskId) return;
    try {
        const res = await fetch(`/analyze/${activeTaskId}/status`);
        if (res.status === 404) {
            stopPolling();
            hideLoader();
            alert("Active task session not found on server.");
            return;
        }
        const data = await res.json();
        renderState(data);
    } catch (e) {
        console.error("Error polling status", e);
    }
}

// ----------------------------------------------------
// UI Render Layer
// ----------------------------------------------------

function renderState(apiResponse) {
    currentStatus = apiResponse.status;
    stateData = apiResponse.state_data;
    
    // Set Badge status styling classes
    statusBadge.textContent = currentStatus.replace("_", " ");
    statusBadge.className = `badge ${currentStatus.toLowerCase()}`;
    
    // Determine the workflow step index
    let stepIndex = 1;
    if (currentStatus === "AWAITING_CLARIFICATION") stepIndex = 2;
    else if (currentStatus === "AWAITING_REQ_APPROVAL") stepIndex = 3;
    else if (currentStatus === "AWAITING_EST_APPROVAL") stepIndex = 4;
    else if (currentStatus === "COMPLETED") stepIndex = 5;

    // Check loader visibility: If we are not processing, hide the loading screen overlay
    if (currentStatus !== "PROCESSING") {
        hideLoader();
        stopPolling();
    }

    updateWizardProgressBar(stepIndex);
    loadSessionHistory(); // Refresh history list badge states
    
    // Switch Screen View Panels
    document.querySelectorAll(".screen-view").forEach(s => s.classList.remove("active"));
    
    if (stepIndex === 1) {
        screenPrompt.classList.add("active");
        inputPrompt.value = stateData ? stateData.client_request : "";
    } else if (stepIndex === 2) {
        screenClarify.classList.add("active");
        renderClarifyQuestions();
    } else if (stepIndex === 3) {
        screenRequirements.classList.add("active");
        renderRequirementsTables();
    } else if (stepIndex === 4) {
        screenEstimation.classList.add("active");
        renderEstimationControls();
    } else if (stepIndex === 5) {
        screenBacklog.classList.add("active");
        renderSprintBacklog();
    }
    
    // Render console logs
    renderConsoleLogs(stateData ? (stateData.agent_logs || []) : []);
}

function updateWizardProgressBar(activeStep) {
    document.querySelectorAll(".wizard-step").forEach(step => {
        const stepNum = parseInt(step.getAttribute("data-step"));
        step.className = "wizard-step";
        if (stepNum === activeStep) {
            step.classList.add("active");
        } else if (stepNum < activeStep) {
            step.classList.add("completed");
        }
    });
}

// Render Step 2: Clarification Chat Forms
function renderClarifyQuestions() {
    clarifyQuestionsContainer.innerHTML = "";
    const questions = stateData.clarification_questions || [];
    
    questions.forEach((q, index) => {
        const field = document.createElement("div");
        field.className = "clarify-field";
        field.innerHTML = `
            <label>${q}</label>
            <input type="text" required placeholder="Type your answer here..." id="clarify-ans-${index}">
        `;
        clarifyQuestionsContainer.appendChild(field);
    });
}

// Render Step 3: Requirements tables
function renderRequirementsTables() {
    tableFuncBody.innerHTML = "";
    tableNonFuncBody.innerHTML = "";
    
    const funcReqs = stateData.requirements.functional || [];
    const nonFuncReqs = stateData.requirements.non_functional || [];
    
    if (funcReqs.length === 0) {
        tableFuncBody.innerHTML = `<tr><td colspan="4" align="center">No functional requirements extracted.</td></tr>`;
    } else {
        funcReqs.forEach(req => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><span class="req-id">${req.id}</span></td>
                <td>${req.desc || req.requirement}</td>
                <td><span class="req-badge ${req.priority.toLowerCase()}">${req.priority}</span></td>
                <td class="req-actions">
                    <button class="btn-icon edit" onclick="openEditModal('func', '${req.id}')">✏️</button>
                    <button class="btn-icon delete" onclick="deleteRequirement('func', '${req.id}')">🗑️</button>
                </td>
            `;
            tableFuncBody.appendChild(tr);
        });
    }

    if (nonFuncReqs.length === 0) {
        tableNonFuncBody.innerHTML = `<tr><td colspan="4" align="center">No non-functional requirements extracted.</td></tr>`;
    } else {
        nonFuncReqs.forEach(req => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><span class="req-id">${req.id}</span></td>
                <td>${req.desc || req.requirement}</td>
                <td><span class="req-badge ${req.priority.toLowerCase()}">${req.priority}</span></td>
                <td class="req-actions">
                    <button class="btn-icon edit" onclick="openEditModal('non-func', '${req.id}')">✏️</button>
                    <button class="btn-icon delete" onclick="deleteRequirement('non-func', '${req.id}')">🗑️</button>
                </td>
            `;
            tableNonFuncBody.appendChild(tr);
        });
    }
}

// Render Step 4: Slider control hours & Risks
function renderEstimationControls() {
    const est = stateData.estimation || {};
    
    // Update sliders and limits
    slideOpt.value = est.optimistic_hours || 0;
    slideExp.value = est.expected_hours || 0;
    slidePess.value = est.pessimistic_hours || 0;
    
    valOpt.textContent = `${slideOpt.value} hrs`;
    valExp.textContent = `${slideExp.value} hrs`;
    valPess.textContent = `${slidePess.value} hrs`;
    
    // File impact maps
    const impact = stateData.impact_analysis || {};
    const impactFiles = document.getElementById("impact-files-container");
    const impactTables = document.getElementById("impact-tables-container");
    
    impactFiles.innerHTML = "";
    impactTables.innerHTML = "";
    
    const modified = impact.modified_files || [];
    const created = impact.new_files || [];
    const tables = impact.database_tables || [];
    
    if (modified.length === 0 && created.length === 0) {
        impactFiles.innerHTML = `<div class="loading-placeholder">No impacted codebase files found.</div>`;
    } else {
        modified.forEach(f => {
            impactFiles.innerHTML += `
                <div class="impact-badge modified">
                    <span>simulated_repo/${f}</span>
                    <span class="tag-modified">MODIFIED</span>
                </div>`;
        });
        created.forEach(f => {
            impactFiles.innerHTML += `
                <div class="impact-badge new">
                    <span>simulated_repo/${f}</span>
                    <span class="tag-new">NEW</span>
                </div>`;
        });
    }

    if (tables.length === 0) {
        impactTables.innerHTML = `<div class="loading-placeholder">No database tables affected.</div>`;
    } else {
        tables.forEach(t => {
            impactTables.innerHTML += `<div class="impact-badge font-mono">${t}</div>`;
        });
    }

    // Render risk register cards
    const risksContainer = document.getElementById("risks-container");
    risksContainer.innerHTML = "";
    
    const risks = est.risk_register || [];
    if (risks.length === 0) {
        risksContainer.innerHTML = `<div class="loading-placeholder">No risks identified for this plan.</div>`;
    } else {
        risks.forEach((r, idx) => {
            const card = document.createElement("div");
            card.className = "risk-card";
            
            const riskName = r.risk || r;
            const mitigation = r.mitigation || "N/A";
            
            card.innerHTML = `
                <div class="risk-card-header">
                    <span class="risk-card-title">${riskName}</span>
                    <button class="btn-icon delete" onclick="deleteRisk(${idx})">🗑️</button>
                </div>
                <div class="risk-card-mitigation" style="cursor: pointer;" onclick="openEditModal('risk', ${idx})">
                    Mitigation: ${mitigation} ✏️
                </div>
            `;
            risksContainer.appendChild(card);
        });
    }
}

// Render Step 5: Kanban board backlog lists
function renderSprintBacklog() {
    const sprintContainer = document.getElementById("sprint-backlog-container");
    sprintContainer.innerHTML = "";
    
    const backlog = stateData.sprint_backlog || [];
    if (backlog.length === 0) {
        sprintContainer.innerHTML = `<div class="loading-placeholder">No tasks allocated in backlog. Check QA comments.</div>`;
    } else {
        backlog.forEach(task => {
            const card = document.createElement("div");
            card.className = "backlog-task-card";
            card.innerHTML = `
                <div class="task-card-header">${task.task_id} - ${task.title}</div>
                <div class="task-card-body">
                    <div class="task-card-desc">${task.description}</div>
                    <div class="task-card-footer">
                        <span>Estimate: <strong class="color-accent">${task.estimated_hours} hrs</strong></span>
                        <span class="task-card-assignee">👤 ${task.assigned_developer}</span>
                    </div>
                </div>
            `;
            sprintContainer.appendChild(card);
        });
    }
}

// ----------------------------------------------------
// CRUD Actions & Modals Manager
// ----------------------------------------------------

function openEditModal(type, id) {
    modalTarget = { type, id };
    modalAction = 'edit';
    modalOverlay.classList.add("active");
    
    if (type === 'func') {
        modalTitle.textContent = "Edit Functional Requirement";
        modalPriorityContainer.style.display = "flex";
        
        const req = stateData.requirements.functional.find(r => r.id === id);
        modalTextarea.value = req.desc || req.requirement;
        modalPrioritySelect.value = req.priority || "High";
    } else if (type === 'non-func') {
        modalTitle.textContent = "Edit Non-Functional Requirement";
        modalPriorityContainer.style.display = "flex";
        
        const req = stateData.requirements.non_functional.find(r => r.id === id);
        modalTextarea.value = req.desc || req.requirement;
        modalPrioritySelect.value = req.priority || "Medium";
    } else if (type === 'risk') {
        modalTitle.textContent = "Edit Risk Mitigation Plan";
        modalPriorityContainer.style.display = "none";
        
        const risk = stateData.estimation.risk_register[id];
        modalTextarea.value = risk.mitigation || "";
    }
}

function openAddModal(type) {
    modalTarget = { type, id: null };
    modalAction = 'add';
    modalOverlay.classList.add("active");
    
    modalTextarea.value = "";
    
    if (type === 'func') {
        modalTitle.textContent = "Add Functional Requirement";
        modalPriorityContainer.style.display = "flex";
        modalPrioritySelect.value = "High";
    } else if (type === 'non-func') {
        modalTitle.textContent = "Add Non-Functional Requirement";
        modalPriorityContainer.style.display = "flex";
        modalPrioritySelect.value = "Medium";
    } else if (type === 'risk') {
        modalTitle.textContent = "Add Risk Assessment";
        modalPriorityContainer.style.display = "none";
    }
}

function closeModal() {
    modalOverlay.classList.remove("active");
    modalTarget = null;
}

function saveModalChanges() {
    const textValue = modalTextarea.value.trim();
    if (!textValue) {
        alert("Text input cannot be empty.");
        return;
    }

    const type = modalTarget.type;
    
    if (modalAction === 'edit') {
        const id = modalTarget.id;
        if (type === 'func') {
            const req = stateData.requirements.functional.find(r => r.id === id);
            req.desc = textValue;
            req.requirement = textValue;
            req.priority = modalPrioritySelect.value;
            renderRequirementsTables();
        } else if (type === 'non-func') {
            const req = stateData.requirements.non_functional.find(r => r.id === id);
            req.desc = textValue;
            req.requirement = textValue;
            req.priority = modalPrioritySelect.value;
            renderRequirementsTables();
        } else if (type === 'risk') {
            const risk = stateData.estimation.risk_register[id];
            risk.mitigation = textValue;
            renderEstimationControls();
        }
    } else if (modalAction === 'add') {
        if (type === 'func') {
            const list = stateData.requirements.functional || [];
            const nextIndex = list.length + 1;
            list.push({
                id: `REQ-${String(nextIndex).padStart(3, '0')}`,
                desc: textValue,
                requirement: textValue,
                priority: modalPrioritySelect.value
            });
            stateData.requirements.functional = list;
            renderRequirementsTables();
        } else if (type === 'non-func') {
            const list = stateData.requirements.non_functional || [];
            const nextIndex = list.length + 1;
            list.push({
                id: `REQ-NF-${String(nextIndex).padStart(3, '0')}`,
                desc: textValue,
                requirement: textValue,
                priority: modalPrioritySelect.value
            });
            stateData.requirements.non_functional = list;
            renderRequirementsTables();
        } else if (type === 'risk') {
            const list = stateData.estimation.risk_register || [];
            list.push({
                risk: textValue,
                mitigation: "Mitigation pending review"
            });
            stateData.estimation.risk_register = list;
            renderEstimationControls();
        }
    }
    
    closeModal();
}

// Delete CRUD logic
window.deleteRequirement = function(type, id) {
    if (type === 'func') {
        stateData.requirements.functional = stateData.requirements.functional.filter(r => r.id !== id);
    } else {
        stateData.requirements.non_functional = stateData.requirements.non_functional.filter(r => r.id !== id);
    }
    renderRequirementsTables();
};

window.deleteRisk = function(index) {
    stateData.estimation.risk_register.splice(index, 1);
    renderEstimationControls();
};

// ----------------------------------------------------
// UI Navigation Helpers
// ----------------------------------------------------

function showLoader(text) {
    loaderText.textContent = text;
    loaderOverlay.classList.add("active");
}

function hideLoader() {
    loaderOverlay.classList.remove("active");
}

function resetWorkspace() {
    activeTaskId = null;
    currentStatus = "IDLE";
    stateData = null;
    stopPolling();
    
    activeTaskIdDisplay.textContent = "None";
    statusBadge.textContent = "Idle";
    statusBadge.className = "badge idle";
    
    updateWizardProgressBar(1);
    document.querySelectorAll(".screen-view").forEach(s => s.classList.remove("active"));
    screenPrompt.classList.add("active");
    inputPrompt.value = "";
    
    loadSessionHistory();
    
    const consoleLogsContainer = document.getElementById("console-logs");
    if (consoleLogsContainer) {
        consoleLogsContainer.innerHTML = `<div class="console-log-line system">Console initialized. Awaiting workflow launch...</div>`;
    }
}

function renderConsoleLogs(logs) {
    const consoleLogsContainer = document.getElementById("console-logs");
    if (!consoleLogsContainer) return;
    
    if (logs.length === 0) {
        consoleLogsContainer.innerHTML = `<div class="console-log-line system">Console initialized. Awaiting workflow launch...</div>`;
        return;
    }
    
    consoleLogsContainer.innerHTML = "";
    logs.forEach(log => {
        const line = document.createElement("div");
        line.className = "console-log-line agent";
        line.textContent = log;
        consoleLogsContainer.appendChild(line);
    });
    
    // Auto scroll to bottom
    consoleLogsContainer.scrollTop = consoleLogsContainer.scrollHeight;
}
