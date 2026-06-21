// Global Application State Controller
let activeTaskId = null;
let currentStatus = "IDLE";
let stateData = null;
let pollingInterval = null;
let lastStatus = null;
let lastLogsJsonStr = "";

// Wizard active step tracking
let sessionActiveStep = 1;
let currentlyViewingStep = 1;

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

// Cancel System Elements
const btnCancelAnalysis = document.getElementById("btn-cancel-analysis");
const cancelModalOverlay = document.getElementById("cancel-modal-overlay");
const btnCancelKeep = document.getElementById("btn-cancel-keep");
const btnCancelClean = document.getElementById("btn-cancel-clean");
const btnCancelDismiss = document.getElementById("btn-cancel-dismiss");

// Screens
const screenPrompt = document.getElementById("screen-prompt");
const screenClarify = document.getElementById("screen-clarify");
const screenRequirements = document.getElementById("screen-requirements");
const screenImpact = document.getElementById("screen-impact");
const screenEstimation = document.getElementById("screen-estimation");
const screenBacklog = document.getElementById("screen-backlog");
const screenCompliance = document.getElementById("screen-compliance");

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
async function initApp() {
    showLoader("Loading MCF workspace...");
    setupEventListeners();
    initConsoleResizer();
    
    const sessions = await loadSessionHistory();
    await restoreSessionOnLoad(sessions);
}

async function restoreSessionOnLoad(sessions) {
    if (!sessions || sessions.length === 0) {
        hideLoader();
        return;
    }
    
    // 1. Check if any session is currently PROCESSING
    const processingSession = sessions.find(s => s.status === "PROCESSING");
    if (processingSession) {
        await selectSession(processingSession.task_id);
        return;
    }
    
    // 2. Otherwise check localStorage for saved active task ID
    const savedTaskId = localStorage.getItem("mcf_active_task_id");
    if (savedTaskId) {
        const exists = sessions.some(s => s.task_id === savedTaskId);
        if (exists) {
            await selectSession(savedTaskId);
            return;
        } else {
            localStorage.removeItem("mcf_active_task_id");
        }
    }
    
    // 3. If nothing to restore, hide the startup loader
    hideLoader();
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initApp);
} else {
    initApp();
}

