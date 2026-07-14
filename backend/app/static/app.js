// Application State
const state = {
    vessels: [],
    config: {},
    stats: {},
    filters: {
        search: "",
        agency: "",
        terminal: "",
        type: ""
    },
    selectedFile: null
};

// Polling interval reference
let pollInterval = null;

// Initialize Page
document.addEventListener("DOMContentLoaded", () => {
    // Initial loads
    fetchConfig();
    fetchData();

    // Setup event listeners
    setupEventListeners();

    // Start background polling (every 10 seconds for reactive feel)
    pollInterval = setInterval(() => {
        fetchConfig();
        fetchData(false); // background fetch, don't trigger layout flashes if identical
    }, 10000);
});

// Event Listeners Configuration
function setupEventListeners() {
    // Sync Button
    document.getElementById("btn-sync").addEventListener("click", triggerSync);

    // Settings Modal Toggle
    document.getElementById("btn-settings").addEventListener("click", () => {
        openModal("modal-settings");
        renderSettings();
    });

    // Save Settings
    document.getElementById("btn-save-settings").addEventListener("click", saveSettings);

    // Filter Inputs
    document.getElementById("search-input").addEventListener("input", (e) => {
        state.filters.search = e.target.value;
        renderBoard();
    });

    document.getElementById("filter-agency").addEventListener("change", (e) => {
        state.filters.agency = e.target.value;
        renderBoard();
    });

    document.getElementById("filter-terminal").addEventListener("change", (e) => {
        state.filters.terminal = e.target.value;
        renderBoard();
    });

    document.getElementById("filter-type").addEventListener("change", (e) => {
        state.filters.type = e.target.value;
        renderBoard();
    });

    // Clear Filters
    document.getElementById("btn-clear-filters").addEventListener("click", () => {
        document.getElementById("search-input").value = "";
        document.getElementById("filter-agency").value = "";
        document.getElementById("filter-terminal").value = "";
        document.getElementById("filter-type").value = "";
        
        state.filters = { search: "", agency: "", terminal: "", type: "" };
        renderBoard();
    });

    // Drag & Drop Upload Zone
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const btnUpload = document.getElementById("btn-upload-file");
    const btnClearFile = document.getElementById("btn-clear-file");

    dropZone.addEventListener("click", () => fileInput.click());

    dropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropZone.classList.add("dragover");
    });

    dropZone.addEventListener("dragleave", () => {
        dropZone.classList.remove("dragover");
    });

    dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        if (e.dataTransfer.files.length > 0) {
            handleFileSelect(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleFileSelect(e.target.files[0]);
        }
    });

    btnClearFile.addEventListener("click", (e) => {
        e.stopPropagation(); // prevent file input click trigger
        clearFileSelection();
    });

    btnUpload.addEventListener("click", uploadSpreadsheet);
}

// Fetch Vessels and Dashboard Data
async function fetchData(forceSpinner = true) {
    if (forceSpinner && document.getElementById("btn-sync")) {
        document.getElementById("btn-sync").querySelector("i").classList.add("fa-spin");
    }

    try {
        const [vesselsRes, statsRes] = await Promise.all([
            fetch("/api/vessels"),
            fetch("/api/dashboard")
        ]);

        if (vesselsRes.ok && statsRes.ok) {
            state.vessels = await vesselsRes.json();
            state.stats = await statsRes.json();
            
            updateDashboard();
            populateFilterOptions();
            renderBoard();
        }
    } catch (err) {
        console.error("Erro ao carregar dados da API", err);
        addConsoleLog("Erro ao carregar dados da API.", "error");
    } finally {
        if (document.getElementById("btn-sync")) {
            document.getElementById("btn-sync").querySelector("i").classList.remove("fa-spin");
        }
    }
}

// Fetch System Configuration
async function fetchConfig() {
    try {
        const res = await fetch("/api/config");
        if (res.ok) {
            state.config = await res.json();
            updateSystemStatus();
        }
    } catch (err) {
        console.error("Erro ao carregar configuração do sistema", err);
    }
}

// Update System Indicators
function updateSystemStatus() {
    const dot = document.getElementById("status-dot");
    const text = document.getElementById("status-text");
    const lastSyncEl = document.getElementById("last-sync-time");

    // Clear classes
    dot.className = "pulse-dot";

    const status = state.config.status || "";
    if (status.includes("Erro")) {
        dot.classList.add("error");
        text.innerText = "Erro no Scheduler";
    } else if (status === "Sincronizando") {
        dot.classList.add("syncing");
        text.innerText = "Sincronizando...";
    } else {
        text.innerText = state.config.mock_mode ? "Gerador Simulado" : "Modo Live Conectado";
    }

    if (state.config.last_sync) {
        const lastSyncDate = new Date(state.config.last_sync);
        lastSyncEl.innerText = `Última leitura: ${formatDate(lastSyncDate)}`;
    }
}

