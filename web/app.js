const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const sections = {
    upload: $("#upload-section"),
    processing: $("#processing-section"),
    editor: $("#editor-section"),
    rendering: $("#rendering-section"),
    done: $("#done-section"),
    error: $("#error-section"),
};

const state = { projectId: null, segments: [], status: "upload" };

// ---- Section management ----

function showSection(name) {
    Object.values(sections).forEach((s) => s.classList.add("hidden"));
    sections[name].classList.remove("hidden");
    state.status = name;
}

function showError(msg) {
    $("#error-message").textContent = msg;
    showSection("error");
}

// ---- API ----

async function api(method, path, body = null) {
    const opts = { method };
    if (body instanceof FormData) {
        opts.body = body;
    } else if (body) {
        opts.headers = { "Content-Type": "application/json" };
        opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erro desconhecido");
    return data;
}

// ---- Style helpers ----

function getStyleConfig() {
    const langStyles = {};
    $$(".lang-style-row").forEach((row) => {
        const lang = row.dataset.lang;
        langStyles[lang] = {
            sizePct: parseFloat(row.querySelector(".lang-size").value) || 5,
            pos: parseFloat(row.querySelector(".lang-pos").value) || 15,
            color: row.querySelector(".lang-color").value,
        };
    });

    return {
        fontName: $("#font-select").value,
        fontWeight: $("#font-weight").value,
        outlineWidth: parseFloat($("#outline-width").value) || 2.5,
        boxEnabled: $("#box-enabled").checked,
        boxOpacity: parseFloat($("#box-opacity").value) || 0.6,
        boxColor: $("#box-color").value,
        textAlign: $("#text-align").value,
        uppercase: $("#uppercase-toggle").checked,
        minDuration: parseFloat($("#min-duration").value) || 0.3,
        animation: $("#animation-type").value,
        langStyles,
    };
}

function wrapText(text, maxChars = 25) {
    if (text.length <= maxChars) return text;
    const words = text.split(" ");
    const lines = [];
    let current = "";
    for (const word of words) {
        if (current && (current + " " + word).length > maxChars) {
            lines.push(current);
            current = word;
            if (lines.length >= 2) break;
        } else {
            current = current ? current + " " + word : word;
        }
    }
    if (current && lines.length < 2) lines.push(current);
    return lines.join("\n");
}

// ---- Upload ----

const dropZone = $("#drop-zone");
const fileInput = $("#file-input");

dropZone.addEventListener("click", () => fileInput.click());
dropZone.addEventListener("dragover", (e) => { e.preventDefault(); dropZone.classList.add("dragover"); });
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
});
fileInput.addEventListener("change", () => { if (fileInput.files[0]) handleFile(fileInput.files[0]); });

async function handleFile(file) {
    showSection("processing");
    $("#processing-text").textContent = "Enviando vídeo...";
    try {
        const formData = new FormData();
        formData.append("file", file);
        const uploadRes = await api("POST", "/api/upload", formData);
        state.projectId = uploadRes.project_id;

        $("#processing-text").textContent = "Transcrevendo áudio (pode levar alguns minutos)...";
        await api("POST", `/api/transcribe/${state.projectId}`);

        $("#processing-text").textContent = "Traduzindo para inglês e mandarim...";
        const translateRes = await api("POST", `/api/translate/${state.projectId}`);

        state.segments = translateRes.segments;
        enforceMinDuration();
        openEditor();
    } catch (err) {
        showError(err.message);
    }
}

// ---- Min duration enforcement ----

function enforceMinDuration() {
    const minDur = getStyleConfig().minDuration;
    state.segments.forEach((seg) => {
        if (seg.end - seg.start < minDur) seg.end = seg.start + minDur;
    });
}

// ---- Editor ----

function openEditor() {
    const video = $("#video-player");
    video.src = `/api/video/${state.projectId}`;
    video.load();
    renderSegments();
    showSection("editor");
    // Show first segment preview immediately
    setTimeout(() => updatePreview(true), 100);
}