// Setup Click Listeners
function setupEventListeners() {
    // Session ID copy functionality
    const activeTaskIdEl = document.getElementById("active-task-id");
    const btnCopySession = document.getElementById("btn-copy-session");
    const copyToast = document.getElementById("copy-toast");
    const performCopy = (e) => {
        if (e) e.stopPropagation();
        if (activeTaskId && activeTaskId !== "None") {
            navigator.clipboard.writeText(activeTaskId).then(() => {
                if (copyToast) {
                    copyToast.style.display = "inline-block";
                    setTimeout(() => {
                        copyToast.style.display = "none";
                    }, 1500);
                }
            }).catch(err => {
                console.error("Could not copy Session ID: ", err);
            });
        }
    };
    if (activeTaskIdEl) activeTaskIdEl.addEventListener("click", performCopy);
    if (btnCopySession) btnCopySession.addEventListener("click", performCopy);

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

    // Impact screen approval
    document.getElementById("btn-approve-impact").addEventListener("click", approveImpact);

    // Sliders listeners
    slideOpt.addEventListener("input", (e) => valOpt.textContent = `${e.target.value} hrs`);
    slideExp.addEventListener("input", (e) => valExp.textContent = `${e.target.value} hrs`);
    slidePess.addEventListener("input", (e) => valPess.textContent = `${e.target.value} hrs`);

    // CRUD button for risks
    document.getElementById("btn-add-risk").addEventListener("click", () => openAddModal("risk"));
    document.getElementById("btn-approve-est").addEventListener("click", approveEstimations);

    // Backlog approval
    document.getElementById("btn-approve-backlog").addEventListener("click", approveBacklog);
    
    // PDF download action
    document.getElementById("btn-download-pdf").addEventListener("click", () => {
        if (activeTaskId) {
            window.open(`/analyze/${activeTaskId}/download`, "_blank");
        }
    });

    // Modal buttons
    btnModalCancel.addEventListener("click", closeModal);
    btnModalSave.addEventListener("click", saveModalChanges);

    // Incident selection mapping
    const incidentPrompts = {
        "INCIDENT-001": `[ERROR] Database deadlock occurred: operational error (1213, "Deadlock found when trying to get lock; try restarting transaction") during order save in oscar.apps.order.models.Order.save()
Stacktrace:
  File "src/oscar/apps/checkout/views.py", line 124, in submit
    self.handle_order_placement(...)
  File "src/oscar/apps/checkout/mixins.py", line 87, in place_order
    order.save()`,
        
        "INCIDENT-002": `[ERROR] django.request - Internal Server Error: /catalogue/book-python-coding_12/
Traceback:
  File "src/oscar/apps/catalogue/views.py", line 42, in get_context_data
    context['upsell_products'] = self.get_upsell_products(product)
AttributeError: 'NoneType' object has no attribute 'upsell_products'`,
        
        "INCIDENT-003": `[WARNING] Stripe API connection latency high (timeout elapsed)
Traceback:
  File "src/oscar/apps/checkout/mixins.py", line 204, in handle_payment
    response = stripe.Charge.create(amount=total, currency='usd', source=token)
  File "urllib3/connectionpool.py", line 443, in _make_request
ReadTimeoutError: HTTPSConnectionPool(host='api.stripe.com', port=443): Read timed out.`
    };

    document.querySelectorAll(".incident-item").forEach(item => {
        item.addEventListener("click", () => {
            const code = item.getAttribute("data-incident");
            const promptText = incidentPrompts[code];
            if (promptText) {
                resetWorkspace();
                inputPrompt.value = promptText;
            }
        });
    });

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

    // Console Tabs switching
    const tabLogs = document.getElementById("tab-logs");
    const tabChat = document.getElementById("tab-chat");
    const consoleLogs = document.getElementById("console-logs");
    const consoleChat = document.getElementById("console-chat");

    if (tabLogs && tabChat && consoleLogs && consoleChat) {
        tabLogs.addEventListener("click", (e) => {
            e.stopPropagation();
            tabLogs.classList.add("active");
            tabChat.classList.remove("active");
            consoleLogs.style.display = "flex";
            consoleChat.style.display = "none";
            if (liveConsole.classList.contains("minimized")) {
                toggleConsole();
            }
        });

        tabChat.addEventListener("click", (e) => {
            e.stopPropagation();
            tabChat.classList.add("active");
            tabLogs.classList.remove("active");
            consoleLogs.style.display = "none";
            consoleChat.style.display = "flex";
            if (liveConsole.classList.contains("minimized")) {
                toggleConsole();
            }
        });
    }

    // Chat sending controls
    const chatInput = document.getElementById("chat-input");
    const btnSendChat = document.getElementById("btn-send-chat");
    if (chatInput && btnSendChat) {
        btnSendChat.addEventListener("click", (e) => {
            e.stopPropagation();
            sendChatMessage();
        });
        chatInput.addEventListener("keydown", (e) => {
            e.stopPropagation();
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendChatMessage();
            }
        });
    }

    // Cancel analysis event listeners
    btnCancelAnalysis.addEventListener("click", () => {
        if (activeTaskId) {
            cancelModalOverlay.classList.add("active");
        }
    });

    btnCancelDismiss.addEventListener("click", () => {
        cancelModalOverlay.classList.remove("active");
    });

    btnCancelKeep.addEventListener("click", () => {
        cancelModalOverlay.classList.remove("active");
        resetWorkspace();
    });

    btnCancelClean.addEventListener("click", () => {
        cancelModalOverlay.classList.remove("active");
        if (activeTaskId) {
            deleteSessionPermanently(activeTaskId);
        }
    });

    // Wizard step clicks
    document.querySelectorAll(".wizard-step").forEach(step => {
        step.addEventListener("click", () => {
            const stepNum = parseInt(step.getAttribute("data-step"));
            if (activeTaskId) {
                if (stepNum <= sessionActiveStep) {
                    navigateToStage(stepNum);
                } else {
                    alert("This stage is locked until previous stages are completed.");
                }
            } else {
                alert("Please start or select a session first.");
            }
        });
    });

    // Return to active stage button click
    const btnReturnActiveStep = document.getElementById("btn-return-active-step");
    if (btnReturnActiveStep) {
        btnReturnActiveStep.addEventListener("click", () => {
            if (activeTaskId) {
                navigateToStage(sessionActiveStep);
            }
        });
    }

    // Help Guide Modal listeners
    const btnHelpTrigger = document.getElementById("btn-help-trigger");
    const helpModalOverlay = document.getElementById("help-modal-overlay");
    const btnHelpClose = document.getElementById("btn-help-close");
    const btnHelpCloseFooter = document.getElementById("btn-help-close-footer");

    if (btnHelpTrigger && helpModalOverlay) {
        btnHelpTrigger.addEventListener("click", (e) => {
            e.stopPropagation();
            helpModalOverlay.style.display = "flex";
        });
    }

    const closeHelp = (e) => {
        if (e) e.stopPropagation();
        if (helpModalOverlay) {
            helpModalOverlay.style.display = "none";
        }
    };

    if (btnHelpClose) btnHelpClose.addEventListener("click", closeHelp);
    if (btnHelpCloseFooter) btnHelpCloseFooter.addEventListener("click", closeHelp);
    
    // Close help modal on overlay background click
    if (helpModalOverlay) {
        helpModalOverlay.addEventListener("click", (e) => {
            if (e.target === helpModalOverlay) {
                closeHelp(e);
            }
        });
    }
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
            return [];
        }

        sessions.forEach(sess => {
            const li = document.createElement("li");
            li.setAttribute("data-id", sess.task_id);
            if (activeTaskId === sess.task_id) li.classList.add("active");
            
            // Format time nicely & defensively
            let dateStr = "Unknown Date";
            if (sess.timestamp) {
                const parsedDate = new Date(sess.timestamp);
                if (!isNaN(parsedDate.getTime())) {
                    dateStr = parsedDate.toLocaleDateString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
                }
            }
            
            const statusClass = sess.status ? sess.status.toLowerCase() : "idle";
            const statusText = sess.status ? sess.status.replace("_", " ") : "Idle";
            
            li.innerHTML = `
                <div class="history-item-content" style="flex-grow: 1; min-width: 0; text-align: left;">
                    <div class="history-item-desc" style="font-weight: 500; color: var(--text-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-bottom: 4px;">${sess.client_request}</div>
                    <div class="history-item-meta" style="display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: var(--text-muted);">
                        <span>${dateStr}</span>
                        <span class="badge ${statusClass}">${statusText}</span>
                    </div>
                </div>
                <button class="btn-delete-session" title="Delete Session" style="flex-shrink: 0;">&times;</button>
            `;
            
            li.addEventListener("click", () => selectSession(sess.task_id));
            
            const delBtn = li.querySelector(".btn-delete-session");
            if (delBtn) {
                delBtn.addEventListener("click", (e) => {
                    e.stopPropagation();
                    if (confirm(`Are you sure you want to delete this session permanently?`)) {
                        deleteSessionPermanently(sess.task_id);
                    }
                });
            }
            
            sidebarHistoryList.appendChild(li);
        });
        return sessions;
    } catch (e) {
        console.error("Error loading session history", e);
        return [];
    }
}