// Update Dashboard Statistics Cards
function updateDashboard() {
    document.getElementById("val-esperados").innerText = state.stats.esperados || 0;
    document.getElementById("val-fundeados").innerText = state.stats.fundeados || 0;
    document.getElementById("val-operando").innerText = state.stats.operando || 0;
    document.getElementById("val-saidos").innerText = state.stats.saidos_hoje || 0;
    
    const waitHours = state.stats.tempo_medio_espera_horas || 0;
    document.getElementById("val-espera-media").innerText = formatHours(waitHours);
    
    const opHours = state.stats.tempo_medio_operacao_horas || 0;
    document.getElementById("val-operacao-media").innerText = formatHours(opHours);
}

// Populate Filters Dropdown Menu Options Dynamically
function populateFilterOptions() {
    const agencies = new Set();
    const terminals = new Set();
    const types = new Set();

    state.vessels.forEach(v => {
        if (v.agencia && v.agencia !== "N/A") agencies.add(v.agencia);
        if (v.terminal) terminals.add(v.terminal);
        if (v.tipo && v.tipo !== "Outros") types.add(v.tipo);
    });

    const populateSelect = (elementId, valuesSet, currentVal, defaultText) => {
        const select = document.getElementById(elementId);
        const savedVal = select.value || currentVal;
        
        select.innerHTML = `<option value="">${defaultText}</option>`;
        
        Array.from(valuesSet).sort().forEach(val => {
            const option = document.createElement("option");
            option.value = val;
            option.text = val;
            if (val === savedVal) option.selected = true;
            select.appendChild(option);
        });
    };

    populateSelect("filter-agency", agencies, state.filters.agency, "Todas Agências");
    populateSelect("filter-terminal", terminals, state.filters.terminal, "Todos Terminais");
    populateSelect("filter-type", types, state.filters.type, "Todos os Tipos");
}

// Filter and Render Ship Board
function renderBoard() {
    const listEsperados = document.getElementById("list-esperados");
    const listFundeados = document.getElementById("list-fundeados");
    const listOperando = document.getElementById("list-operando");
    const listSaidos = document.getElementById("list-saidos");

    // Clear current columns
    listEsperados.innerHTML = "";
    listFundeados.innerHTML = "";
    listOperando.innerHTML = "";
    listSaidos.innerHTML = "";

    let counts = { Esperado: 0, Fundeado: 0, Operando: 0, Saído: 0 };

    // Filter vessels
    const filtered = state.vessels.filter(v => {
        // Search text: Nome or IMO
        if (state.filters.search) {
            const searchLower = state.filters.search.toLowerCase();
            const nameMatch = v.nome && v.nome.toLowerCase().includes(searchLower);
            const imoMatch = v.imo && v.imo.includes(searchLower);
            if (!nameMatch && !imoMatch) return false;
        }

        // Dropdowns
        if (state.filters.agency && v.agencia !== state.filters.agency) return false;
        if (state.filters.terminal && v.terminal !== state.filters.terminal) return false;
        if (state.filters.type && v.tipo !== state.filters.type) return false;

        return true;
    });

    // Populate columns
    filtered.forEach(v => {
        counts[v.situacao] = (counts[v.situacao] || 0) + 1;
        const card = createVesselCard(v);
        
        if (v.situacao === "Esperado") {
            listEsperados.appendChild(card);
        } else if (v.situacao === "Fundeado") {
            listFundeados.appendChild(card);
        } else if (v.situacao === "Operando") {
            listOperando.appendChild(card);
        } else if (v.situacao === "Saído") {
            listSaidos.appendChild(card);
        }
    });

    // Update headers count badges
    document.getElementById("count-esperados").innerText = counts.Esperado;
    document.getElementById("count-fundeados").innerText = counts.Fundeado;
    document.getElementById("count-operando").innerText = counts.Operando;
    document.getElementById("count-saidos").innerText = counts.Saído;

    // Render empty messages if needed
    checkEmptyColumn(listEsperados, "Nenhum navio esperado.");
    checkEmptyColumn(listFundeados, "Nenhum navio fundeado.");
    checkEmptyColumn(listOperando, "Nenhum navio operando.");
    checkEmptyColumn(listSaidos, "Nenhum navio saiu recentemente.");

    // Update lucide icons in cards
    lucide.createIcons();
}