function renderSegments() {
    const list = $("#segments-list");
    list.innerHTML = "";

    state.segments.forEach((seg, i) => {
        const card = document.createElement("div");
        card.className = "segment-card";
        card.dataset.index = i;

        card.innerHTML = `
            <div class="segment-header">
                <input type="text" class="time-start" value="${formatTime(seg.start)}" data-field="start">
                <span>→</span>
                <input type="text" class="time-end" value="${formatTime(seg.end)}" data-field="end">
                <div class="segment-actions">
                    <button class="seg-btn split" title="Dividir">✂</button>
                    <button class="seg-btn merge" title="Juntar com próximo">⊕</button>
                    <button class="seg-btn delete" title="Deletar">✕</button>
                </div>
            </div>
            <div class="segment-lang">
                <span class="lang-tag pt">PT</span>
                <textarea class="seg-text" data-lang="text_pt" rows="1">${escapeHtml(seg.text_pt)}</textarea>
            </div>
            <div class="segment-lang">
                <span class="lang-tag en">EN</span>
                <textarea class="seg-text" data-lang="text_en" rows="1">${escapeHtml(seg.text_en)}</textarea>
            </div>
            <div class="segment-lang">
                <span class="lang-tag zh">ZH</span>
                <textarea class="seg-text" data-lang="text_zh" rows="1">${escapeHtml(seg.text_zh)}</textarea>
            </div>
        `;

        card.addEventListener("click", (e) => {
            if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "BUTTON") return;
            const video = $("#video-player");
            video.currentTime = seg.start;
            video.play();
        });

        card.querySelectorAll(".seg-text").forEach((ta) => {
            autoGrow(ta);
            ta.addEventListener("input", () => {
                autoGrow(ta);
                state.segments[i][ta.dataset.lang] = ta.value;
                updatePreview(true);
            });
        });

        card.querySelectorAll(".time-start, .time-end").forEach((inp) => {
            inp.addEventListener("change", () => {
                const seconds = parseTime(inp.value);
                if (seconds !== null) {
                    state.segments[i][inp.dataset.field] = seconds;
                    inp.value = formatTime(seconds);
                }
            });
        });

        card.querySelector(".split").addEventListener("click", () => splitSegment(i));
        card.querySelector(".merge").addEventListener("click", () => mergeSegment(i));
        card.querySelector(".delete").addEventListener("click", () => deleteSegment(i));

        list.appendChild(card);
    });
}

// ---- Segment editing ----

function splitSegment(i) {
    const seg = state.segments[i];
    const mid = (seg.start + seg.end) / 2;
    const a = { ...seg, end: mid };
    const b = { ...seg, start: mid };
    state.segments.splice(i, 1, a, b);
    renderSegments();
}

function mergeSegment(i) {
    if (i >= state.segments.length - 1) return;
    const a = state.segments[i];
    const b = state.segments[i + 1];
    const merged = {
        start: a.start,
        end: b.end,
        text_pt: (a.text_pt + " " + b.text_pt).trim(),
        text_en: (a.text_en + " " + b.text_en).trim(),
        text_zh: (a.text_zh + " " + b.text_zh).trim(),
    };
    state.segments.splice(i, 2, merged);
    renderSegments();
}

function deleteSegment(i) {
    state.segments.splice(i, 1);
    renderSegments();
}

function autoGrow(ta) {
    ta.style.height = "auto";
    ta.style.height = ta.scrollHeight + "px";
}

// ---- Time helpers ----

function formatTime(seconds) {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    const whole = Math.floor(s);
    const cs = Math.round((s - whole) * 100);
    return `${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}.${String(cs).padStart(2, "0")}`;
}

function parseTime(str) {
    const match = str.match(/^(\d+):(\d+)\.(\d+)$/);
    if (!match) return null;
    return parseInt(match[1]) * 60 + parseInt(match[2]) + parseInt(match[3]) / 100;
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text || "";
    return div.innerHTML;
}