async function deleteSessionPermanently(taskId) {
    showLoader("Deleting session permanently...");
    try {
        const res = await fetch(`/analyze/${taskId}`, {
            method: "DELETE"
        });
        const result = await res.json();
        if (result.status === "success") {
            if (activeTaskId === taskId) {
                resetWorkspace();
            } else {
                loadSessionHistory();
            }
        } else {
            alert("Failed to delete session: " + result.detail);
        }
    } catch (e) {
        alert("Error deleting session: " + e.message);
    } finally {
        hideLoader();
    }
}

// UUID Generator for client-side task tracking
function generateUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        var r = Math.random() * 16 | 0, v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

// Start Prompt Analysis
async function startAnalysis(promptText) {
    activeTaskId = generateUUID();
    activeTaskIdDisplay.textContent = activeTaskId;
    localStorage.setItem("mcf_active_task_id", activeTaskId); // Save to localStorage
    showLoader("Thinking...");
    startPolling();
    try {
        const res = await fetch("/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ 
                client_request: promptText,
                task_id: activeTaskId
            })
        });
        const data = await res.json();
        loadSessionHistory();
    } catch (e) {
        stopPolling();
        hideLoader();
        alert("Failed to start analysis: " + e.message);
    }
}

// Submit Elicitation Answers
async function submitClarification(responses) {
    showLoader("Thinking...");
    startPolling();
    try {
        const res = await fetch(`/analyze/${activeTaskId}/clarify`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ responses: responses })
        });
    } catch (e) {
        stopPolling();
        hideLoader();
        alert("Failed to submit clarification answers: " + e.message);
    }
}

// Submit approved requirements
async function approveRequirements() {
    showLoader("Thinking...");
    startPolling();
    try {
        const res = await fetch(`/analyze/${activeTaskId}/approve-req`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ requirements: stateData.requirements })
        });
    } catch (e) {
        stopPolling();
        hideLoader();
        alert("Failed to approve requirements: " + e.message);
    }
}

// Submit approved impact analysis
async function approveImpact() {
    showLoader("Thinking...");
    startPolling();
    try {
        const res = await fetch(`/analyze/${activeTaskId}/approve-impact`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ impact_analysis: stateData.impact_analysis })
        });
    } catch (e) {
        stopPolling();
        hideLoader();
        alert("Failed to approve codebase impact: " + e.message);
    }
}

// Submit approved estimations
async function approveEstimations() {
    showLoader("Thinking...");
    startPolling();
    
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
    } catch (e) {
        stopPolling();
        hideLoader();
        alert("Failed to approve estimations: " + e.message);
    }
}

// Submit approved backlog and trigger safety audit
async function approveBacklog() {
    showLoader("Thinking...");
    startPolling();
    try {
        const res = await fetch(`/analyze/${activeTaskId}/approve-backlog`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sprint_backlog: stateData.sprint_backlog })
        });
    } catch (e) {
        stopPolling();
        hideLoader();
        alert("Failed to approve sprint backlog: " + e.message);
    }
}