function checkEmptyColumn(container, message) {
    if (container.children.length === 0) {
        const empty = document.createElement("div");
        empty.className = "empty-column-msg";
        empty.style.textAlign = "center";
        empty.style.padding = "24px 0";
        empty.style.color = "var(--text-muted)";
        empty.style.fontSize = "12px";
        empty.innerText = message;
        container.appendChild(empty);
    }
}

// Generate Vessel Card Markup
function createVesselCard(v) {
    const card = document.createElement("div");
    card.className = "vessel-card";
    card.addEventListener("click", () => openVesselDetails(v.imo));

    // Dynamic contents depending on columns
    let footerInfo = "";
    
    if (v.situacao === "Esperado") {
        const etaText = v.eta ? formatDateShort(new Date(v.eta)) : "Não informado";
        footerInfo = `<span>Previsão:</span> <span class="time-highlight">${etaText}</span>`;
    } else if (v.situacao === "Fundeado") {
        const durationText = getDurationText(v.ata);
        footerInfo = `<span>Fundeado há:</span> <span class="time-highlight">${durationText}</span>`;
    } else if (v.situacao === "Operando") {
        const durationText = getDurationText(v.ata); // ata represents arrival/operation start in operation
        footerInfo = `<span>Atracado há:</span> <span class="time-highlight">${durationText}</span>`;
    } else if (v.situacao === "Saído") {
        const durationText = getDurationText(v.ata, v.atd);
        footerInfo = `<span>No porto:</span> <span class="time-highlight">${durationText}</span>`;
    }

    card.innerHTML = `
        <div class="card-title-row">
            <span class="vessel-name">${v.nome}</span>
            <span class="vessel-badge">${v.tipo || "Geral"}</span>
        </div>
        <div class="vessel-imo">IMO: ${v.imo}</div>
        
        <div class="card-details">
            <div class="detail-row">
                <span>Agência</span>
                <span>${v.agencia || "Wilson Sons"}</span>
            </div>
            <div class="detail-row">
                <span>Terminal</span>
                <span>${v.terminal || "Porto Novo"}</span>
            </div>
            ${v.situacao === "Operando" ? `
            <div class="detail-row" style="grid-column: span 2;">
                <span>Berço / Operação</span>
                <span>${v.berco || "Berço 1"} (${v.operacao || "Carga"})</span>
            </div>
            ` : `
            <div class="detail-row">
                <span>Berço</span>
                <span>${v.berco || "N/A"}</span>
            </div>
            `}
        </div>
        
        <div class="card-footer-info">
            ${footerInfo}
            <i data-lucide="chevron-right" style="width:14px; height:14px; color:var(--text-muted);"></i>
        </div>
    `;

    return card;
}

// Open Vessel details (with full timeline)
async function openVesselDetails(imo) {
    try {
        const res = await fetch(`/api/vessels/${imo}`);
        if (res.ok) {
            const v = await res.json();
            
            // Populate Modal headers
            document.getElementById("modal-ship-name").innerText = v.nome;
            document.getElementById("modal-ship-imo").innerText = `IMO: ${v.imo}`;
            document.getElementById("modal-ship-status").innerText = v.situacao;
            document.getElementById("modal-ship-agency").innerText = v.agencia || "N/A";
            document.getElementById("modal-ship-terminal").innerText = v.terminal || "N/A";
            document.getElementById("modal-ship-berth").innerText = v.berco || "N/A";
            document.getElementById("modal-ship-type").innerText = v.tipo || "Outros";
            document.getElementById("modal-ship-op").innerText = v.operacao || "Carga/Descarga";
            
            document.getElementById("modal-ship-eta").innerText = v.eta ? formatDate(new Date(v.eta)) : "N/A";
            document.getElementById("modal-ship-ata").innerText = v.ata ? formatDate(new Date(v.ata)) : "N/A";
            
            const atdWrapper = document.getElementById("modal-ship-atd-wrapper");
            if (v.situacao === "Saído") {
                atdWrapper.style.display = "flex";
                document.getElementById("modal-ship-atd").innerText = v.atd ? formatDate(new Date(v.atd)) : "N/A";
            } else {
                atdWrapper.style.display = "none";
            }

            // Render Timeline
            const timelineContainer = document.getElementById("ship-timeline");
            timelineContainer.innerHTML = "";

            if (v.eventos && v.eventos.length > 0) {
                // Sort events newest first
                v.eventos.sort((a,b) => new Date(b.data_hora) - new Date(a.data_hora));
                
                v.eventos.forEach(evt => {
                    const item = document.createElement("div");
                    item.className = "timeline-item";
                    item.innerHTML = `
                        <div class="timeline-dot"></div>
                        <div class="timeline-header">
                            <span class="timeline-event-name">${evt.evento}</span>
                            <span class="timeline-time">${formatDate(new Date(evt.data_hora))}</span>
                        </div>
                        <div class="timeline-obs">${evt.observacao || "Sem observações registradas."}</div>
                    `;
                    timelineContainer.appendChild(item);
                });
            } else {
                timelineContainer.innerHTML = `<div style="color:var(--text-muted); font-size:12px;">Nenhum evento registrado no histórico para esta embarcação.</div>`;
            }

            openModal("modal-detail");
        }
    } catch (err) {
        console.error("Erro ao buscar detalhes do navio", err);
    }
}