// ---- WYSIWYG subtitle preview ----

const video = $("#video-player");
let lastSegId = null;

function renderSubtitleLine(text, lang, style) {
    const line = document.createElement("div");
    line.className = "sub-line";

    const ls = style.langStyles[lang] || { sizePct: 5, pos: 15, color: "#FFFFFF" };

    let displayText = wrapText(text);
    if (style.uppercase) displayText = displayText.toUpperCase();
    line.textContent = displayText;

    const wrapperHeight = $(".video-wrapper")?.offsetHeight || 600;
    const fontPx = Math.max(8, wrapperHeight * ls.sizePct / 100);

    line.style.fontFamily = lang === "zh"
        ? '"Noto Sans CJK SC", "Microsoft YaHei", sans-serif'
        : `"${style.fontName}", sans-serif`;
    line.style.fontSize = fontPx + "px";
    line.style.fontWeight = style.fontWeight;
    line.style.color = ls.color;
    line.style.textAlign = style.textAlign;

    // Position independently
    line.style.bottom = ls.pos + "%";

    if (style.boxEnabled) {
        const r = parseInt(style.boxColor.slice(1, 3), 16);
        const g = parseInt(style.boxColor.slice(3, 5), 16);
        const b = parseInt(style.boxColor.slice(5, 7), 16);
        line.style.backgroundColor = `rgba(${r},${g},${b},${style.boxOpacity})`;
        line.style.padding = "2px 10px";
        line.style.borderRadius = "3px";
        line.style.textShadow = "none";
    } else {
        const ow = Math.max(1, fontPx * 0.03 * style.outlineWidth);
        line.style.textShadow = [
            `${ow}px ${ow}px ${ow}px rgba(0,0,0,0.95)`,
            `${-ow}px ${-ow}px ${ow}px rgba(0,0,0,0.95)`,
            `${ow}px ${-ow}px ${ow}px rgba(0,0,0,0.95)`,
            `${-ow}px ${ow}px ${ow}px rgba(0,0,0,0.95)`,
            `0 0 ${ow * 2}px rgba(0,0,0,0.7)`,
        ].join(", ");
        line.style.backgroundColor = "transparent";
    }

    if (style.animation !== "none") {
        line.classList.add(style.animation === "fade" ? "fade-in" : "pop-in");
    }

    return line;
}

function updatePreview(force = false) {
    const t = video.currentTime || 0;
    const overlay = $("#subtitle-overlay");
    const style = getStyleConfig();

    const activeLangs = getSelectedLanguages();
    const langKeys = { pt: "text_pt", en: "text_en", zh: "text_zh" };
    const stackOrder = ["zh", "pt", "en"];

    // Find segment at current time, or first segment if paused at 0
    let activeSeg = state.segments.find((s) => t >= s.start && t <= s.end);
    if (!activeSeg && state.segments.length > 0 && t === 0) {
        activeSeg = state.segments[0];
    }

    const segId = activeSeg
        ? activeSeg.start + ":" + activeSeg.end + ":" + activeLangs.join(",")
          + ":" + (activeSeg.text_pt || "") + (activeSeg.text_en || "") + (activeSeg.text_zh || "")
        : null;

    $$(".segment-card").forEach((card) => {
        const idx = parseInt(card.dataset.index);
        card.classList.toggle("active", activeSeg === state.segments[idx]);
    });

    if (!force && segId === lastSegId) return;
    lastSegId = force ? null : segId;
    overlay.innerHTML = "";

    if (!activeSeg) return;

    const ordered = stackOrder.filter((l) => activeLangs.includes(l));
    ordered.forEach((lang) => {
        const text = activeSeg[langKeys[lang]];
        if (!text) return;
        overlay.appendChild(renderSubtitleLine(text, lang, style));
    });
}

video.addEventListener("timeupdate", () => updatePreview());

// ---- Language selection ----