// Select a session from the history list sidebar
async function selectSession(taskId) {
    activeTaskId = taskId;
    activeTaskIdDisplay.textContent = activeTaskId;
    localStorage.setItem("mcf_active_task_id", taskId); // Save to localStorage
    lastStatus = null;
    lastLogsJsonStr = "";
    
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
    await pollStatusOnce();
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
            // Gracefully ignore 404 errors during the first 5 seconds of the request (hydration latency)
            if (loaderStartTime && (Date.now() - loaderStartTime < 5000)) {
                return;
            }
            stopPolling();
            hideLoader();
            alert("Active task session not found on server.");
            localStorage.removeItem("mcf_active_task_id");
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

function getCleanStatusText(status) {
    if (status === "IDLE") return "Idle";
    if (status === "COMPLETED") return "Completed";
    if (status === "AWAITING_CLARIFICATION") return "Awaiting Clarification";
    if (status === "AWAITING_REQ_APPROVAL") return "Awaiting Requirements Approval";
    if (status === "AWAITING_EST_APPROVAL") return "Awaiting Estimation Approval";
    if (status === "CORRECTION_LOOP") return "Correction Loop Active";
    if (status === "PROCESSING") return "Processing";
    return status.replace("_", " ");
}

function renderState(apiResponse) {
    const statusChanged = (apiResponse.status !== lastStatus);
    console.log(`[Status Poll] API status: ${apiResponse.status} | Last status: ${lastStatus} | changed: ${statusChanged}`);
    lastStatus = apiResponse.status;

    currentStatus = apiResponse.status;
    stateData = apiResponse.state_data;
    const logsData = stateData ? (stateData.agent_logs || []) : [];
    
    // Set Badge status styling classes and clean state text
    statusBadge.textContent = getCleanStatusText(currentStatus);
    statusBadge.className = `badge ${currentStatus.toLowerCase()}`;
    
    // Sync dynamic loader thinking state
    updateLoaderTimeline(currentStatus, logsData);
    
    // Render correction loop Bezier line dynamically
    drawCorrectionLoopLine();
    
    // Toggle Cancel Analysis button visibility
    if (activeTaskId) {
        btnCancelAnalysis.style.display = "inline-flex";
    } else {
        btnCancelAnalysis.style.display = "none";
    }
    
    // Determine the workflow step index
    let stepIndex = sessionActiveStep;
    if (currentStatus === "AWAITING_CLARIFICATION") stepIndex = 2;
    else if (currentStatus === "AWAITING_REQ_APPROVAL") stepIndex = 3;
    else if (currentStatus === "AWAITING_IMPACT_APPROVAL") stepIndex = 4;
    else if (currentStatus === "AWAITING_EST_APPROVAL") stepIndex = 5;
    else if (currentStatus === "AWAITING_BACKLOG_APPROVAL") stepIndex = 6;
    else if (currentStatus === "COMPLETED" || currentStatus === "CORRECTION_LOOP") stepIndex = 7;

    // Check loader visibility: If we are not processing, hide the loading screen overlay
    if (currentStatus === "PROCESSING") {
        if (!loaderOverlay.classList.contains("active")) {
            showLoader("Thinking...");
        }
        if (!pollingInterval) {
            startPolling();
        }
    } else {
        hideLoader();
        stopPolling();
    }

    // Dynamic Performance Alert Banner control
    const perfBanner = document.getElementById("perf-warning-banner");
    if (perfBanner) {
        if (apiResponse.performance_warning) {
            perfBanner.style.display = "flex";
        } else {
            perfBanner.style.display = "none";
        }
    }

    // Freeze Chat input control when processing
    const chatInput = document.getElementById("chat-input");
    const btnSendChat = document.getElementById("btn-send-chat");
    if (chatInput && btnSendChat) {
        if (currentStatus === "PROCESSING") {
            chatInput.disabled = true;
            chatInput.placeholder = "Chat is disabled while analysis is running...";
            btnSendChat.disabled = true;
        } else {
            chatInput.disabled = false;
            chatInput.placeholder = "Ask about existing features, deadlocks, Stripe configuration... (Press Enter to Send, Shift+Enter for New Line)";
            btnSendChat.disabled = false;
        }
    }

    sessionActiveStep = stepIndex;
    
    if (statusChanged) {
        loadSessionHistory(); // Refresh history list badge states
    }
    
    // Navigate to the current active stage view
    if (currentStatus !== "PROCESSING") {
        currentlyViewingStep = stepIndex;
        navigateToStage(currentlyViewingStep);
    }
    
    // Render console logs & chat messages only if log data has changed
    const logsJsonStr = JSON.stringify(logsData);
    if (logsJsonStr !== lastLogsJsonStr) {
        lastLogsJsonStr = logsJsonStr;
        renderConsoleLogs(logsData);
        renderChatMessages(logsData);
    }

    // Render compliance details if available (Screen 5)
    const complianceCard = document.getElementById("compliance-card");
    const complianceContainer = document.getElementById("compliance-results-container");
    const criticBadge = document.getElementById("critic-role-badge");
    
    if (complianceCard && complianceContainer && stateData) {
        if (stateData.critic_passed || stateData.critic_feedback) {
            complianceCard.style.display = "block";
            const feedbackText = stateData.critic_feedback || "";
            let formattedHtml = feedbackText
                .replace(/### (.*)/g, '<h4>$1</h4>')
                .replace(/- \*\*\[PASS\] (.*?)\*\*: (.*)/g, '<li><span style="color:#10b981;font-weight:bold;margin-right:6px;">✓</span> <strong>$1</strong>: $2</li>')
                .replace(/- \*\*\[FAIL\] (.*?)\*\*: (.*)/g, '<li><span style="color:#ef4444;font-weight:bold;margin-right:6px;">✗</span> <strong>$1</strong>: $2</li>')
                .replace(/\n/g, '<br>');
                
            if (formattedHtml.includes("<li>")) {
                formattedHtml = `<ul>${formattedHtml}</ul>`;
            }
            complianceContainer.innerHTML = formattedHtml || "No audit feedback provided.";
            
            if (criticBadge) {
                if (stateData.critic_passed) {
                    criticBadge.className = "agent-role-badge critic-badge passed";
                } else {
                    criticBadge.className = "agent-role-badge critic-badge";
                }
            }
        } else {
            complianceCard.style.display = "none";
        }
    } else if (complianceCard) {
        complianceCard.style.display = "none";
    }

    // Render critic warning box on requirements screen (Screen 3) if validation failed
    const reqCriticFeedback = document.getElementById("requirements-critic-feedback");
    const reqCriticText = document.getElementById("requirements-critic-text");
    if (reqCriticFeedback && reqCriticText && stateData) {
        if (stateData.critic_feedback && !stateData.critic_passed) {
            reqCriticFeedback.style.display = "block";
            const feedbackText = stateData.critic_feedback || "";
            let formattedHtml = feedbackText
                .replace(/### (.*)/g, '<h4>$1</h4>')
                .replace(/- \*\*\[PASS\] (.*?)\*\*: (.*)/g, '<li><span style="color:#16a34a;font-weight:bold;margin-right:6px;">✓</span> <strong>$1</strong>: $2</li>')
                .replace(/- \*\*\[FAIL\] (.*?)\*\*: (.*)/g, '<li><span style="color:#dc2626;font-weight:bold;margin-right:6px;">✗</span> <strong>$1</strong>: $2</li>')
                .replace(/\n/g, '<br>');
                
            if (formattedHtml.includes("<li>")) {
                formattedHtml = `<ul>${formattedHtml}</ul>`;
            }
            reqCriticText.innerHTML = formattedHtml || "No audit feedback provided.";
        } else {
            reqCriticFeedback.style.display = "none";
        }
    }
}

// Navigation and Read-Only State Helpers
function getScreenElForStep(stepNum) {
    if (stepNum === 1) return screenPrompt;
    if (stepNum === 2) return screenClarify;
    if (stepNum === 3) return screenRequirements;
    if (stepNum === 4) return screenImpact;
    if (stepNum === 5) return screenEstimation;
    if (stepNum === 6) return screenBacklog;
    if (stepNum === 7) return screenCompliance;
    return null;
}

function setScreenReadOnly(screenEl, isReadOnly) {
    if (isReadOnly) {
        screenEl.classList.add("readonly-mode");
    } else {
        screenEl.classList.remove("readonly-mode");
    }
    
    // Toggle disabled status for inputs, textareas, selects
    const inputs = screenEl.querySelectorAll("input, textarea, select");
    inputs.forEach(el => {
        el.disabled = isReadOnly;
    });

    // Disable all buttons in read-only panels (except return button which is outside screen-views)
    const buttons = screenEl.querySelectorAll("button");
    buttons.forEach(el => {
        el.disabled = isReadOnly;
    });
}

function navigateToStage(stepNum) {
    currentlyViewingStep = stepNum;
    
    // Reset and switch screens
    document.querySelectorAll(".screen-view").forEach(s => {
        s.classList.remove("active");
        setScreenReadOnly(s, false);
    });
    
    const banner = document.getElementById("readonly-banner");
    const bannerText = banner ? banner.querySelector("span:not([style*='font-size'])") : null;
    
    const screenNames = {
        1: "Prompt Box",
        2: "Clarification Board",
        3: "Requirement Board",
        4: "Code Impact Screen",
        5: "Estimation Screen",
        6: "Sprint Backlog Board",
        7: "Compliance Audit Screen"
    };

    if (stepNum < sessionActiveStep) {
        // Viewing past step -> Read-Only Mode
        if (banner) {
            banner.style.display = "flex";
            if (bannerText) {
                bannerText.textContent = `Viewing ${screenNames[stepNum] || 'Stage'} (Read-Only Mode). No changes can be saved.`;
            }
        }
        
        const screenEl = getScreenElForStep(stepNum);
        if (screenEl) {
            screenEl.classList.add("active");
            setScreenReadOnly(screenEl, true);
        }
    } else {
        // Viewing current active step -> Edit Mode
        if (banner) banner.style.display = "none";
        
        const screenEl = getScreenElForStep(stepNum);
        if (screenEl) {
            screenEl.classList.add("active");
            setScreenReadOnly(screenEl, false);
        }
    }
    
    // Render specific data
    if (stepNum === 1) {
        inputPrompt.value = (stateData && stateData.client_request) ? stateData.client_request : "";
    } else if (stepNum === 2) {
        renderClarifyQuestions();
    } else if (stepNum === 3) {
        renderRequirementsTables();
    } else if (stepNum === 4) {
        renderImpactScreen();
    } else if (stepNum === 5) {
        renderEstimationControls();
    } else if (stepNum === 6) {
        renderSprintBacklog();
    } else if (stepNum === 7) {
        renderComplianceScreen();
    }
    
    updateWizardProgressBarHighlight(stepNum);
}

function updateWizardProgressBar(activeStep) {
    updateWizardProgressBarHighlight(activeStep);
}

function updateWizardProgressBarHighlight(viewingStep) {
    document.querySelectorAll(".wizard-step").forEach(step => {
        const stepNum = parseInt(step.getAttribute("data-step"));
        step.className = "wizard-step";
        
        if (stepNum === viewingStep) {
            step.classList.add("active");
        } else if (stepNum < sessionActiveStep) {
            step.classList.add("completed");
        }
    });

    document.querySelectorAll(".wizard-connector").forEach(conn => {
        const connNum = parseInt(conn.getAttribute("data-connector"));
        conn.className = "wizard-connector";
        
        if (connNum < sessionActiveStep - 1) {
            conn.classList.add("completed");
        } else if (connNum === sessionActiveStep - 1) {
            conn.classList.add("active");
        }
    });
}

// Render Step 2: Clarification Chat Forms
function renderClarifyQuestions() {
    clarifyQuestionsContainer.innerHTML = "";
    const questions = stateData.clarification_questions || [];
    
    const reasonCard = document.getElementById("clarify-reason-card");
    const reasonText = document.getElementById("clarify-reason-text");
    if (reasonCard && reasonText) {
        if (stateData.vague_reason) {
            reasonCard.style.display = "block";
            reasonText.textContent = stateData.vague_reason;
        } else {
            reasonCard.style.display = "none";
        }
    }
    
    // Retrieve previous answers if they exist to prevent user from having to re-type
    const logs = stateData.clarification_logs || [];
    const lastLog = logs[logs.length - 1] || null;
    const lastResponses = lastLog ? (lastLog.user_responses || []) : [];
    
    questions.forEach((q, index) => {
        const field = document.createElement("div");
        field.className = "clarify-field";
        const val = lastResponses[index] || "";
        field.innerHTML = `
            <label>${q}</label>
            <input type="text" required placeholder="Type your answer here..." id="clarify-ans-${index}" value="${val.replace(/"/g, '&quot;')}">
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
                    <button class="btn-icon edit" style="font-size: 11px; text-decoration: underline; color: var(--color-accent);" onclick="openEditModal('func', '${req.id}')">Edit</button>
                    <button class="btn-icon delete" style="font-size: 11px; text-decoration: underline; color: var(--color-danger);" onclick="deleteRequirement('func', '${req.id}')">Delete</button>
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
                    <button class="btn-icon edit" style="font-size: 11px; text-decoration: underline; color: var(--color-accent);" onclick="openEditModal('non-func', '${req.id}')">Edit</button>
                    <button class="btn-icon delete" style="font-size: 11px; text-decoration: underline; color: var(--color-danger);" onclick="deleteRequirement('non-func', '${req.id}')">Delete</button>
                </td>
            `;
            tableNonFuncBody.appendChild(tr);
        });
    }
}

// Render Step 4: System Architect codebase impact
function renderImpactScreen() {
    const impact = stateData.impact_analysis || {};
    const impactFiles = document.getElementById("impact-files-container");
    const impactTables = document.getElementById("impact-tables-container");
    
    if (!impactFiles || !impactTables) return;
    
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
                    <span class="tag-modified">NEEDS MODIFICATION</span>
                </div>`;
        });
        created.forEach(f => {
            impactFiles.innerHTML += `
                <div class="impact-badge new">
                    <span>simulated_repo/${f}</span>
                    <span class="tag-new">NEEDS CREATION</span>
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
}

// Render Step 5: Slider control hours & Risks
function renderEstimationControls() {
    const est = stateData.estimation || {};
    
    // Update sliders and limits
    slideOpt.value = est.optimistic_hours || 0;
    slideExp.value = est.expected_hours || 0;
    slidePess.value = est.pessimistic_hours || 0;
    
    valOpt.textContent = `${slideOpt.value} hrs`;
    valExp.textContent = `${slideExp.value} hrs`;
    valPess.textContent = `${slidePess.value} hrs`;
    
    // Render risk register cards
    const risksContainer = document.getElementById("risks-container");
    if (!risksContainer) return;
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
                    <button class="btn-icon delete" style="font-size: 11px; text-decoration: underline; color: var(--color-danger);" onclick="deleteRisk(${idx})">Delete</button>
                </div>
                <div class="risk-card-mitigation" style="cursor: pointer;" onclick="openEditModal('risk', ${idx})">
                    Mitigation: ${mitigation} <span style="font-size: 10px; text-decoration: underline; color: var(--color-accent); margin-left: 6px;">(Edit)</span>
                </div>
            `;
            risksContainer.appendChild(card);
        });
    }
}

// Render Step 6: Sprint Backlog Board
function renderSprintBacklog() {
    const sprintContainer = document.getElementById("sprint-backlog-container");
    if (!sprintContainer) return;
    sprintContainer.innerHTML = "";
    
    const backlog = stateData.sprint_backlog || [];
    if (backlog.length === 0) {
        sprintContainer.innerHTML = `<div class="loading-placeholder">No tasks allocated in backlog.</div>`;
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
                        <span class="task-card-assignee">Developer: ${task.assigned_developer}</span>
                    </div>
                </div>
            `;
            sprintContainer.appendChild(card);
        });
    }
}