// Trigger Manual Sync
async function triggerSync() {
    const btn = document.getElementById("btn-sync");
    btn.disabled = true;
    const icon = btn.querySelector("i");
    icon.classList.add("fa-spin");
    
    addConsoleLog("Iniciando sincronização forçada...", "info");

    try {
        const res = await fetch("/api/sync", { method: "POST" });
        if (res.ok) {
            const data = await res.json();
            const stats = data.stats;
            addConsoleLog(`Sincronização completa. Inseridos: ${stats.inserted}, Atualizados: ${stats.updated}, Saídas: ${stats.departed}, Filtrados: ${stats.ignored_old}.`, "success");
            fetchData();
            fetchConfig();
        } else {
            const errData = await res.json();
            addConsoleLog(`Falha na sincronização: ${errData.detail || "Erro desconhecido"}`, "error");
        }
    } catch (err) {
        console.error("Erro ao disparar sincronização manual", err);
        addConsoleLog("Erro de rede ao disparar sincronização.", "error");
    } finally {
        btn.disabled = false;
        icon.classList.remove("fa-spin");
    }
}

// Render Settings Inputs
function renderSettings() {
    document.getElementById("setting-interval").value = state.config.sync_interval_minutes || 30;
    document.getElementById("setting-mock-mode").checked = state.config.mock_mode;
    loadScraperLogs();
}

// Save Settings Config
async function saveSettings() {
    const interval = parseInt(document.getElementById("setting-interval").value);
    const mockMode = document.getElementById("setting-mock-mode").checked;

    if (isNaN(interval) || interval < 5) {
        alert("O intervalo mínimo de sincronização é 5 minutos.");
        return;
    }

    try {
        const res = await fetch("/api/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                sync_interval_minutes: interval,
                mock_mode: mockMode
            })
        });

        if (res.ok) {
            state.config = await res.json();
            addConsoleLog("Configurações atualizadas no servidor.", "success");
            closeModal("modal-settings");
            updateSystemStatus();
        } else {
            alert("Erro ao salvar configurações.");
        }
    } catch (err) {
        console.error("Erro ao salvar configuração", err);
    }
}

// Handle spreadsheet selection
function handleFileSelect(file) {
    state.selectedFile = file;
    document.getElementById("filename-text").innerText = file.name;
    document.getElementById("selected-file-info").style.display = "flex";
    document.getElementById("btn-upload-file").removeAttribute("disabled");
}

function clearFileSelection() {
    state.selectedFile = null;
    document.getElementById("file-input").value = "";
    document.getElementById("selected-file-info").style.display = "none";
    document.getElementById("btn-upload-file").setAttribute("disabled", "true");
}