function getSelectedLanguages() {
    const langs = [];
    if ($("#lang-pt").checked) langs.push("pt");
    if ($("#lang-en").checked) langs.push("en");
    if ($("#lang-zh").checked) langs.push("zh");
    return langs;
}

// ---- Style panel toggle ----

$("#style-toggle").addEventListener("click", () => {
    $(".style-panel").classList.toggle("collapsed");
});

// ---- Toolbar controls — all trigger instant preview ----

$("#outline-width").addEventListener("input", (e) => { $("#outline-label").textContent = e.target.value; updatePreview(true); });
$("#box-enabled").addEventListener("change", (e) => {
    $("#box-opacity").disabled = !e.target.checked;
    $("#box-color").disabled = !e.target.checked;
    updatePreview(true);
});
$("#box-opacity").addEventListener("input", (e) => { $("#box-opacity-label").textContent = e.target.value; updatePreview(true); });
$("#min-duration").addEventListener("input", (e) => { $("#duration-label").textContent = e.target.value + "s"; });

// Per-language controls → update labels + preview
$$(".lang-style-row .lang-size").forEach((el) => {
    el.addEventListener("input", () => {
        el.closest(".lang-style-row").querySelector(".lang-size-label").textContent = el.value + "%";
        updatePreview(true);
    });
});
$$(".lang-style-row .lang-pos").forEach((el) => {
    el.addEventListener("input", () => {
        el.closest(".lang-style-row").querySelector(".lang-pos-label").textContent = el.value + "%";
        updatePreview(true);
    });
});

// Any style control change → instant preview
$$(".style-row input, .style-row select, .lang-style-row input").forEach((el) => {
    el.addEventListener("change", () => updatePreview(true));
    el.addEventListener("input", () => updatePreview(true));
});

// ---- Actions ----

$("#btn-retranscribe").addEventListener("click", async () => {
    showSection("processing");
    $("#processing-text").textContent = "Retranscrevendo áudio...";
    try {
        await api("POST", `/api/transcribe/${state.projectId}`);
        $("#processing-text").textContent = "Retraduzindo...";
        const translateRes = await api("POST", `/api/translate/${state.projectId}`);
        state.segments = translateRes.segments;
        enforceMinDuration();
        openEditor();
    } catch (err) { showError(err.message); }
});

$("#btn-retranslate").addEventListener("click", async () => {
    showSection("processing");
    $("#processing-text").textContent = "Retraduzindo...";
    try {
        await api("PUT", `/api/project/${state.projectId}`, { segments: state.segments });
        const res = await api("POST", `/api/translate/${state.projectId}`);
        state.segments = res.segments;
        openEditor();
    } catch (err) { showError(err.message); }
});

$("#btn-export").addEventListener("click", async () => {
    const languages = getSelectedLanguages();
    if (languages.length === 0) { showError("Selecione pelo menos um idioma"); return; }

    const style = getStyleConfig();

    try {
        await api("PUT", `/api/project/${state.projectId}`, { segments: state.segments });

        showSection("rendering");
        const progressEl = $("#render-progress");
        progressEl.style.animation = "none";
        progressEl.style.width = "5%";

        const renderRes = await api("POST", `/api/render/${state.projectId}`, {
            languages,
            font_name: style.fontName,
            outline_width: style.outlineWidth,
            shadow: style.outlineWidth > 0 ? 1.5 : 0,
            box_enabled: style.boxEnabled,
            box_color: style.boxColor,
            box_opacity: style.boxOpacity,
            stack_order: ["en", "pt", "zh"],
            lang_styles: style.langStyles,
        });

        progressEl.style.width = "100%";

        $("#download-link").href = renderRes.download_url;
        $("#download-ass").href = `/api/download-sub/${state.projectId}?format=ass`;
        $("#download-srt").href = `/api/download-sub/${state.projectId}?format=srt`;
        showSection("done");
    } catch (err) { showError(err.message); }
});

$("#btn-new").addEventListener("click", () => {
    state.projectId = null;
    state.segments = [];
    fileInput.value = "";
    showSection("upload");
});