// Render Step 7: Compliance Safety Audit & Reports
function renderComplianceScreen() {
    const complianceCard = document.getElementById("compliance-card");
    const complianceContainer = document.getElementById("compliance-results-container");
    const criticBadge = document.getElementById("critic-role-badge");
    
    if (complianceCard && complianceContainer && stateData) {
        if (stateData.critic_passed || stateData.critic_feedback) {
            complianceCard.style.display = "block";
            const feedbackText = stateData.critic_feedback || "";
            let formattedHtml = feedbackText
                .replace(/### (.*)/g, '<h4>$1</h4>')
                .replace(/- \*\*\[PASS\] (.*?)\*\*: (.*)/g, '<li><span style="color:#10b981;font-weight:bold;margin-right:6px;">✓</span> <strong>$1</strong>: $2</li>')
                .replace(/- \*\*\[FAIL\] (.*?)\*\*: (.*)/g, '<li><span style="color:#ef4444;font-weight:bold;margin-right:6px;">✗</span> <strong>$1</strong>: $2</li>')
                .replace(/\n/g, '<br>');
                
            if (formattedHtml.includes("<li>")) {
                formattedHtml = `<ul>${formattedHtml}</ul>`;
            }
            complianceContainer.innerHTML = formattedHtml || "No audit feedback provided.";
            
            if (criticBadge) {
                if (stateData.critic_passed) {
                    criticBadge.className = "agent-role-badge critic-badge passed";
                } else {
                    criticBadge.className = "agent-role-badge critic-badge";
                }
            }
        } else {
            complianceCard.style.display = "none";
        }
    } else if (complianceCard) {
        complianceCard.style.display = "none";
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

let loaderStartTime = null;

function showLoader(text) {
    loaderStartTime = Date.now();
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
    localStorage.removeItem("mcf_active_task_id"); // Clear localStorage
    
    activeTaskIdDisplay.textContent = "None";
    statusBadge.textContent = "Idle";
    statusBadge.className = "badge idle";
    
    btnCancelAnalysis.style.display = "none";
    
    sessionActiveStep = 1;
    currentlyViewingStep = 1;
    navigateToStage(1);
    
    loadSessionHistory();
    
    const consoleLogsContainer = document.getElementById("console-logs");
    if (consoleLogsContainer) {
        consoleLogsContainer.innerHTML = `<div class="console-log-line system">Console initialized. Awaiting workflow launch...</div>`;
    }

    const chatMessages = document.getElementById("chat-messages");
    if (chatMessages) {
        chatMessages.innerHTML = `
            <div class="chat-message agent">
                <strong>Agent Consultant:</strong> Hello! Ask me any questions about the Django-Oscar project, files, requirements, or sprint policies. I am fully aware of the workspace structures.
            </div>
        `;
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
        // Skip formatting raw chat logs in the system logs pane to keep them clean
        if (log.startsWith("User Question: ") || log.startsWith("Agent Consultant: ")) {
            return;
        }
        const line = document.createElement("div");
        line.className = "console-log-line agent";
        line.textContent = log;
        consoleLogsContainer.appendChild(line);
    });
    
    // Auto scroll to bottom
    consoleLogsContainer.scrollTop = consoleLogsContainer.scrollHeight;
}

function renderChatMessages(logs) {
    const chatMessages = document.getElementById("chat-messages");
    if (!chatMessages) return;

    // Reset to initial welcome greeting
    chatMessages.innerHTML = `
        <div class="chat-message agent">
            <strong>Agent Consultant:</strong> Hello! Ask me any questions about the Django-Oscar project, files, requirements, or sprint policies. I am fully aware of the workspace structures.
        </div>
    `;

    logs.forEach(log => {
        if (log.startsWith("User Question: ")) {
            const text = log.substring("User Question: ".length);
            const userDiv = document.createElement("div");
            userDiv.className = "chat-message user";
            userDiv.innerHTML = `<strong>You:</strong> ${text}`;
            chatMessages.appendChild(userDiv);
        } else if (log.startsWith("Agent Consultant: ")) {
            const text = log.substring("Agent Consultant: ".length);
            const agentDiv = document.createElement("div");
            agentDiv.className = "chat-message agent";
            
            // Format markdown text to simple HTML bold/italics/newlines
            let formatted = text
                .replace(/\n/g, '<br>')
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/\*(.*?)\*/g, '<em>$1</em>');
            agentDiv.innerHTML = `<strong>Agent Consultant:</strong> ${formatted}`;
            chatMessages.appendChild(agentDiv);
        }
    });

    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function sendChatMessage() {
    const chatInput = document.getElementById("chat-input");
    const chatMessages = document.getElementById("chat-messages");
    const btnSendChat = document.getElementById("btn-send-chat");
    if (!chatInput || !chatMessages || !btnSendChat) return;

    const messageText = chatInput.value.trim();
    if (!messageText) return;

    if (!activeTaskId) {
        alert("Please select or launch an active analysis session first to chat with the agent.");
        return;
    }

    // Append user message immediately to UI
    const userDiv = document.createElement("div");
    userDiv.className = "chat-message user";
    userDiv.innerHTML = `<strong>You:</strong> ${messageText}`;
    chatMessages.appendChild(userDiv);
    chatInput.value = "";
    chatMessages.scrollTop = chatMessages.scrollHeight;

    // Add loading thinking indicator
    const loadingDiv = document.createElement("div");
    loadingDiv.className = "chat-message agent loading-msg";
    loadingDiv.innerHTML = `<strong>Agent Consultant:</strong> Thinking...`;
    chatMessages.appendChild(loadingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    // Disable input controls during query
    chatInput.disabled = true;
    btnSendChat.disabled = true;

    try {
        const res = await fetch(`/analyze/${activeTaskId}/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: messageText })
        });
        
        if (!res.ok) {
            throw new Error(`Server returned status ${res.status}`);
        }
        
        const data = await res.json();
        
        // Remove loading state
        loadingDiv.remove();

        const agentDiv = document.createElement("div");
        agentDiv.className = "chat-message agent";
        
        let formatted = data.reply
            .replace(/\n/g, '<br>')
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>');
            
        agentDiv.innerHTML = `<strong>Agent Consultant:</strong> ${formatted}`;
        chatMessages.appendChild(agentDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        
        // Re-enable controls
        chatInput.disabled = false;
        btnSendChat.disabled = false;
        chatInput.focus();
        
        // Sync full status logs after chat updates
        pollStatusOnce();
    } catch (e) {
        loadingDiv.remove();
        
        const errorDiv = document.createElement("div");
        errorDiv.className = "chat-message agent";
        errorDiv.style.color = "var(--color-danger)";
        errorDiv.innerHTML = `<strong>Agent Consultant:</strong> Failed to fetch reply: ${e.message}`;
        chatMessages.appendChild(errorDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        
        chatInput.disabled = false;
        btnSendChat.disabled = false;
    }
}

// Console resize controller
function initConsoleResizer() {
    const consoleEl = document.getElementById("live-console");
    const handle = document.getElementById("console-resize-handle");
    if (!consoleEl || !handle) return;

    let startY = 0;
    let startHeight = 0;

    function onMouseDown(e) {
        e.preventDefault();
        startY = e.clientY;
        startHeight = consoleEl.offsetHeight;
        
        consoleEl.classList.add("resizing");
        
        document.addEventListener("mousemove", onMouseMove);
        document.addEventListener("mouseup", onMouseUp);
    }

    function onMouseMove(e) {
        const deltaY = startY - e.clientY;
        const newHeight = startHeight + deltaY;
        
        // Safety bounds constraint checks
        if (newHeight >= 38 && newHeight <= 600) {
            consoleEl.style.height = `${newHeight}px`;
            
            if (newHeight > 45) {
                consoleEl.classList.remove("minimized");
                const toggleBtn = document.getElementById("btn-toggle-console");
                if (toggleBtn) toggleBtn.textContent = "Minimize";
            } else {
                consoleEl.classList.add("minimized");
                const toggleBtn = document.getElementById("btn-toggle-console");
                if (toggleBtn) toggleBtn.textContent = "Maximize";
            }
        }
    }

    function onMouseUp() {
        consoleEl.classList.remove("resizing");
        document.removeEventListener("mousemove", onMouseMove);
        document.removeEventListener("mouseup", onMouseUp);
    }

    handle.addEventListener("mousedown", onMouseDown);
}

// ==========================================================================
// MCF UI/UX Enhancement Helper Functions
// ==========================================================================

function drawCorrectionLoopLine() {
    const svg = document.getElementById("correction-loop-line");
    const path = document.getElementById("loop-path");
    const step3 = document.getElementById("wizard-step-3");
    const step7 = document.getElementById("wizard-step-7");
    const pipeline = document.querySelector(".wizard-pipeline-container");
    
    if (svg && path && step3 && step7 && pipeline) {
        if (currentStatus === "CORRECTION_LOOP") {
            svg.style.display = "block";
            
            // Get positions relative to pipeline container
            const pipelineRect = pipeline.getBoundingClientRect();
            const rect3 = step3.getBoundingClientRect();
            const rect7 = step7.getBoundingClientRect();
            
            // Calculate coordinates relative to pipeline top-left
            const x3 = (rect3.left + rect3.right) / 2 - pipelineRect.left;
            const y3 = rect3.bottom - pipelineRect.top + 6; // adjust slight offset to curve perfectly under step nodes
            
            const x7 = (rect7.left + rect7.right) / 2 - pipelineRect.left;
            const y7 = rect7.bottom - pipelineRect.top + 6;
            
            // Draw a nice curved line looping below the progress bar
            const curveHeight = 35; // How deep the loop curves under
            const pathData = `M ${x7},${y7} C ${x7},${y7 + curveHeight} ${x3},${y3 + curveHeight} ${x3},${y3}`;
            
            path.setAttribute("d", pathData);
        } else {
            svg.style.display = "none";
        }
    }
}

// Add window resize listener to keep loop line synchronized
window.addEventListener("resize", drawCorrectionLoopLine);

function getActiveAgentString(logs) {
    let activeAgent = "Product Manager Agent"; // Default starting node
    if (logs && logs.length > 0) {
        for (let i = logs.length - 1; i >= 0; i--) {
            const log = logs[i];
            if (log.startsWith("System Architect: Scanning") || log.startsWith("System Architect: Performing") || log.startsWith("System Architect: Code impact")) {
                return "System Architect Agent";
            }
            if (log.startsWith("Delivery Lead: Retrieval") || log.startsWith("Delivery Lead: Calculating") || log.startsWith("Delivery Lead: Effort and Risk")) {
                return "Delivery Lead Agent";
            }
            if (log.startsWith("Tech Lead: Fetching") || log.startsWith("Tech Lead: Deconstructing") || log.startsWith("Tech Lead: Backlog construction")) {
                return "Tech Lead Agent";
            }
            if (log.startsWith("Quality Critic: Running") || log.startsWith("Quality Critic: Compliance audit") || log.startsWith("Quality Critic: Rerouting")) {
                return "Quality Critic Agent";
            }
            if (log.startsWith("Product Manager: Analyzing") || log.startsWith("Product Manager: Incorporating") || log.startsWith("Product Manager: PM Agent")) {
                return "Product Manager Agent";
            }
        }
    }
    return activeAgent;
}

function updateLoaderTimeline(status, logs) {
    if (status !== "PROCESSING") return;
    loaderText.textContent = "Thinking...";
}