// Upload Spreadsheet and parse
async function uploadSpreadsheet() {
    if (!state.selectedFile) return;

    const btn = document.getElementById("btn-upload-file");
    btn.disabled = true;
    btn.querySelector("span").innerText = "Processando planilha...";
    addConsoleLog(`Iniciando importação do arquivo '${state.selectedFile.name}'...`, "info");

    const formData = new FormData();
    formData.append("file", state.selectedFile);

    try {
        const res = await fetch("/api/import", {
            method: "POST",
            body: formData
        });

        if (res.ok) {
            const data = await res.json();
            const stats = data.stats;
            addConsoleLog(`Importação de planilha concluída! Inseridos: ${stats.inserted}, Atualizados: ${stats.updated}, Saídas: ${stats.departed}, Filtrados: ${stats.ignored_old}.`, "success");
            
            clearFileSelection();
            closeModal("modal-settings");
            fetchData();
            fetchConfig();
        } else {
            const err = await res.json();
            addConsoleLog(`Erro ao importar planilha: ${err.detail || "Erro desconhecido."}`, "error");
            alert(`Falha na importação: ${err.detail || "Verifique o formato da planilha."}`);
        }
    } catch (err) {
        console.error("Erro na importação de arquivo", err);
        addConsoleLog("Erro de rede durante upload da planilha.", "error");
    } finally {
        btn.disabled = false;
        btn.querySelector("span").innerText = "Processar e Importar Planilha";
    }
}

// Load sync logs from database events to settings console
async function loadScraperLogs() {
    try {
        const res = await fetch("/api/events?limit=25");
        if (res.ok) {
            const events = await res.json();
            const consoleEl = document.getElementById("log-console");
            consoleEl.innerHTML = "";

            if (events.length === 0) {
                consoleEl.innerHTML = `<div style="color:var(--text-muted)">Sem registros recentes.</div>`;
                return;
            }

            events.forEach(e => {
                const entry = document.createElement("div");
                entry.className = "log-entry";
                
                let typeClass = "info";
                if (e.evento === "Cadastro") typeClass = "success";
                if (e.evento === "Saída") typeClass = "error";
                
                const time = new Date(e.data_hora).toLocaleTimeString();
                entry.innerHTML = `
                    <span class="log-time">[${time}]</span>
                    <span class="log-msg ${typeClass}">${e.evento} IMO ${e.imo}: ${e.observacao}</span>
                `;
                consoleEl.appendChild(entry);
            });
        }
    } catch (err) {
        console.error("Erro ao carregar log-console", err);
    }
}

// Helper Console Logging
function addConsoleLog(msg, type = "info") {
    const consoleEl = document.getElementById("log-console");
    if (!consoleEl) return;
    
    // Clear initial empty msg if present
    if (consoleEl.innerText.includes("Sem registros")) {
        consoleEl.innerHTML = "";
    }

    const entry = document.createElement("div");
    entry.className = "log-entry";
    const time = new Date().toLocaleTimeString();
    entry.innerHTML = `
        <span class="log-time">[${time}]</span>
        <span class="log-msg ${type}">${msg}</span>
    `;
    consoleEl.insertBefore(entry, consoleEl.firstChild);
}

// Modal Helpers
function openModal(id) {
    document.getElementById(id).classList.add("active");
}

function closeModal(id) {
    document.getElementById(id).classList.remove("active");
    if (id === "modal-settings") {
        clearFileSelection();
    }
}

// Utility Formatter Helpers
function formatDate(date) {
    if (!date || isNaN(date.getTime())) return "N/A";
    const d = date.getDate().toString().padStart(2, '0');
    const m = (date.getMonth() + 1).toString().padStart(2, '0');
    const y = date.getFullYear();
    const hr = date.getHours().toString().padStart(2, '0');
    const min = date.getMinutes().toString().padStart(2, '0');
    return `${d}/${m}/${y} ${hr}:${min}`;
}

function formatDateShort(date) {
    if (!date || isNaN(date.getTime())) return "N/A";
    const d = date.getDate().toString().padStart(2, '0');
    const m = (date.getMonth() + 1).toString().padStart(2, '0');
    const hr = date.getHours().toString().padStart(2, '0');
    const min = date.getMinutes().toString().padStart(2, '0');
    return `${d}/${m} ${hr}:${min}`;
}

function formatHours(hours) {
    if (hours === 0) return "0h";
    const rounded = Math.round(hours);
    const d = Math.floor(rounded / 24);
    const h = rounded % 24;
    
    if (d > 0) {
        return `${d}d ${h}h`;
    }
    return `${h}h`;
}

function getDurationText(dateStart, dateEnd) {
    if (!dateStart) return "N/A";
    const start = new Date(dateStart);
    const end = dateEnd ? new Date(dateEnd) : new Date();
    const diffMs = end - start;
    if (diffMs < 0) return "0h";
    const diffHrs = Math.floor(diffMs / 3600000);
    const days = Math.floor(diffHrs / 24);
    const hours = diffHrs % 24;
    if (days > 0) {
        return `${days}d ${hours}h`;
    }
    return `${hours}h`;
}