$("#btn-error-back").addEventListener("click", () => {
    if (state.projectId && state.segments.length > 0) openEditor();
    else showSection("upload");
});

// ---- Load fonts ----

async function loadFonts() {
    try {
        const fonts = await api("GET", "/api/fonts");
        const select = $("#font-select");
        select.innerHTML = "";
        fonts.forEach((f) => {
            const opt = document.createElement("option");
            opt.value = f.name;
            opt.textContent = f.name;
            select.appendChild(opt);
        });
    } catch {}
}

// ---- Config persistence ----

let _saveTimeout = null;

function saveConfigDebounced() {
    clearTimeout(_saveTimeout);
    _saveTimeout = setTimeout(async () => {
        const config = getStyleConfig();
        // Include language checkboxes
        config.langPt = $("#lang-pt").checked;
        config.langEn = $("#lang-en").checked;
        config.langZh = $("#lang-zh").checked;
        try { await api("PUT", "/api/config", config); } catch {}
    }, 500);
}

async function loadSavedConfig() {
    try {
        const cfg = await api("GET", "/api/config");
        if (!cfg || Object.keys(cfg).length === 0) return;

        // Language checkboxes
        if (cfg.langPt !== undefined) $("#lang-pt").checked = cfg.langPt;
        if (cfg.langEn !== undefined) $("#lang-en").checked = cfg.langEn;
        if (cfg.langZh !== undefined) $("#lang-zh").checked = cfg.langZh;

        // Shared controls
        if (cfg.fontName) $("#font-select").value = cfg.fontName;
        if (cfg.fontWeight) $("#font-weight").value = cfg.fontWeight;
        if (cfg.textAlign) $("#text-align").value = cfg.textAlign;
        if (cfg.uppercase !== undefined) $("#uppercase-toggle").checked = cfg.uppercase;
        if (cfg.animation) $("#animation-type").value = cfg.animation;

        if (cfg.outlineWidth !== undefined) {
            $("#outline-width").value = cfg.outlineWidth;
            $("#outline-label").textContent = cfg.outlineWidth;
        }
        if (cfg.boxEnabled !== undefined) {
            $("#box-enabled").checked = cfg.boxEnabled;
            $("#box-opacity").disabled = !cfg.boxEnabled;
            $("#box-color").disabled = !cfg.boxEnabled;
        }
        if (cfg.boxOpacity !== undefined) {
            $("#box-opacity").value = cfg.boxOpacity;
            $("#box-opacity-label").textContent = cfg.boxOpacity;
        }
        if (cfg.boxColor) $("#box-color").value = cfg.boxColor;
        if (cfg.minDuration !== undefined) {
            $("#min-duration").value = cfg.minDuration;
            $("#duration-label").textContent = cfg.minDuration + "s";
        }

        // Per-language controls
        if (cfg.langStyles) {
            $$(".lang-style-row").forEach((row) => {
                const lang = row.dataset.lang;
                const ls = cfg.langStyles[lang];
                if (!ls) return;
                if (ls.sizePct !== undefined) {
                    row.querySelector(".lang-size").value = ls.sizePct;
                    row.querySelector(".lang-size-label").textContent = ls.sizePct + "%";
                }
                if (ls.pos !== undefined) {
                    row.querySelector(".lang-pos").value = ls.pos;
                    row.querySelector(".lang-pos-label").textContent = ls.pos + "%";
                }
                if (ls.color) row.querySelector(".lang-color").value = ls.color;
            });
        }
    } catch {}
}

// Hook auto-save to all style controls
$$(".style-row input, .style-row select, .lang-style-row input").forEach((el) => {
    el.addEventListener("change", saveConfigDebounced);
    el.addEventListener("input", saveConfigDebounced);
});
// Language checkboxes
["#lang-pt", "#lang-en", "#lang-zh"].forEach((sel) => {
    $(sel).addEventListener("change", saveConfigDebounced);
});

// Load config then fonts on startup
loadFonts().then(() => loadSavedConfig());
