const app = document.querySelector("#app");
const title = document.querySelector("#page-title");
const actions = document.querySelector("#top-actions");
const modal = document.querySelector("#modal");
const modalContent = document.querySelector("#modal-content");

let state = {
  view: "projects",
  projects: [],
  assets: [],
  presets: [],
  currentProject: null,
  tab: "overview",
  poll: null,
};

const checklist = [
  "Audio source/license noted",
  "No copyrighted music used",
  "At least 2 layers or one original generated layer",
  "Theme is specific, not generic",
  "Title is not misleading",
  "Description explains originality/use case",
  "Visual source/license noted",
  "Duration selected intentionally",
  "Preview checked by user",
];

const api = async (url, options = {}) => {
  const response = await fetch(url, {
    headers: options.body instanceof FormData ? {} : { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let detail = await response.text();
    try {
      detail = JSON.parse(detail).detail || detail;
    } catch (_) {}
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return response.json();
};

const html = (strings, ...values) =>
  strings.reduce((out, str, i) => out + str + (values[i] ?? ""), "");

const escapeHtml = (value = "") =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

const fmtDuration = (seconds = 0) => {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h) return `${h}h ${m}m`;
  return `${Math.max(1, m)}m`;
};

const openModal = (content) => {
  modalContent.innerHTML = content;
  modal.showModal();
};

const closeModal = () => modal.close();

const setTop = (pageTitle, actionHtml = "") => {
  title.textContent = pageTitle;
  actions.innerHTML = actionHtml;
};

const loadHealth = async () => {
  try {
    const data = await api("/health");
    document.querySelector("#health").textContent = `FFmpeg: ${data.ffmpeg} | Storage ready`;
  } catch (error) {
    document.querySelector("#health").textContent = "Health check failed";
  }
};

const renderProjects = async () => {
  state.view = "projects";
  setTop("Projects", `<button class="btn" data-action="new-project">New Project</button>`);
  state.projects = await api("/api/projects");
  app.innerHTML = html`
    <div class="toolbar">
      <div class="row">
        <input id="search" placeholder="Search projects" />
        <select id="status-filter">
          <option value="">All status</option>
          <option>draft</option>
          <option>ready</option>
          <option>rendering</option>
          <option>rendered</option>
          <option>failed</option>
        </select>
      </div>
    </div>
    <div id="project-grid" class="grid"></div>
  `;
  drawProjectGrid(state.projects);
};

const drawProjectGrid = (projects) => {
  const grid = document.querySelector("#project-grid");
  if (!projects.length) {
    grid.innerHTML = `<div class="empty">No projects yet. Create a soundscape project to begin.</div>`;
    return;
  }
  grid.innerHTML = projects
    .map(
      (project) => html`
        <article class="card">
          <div class="row">
            <span class="pill status-${project.status}">${project.status}</span>
            <span class="pill">${fmtDuration(project.duration_seconds)}</span>
          </div>
          <div>
            <h3>${escapeHtml(project.name)}</h3>
            <p class="meta">${escapeHtml(project.theme || "No theme yet")}</p>
          </div>
          <p class="meta">${escapeHtml(project.niche)} | ${escapeHtml(project.target_use_case)} | ${escapeHtml(project.language)}</p>
          <div class="row">
            <button class="secondary" data-open-project="${project.id}">Open</button>
            <button class="ghost" data-duplicate="${project.id}">Duplicate</button>
            <button class="danger" data-delete-project="${project.id}">Delete</button>
          </div>
        </article>
      `
    )
    .join("");
};

const newProjectForm = () => {
  openModal(html`
    <h2>New Project</h2>
    <div class="form-grid">
      <label class="full">Name<input id="project-name" value="Bali Rainforest Night Ambience" /></label>
      <label class="full">Theme<input id="project-theme" value="Bali-inspired rainforest with distant thunder" /></label>
      <label>Niche<input id="project-niche" value="sleep soundscape" /></label>
      <label>Use case
        <select id="project-use">
          <option>sleep</option><option>focus</option><option>meditation</option><option>study</option><option>relax</option><option>other</option>
        </select>
      </label>
      <label>Language
        <select id="project-lang"><option>en</option><option>id</option><option>mixed</option></select>
      </label>
      <label>Duration seconds<input id="project-duration" type="number" min="10" max="28800" value="600" /></label>
    </div>
    <div class="row" style="margin-top:14px">
      <button class="btn" data-action="create-project">Create</button>
      <button class="secondary" value="close">Cancel</button>
    </div>
  `);
};

const renderProjectEditor = async (projectId) => {
  clearInterval(state.poll);
  state.currentProject = await api(`/api/projects/${projectId}`);
  setTop(state.currentProject.name, `<button class="secondary" data-action="back-projects">Projects</button><button class="btn" data-action="save-project">Save</button>`);
  const tabs = ["overview", "audio", "visual", "metadata", "render", "quality"];
  app.innerHTML = html`
    <div class="tabs">${tabs.map((tab) => `<button class="tab ${state.tab === tab ? "active" : ""}" data-tab="${tab}">${tab}</button>`).join("")}</div>
    <div id="editor"></div>
  `;
  drawEditorTab();
};

const drawEditorTab = async () => {
  const project = state.currentProject;
  const editor = document.querySelector("#editor");
  if (state.tab === "overview") {
    editor.innerHTML = html`
      <section class="panel">
        <h2>Project Overview</h2>
        <div class="form-grid">
          <label>Name<input id="edit-name" value="${escapeHtml(project.name)}" /></label>
          <label>Duration seconds<input id="edit-duration" type="number" min="10" max="28800" value="${project.duration_seconds}" /></label>
          <label>Theme<input id="edit-theme" value="${escapeHtml(project.theme)}" /></label>
          <label>Niche<input id="edit-niche" value="${escapeHtml(project.niche)}" /></label>
          <label>Use case<select id="edit-use">${["sleep", "focus", "meditation", "study", "relax", "other"].map((v) => `<option ${project.target_use_case === v ? "selected" : ""}>${v}</option>`)}</select></label>
          <label>Language<select id="edit-lang">${["en", "id", "mixed"].map((v) => `<option ${project.language === v ? "selected" : ""}>${v}</option>`)}</select></label>
          <label class="full">Description<textarea id="edit-description">${escapeHtml(project.description || "")}</textarea></label>
        </div>
        ${project.duration_seconds > 7200 ? `<p class="meta">Long render warning: videos above 2 hours can take significant disk space and processing time.</p>` : ""}
      </section>
    `;
  }
  if (state.tab === "audio") {
    await loadAssets();
    const audioAssets = state.assets.filter((asset) => asset.asset_type === "audio");
    editor.innerHTML = html`
      <div class="layout">
        <section class="panel stack">
          <div class="row">
            <h2 style="margin-right:auto">Audio Layers</h2>
            <button class="secondary" data-action="add-procedural">Add Noise</button>
            <button class="btn" data-action="add-layer">Add Sample</button>
          </div>
          <div class="stack">
            ${
              project.audio_layers.length
                ? project.audio_layers
                    .map(
                      (layer) => html`
                        <div class="layer">
                          <div class="row">
                            <strong>${escapeHtml(layer.name)}</strong>
                            <span class="pill">${escapeHtml(layer.layer_type)}</span>
                            <button class="danger" data-delete-layer="${layer.id}">Delete</button>
                          </div>
                          <div class="form-grid">
                            <label>Name<input data-layer-field="${layer.id}:name" value="${escapeHtml(layer.name)}" /></label>
                            <label>Volume dB<input data-layer-field="${layer.id}:volume_db" type="number" step="0.5" value="${layer.volume_db}" /></label>
                            <label>Offset seconds<input data-layer-field="${layer.id}:start_offset_seconds" type="number" step="1" value="${layer.start_offset_seconds}" /></label>
                            <label>Playback<select data-layer-field="${layer.id}:playback_mode"><option value="continuous" ${layer.playback_mode === "sparse" ? "" : "selected"}>Continuous loop</option><option value="sparse" ${layer.playback_mode === "sparse" ? "selected" : ""}>Sparse events</option></select></label>
                            <label style="display:${layer.playback_mode === "sparse" ? "block" : "none"}">Event count<input data-layer-field="${layer.id}:event_count" type="number" min="0" max="100" step="1" value="${layer.event_count ?? 3}" /></label>
                            <label style="display:${layer.playback_mode === "sparse" ? "block" : "none"}">Min event gap<input data-layer-field="${layer.id}:event_min_gap_seconds" type="number" min="0" step="30" value="${layer.event_min_gap_seconds ?? 300}" /></label>
                            <label style="display:${layer.playback_mode === "sparse" ? "block" : "none"}">Events start after<input data-layer-field="${layer.id}:event_start_after_seconds" type="number" min="0" step="30" value="${layer.event_start_after_seconds ?? 0}" /></label>
                            <label style="display:${layer.playback_mode === "sparse" ? "block" : "none"}">Events end before<input data-layer-field="${layer.id}:event_end_before_seconds" type="number" min="0" step="30" value="${layer.event_end_before_seconds ?? 0}" /></label>
                            <label>Fade in<input data-layer-field="${layer.id}:fade_in_seconds" type="number" step="1" value="${layer.fade_in_seconds}" /></label>
                            <label>Fade out<input data-layer-field="${layer.id}:fade_out_seconds" type="number" step="1" value="${layer.fade_out_seconds}" /></label>
                            <label>Loop smoothing<select data-layer-field="${layer.id}:loop_smoothing_enabled"><option value="true" ${layer.loop_smoothing_enabled ? "selected" : ""}>Yes</option><option value="false" ${layer.loop_smoothing_enabled ? "" : "selected"}>No</option></select></label>
                            <label>Overlap seconds<input data-layer-field="${layer.id}:loop_crossfade_seconds" type="number" min="0" max="30" step="0.5" value="${layer.loop_crossfade_seconds ?? 2}" /></label>
                            <label>Trim start<input data-layer-field="${layer.id}:trim_start_seconds" type="number" min="0" step="0.1" value="${layer.trim_start_seconds ?? 0}" /></label>
                            <label>Trim end<input data-layer-field="${layer.id}:trim_end_seconds" type="number" min="0" step="0.1" value="${layer.trim_end_seconds ?? 0}" /></label>
                            <label>Muted<select data-layer-field="${layer.id}:is_muted"><option value="false">No</option><option value="true" ${layer.is_muted ? "selected" : ""}>Yes</option></select></label>
                          </div>
                        </div>
                      `
                    )
                    .join("")
                : `<div class="empty">Add uploaded samples or procedural noise layers.</div>`
            }
          </div>
        </section>
        <aside class="panel stack">
          <h2>Preview</h2>
          <label>Preview seconds<input id="preview-seconds" type="number" min="5" max="300" value="60" /></label>
          <button class="btn" data-action="preview-audio">Generate Preview</button>
          <div id="preview-result"></div>
          <h3>Available Audio</h3>
          ${audioAssets.map((asset) => `<p class="meta">${escapeHtml(asset.original_file_name)} (${asset.duration_seconds ? Math.round(asset.duration_seconds) + "s" : "duration unknown"})</p>`).join("") || `<p class="meta">Upload audio in Assets first, or use procedural noise.</p>`}
        </aside>
      </div>
    `;
  }
  if (state.tab === "visual") {
    await loadAssets();
    const visual = project.visual_config || {};
    const visualAssets = state.assets.filter((asset) => ["image", "video"].includes(asset.asset_type));
    const selectedAsset = visualAssets.find((asset) => asset.id === visual.asset_id);
    const visualMode = selectedAsset && visual.mode === "dark" ? selectedAsset.asset_type : visual.mode;
    editor.innerHTML = html`
      <section class="panel">
        <h2>Visual Settings</h2>
        <div class="form-grid">
          <label>Mode
            <select id="visual-mode">
              <option value="dark" ${visualMode === "dark" ? "selected" : ""}>dark</option>
              <option value="image" ${visualMode === "image" ? "selected" : ""}>image</option>
              <option value="video" ${visualMode === "video" ? "selected" : ""}>video</option>
            </select>
          </label>
          <label>Visual asset
            <select id="visual-asset">
              <option value="">None</option>
              ${visualAssets.map((asset) => `<option value="${asset.id}" ${visual.asset_id === asset.id ? "selected" : ""}>${escapeHtml(asset.original_file_name)} (${asset.asset_type})</option>`).join("")}
            </select>
          </label>
          <label>Resolution<select id="visual-resolution">${["1920x1080", "1280x720"].map((value) => `<option ${visual.resolution === value ? "selected" : ""}>${value}</option>`).join("")}</select></label>
          <label>Slow zoom<select id="visual-zoom"><option value="false">No</option><option value="true" ${visual.slow_zoom ? "selected" : ""}>Yes</option></select></label>
        </div>
      </section>
    `;
  }
  if (state.tab === "metadata") {
    const meta = project.metadata_config || {};
    editor.innerHTML = html`
      <section class="panel stack">
        <div class="row">
          <h2 style="margin-right:auto">Metadata</h2>
          <button class="secondary" data-action="generate-metadata">Generate Metadata</button>
          <button class="btn" data-action="save-metadata">Save Metadata</button>
        </div>
        <label>Selected title<input id="meta-title" value="${escapeHtml(meta.selected_title || "")}" /></label>
        <label>Description<textarea id="meta-description">${escapeHtml(meta.description || "")}</textarea></label>
        <label>Tags<input id="meta-tags" value="${escapeHtml((meta.tags || []).join(", "))}" /></label>
        <label>Hashtags<input id="meta-hashtags" value="${escapeHtml((meta.hashtags || []).join(" "))}" /></label>
        <label>Thumbnail prompt<textarea id="meta-thumb">${escapeHtml(meta.thumbnail_prompt || "")}</textarea></label>
        <pre>${escapeHtml(JSON.stringify(meta.title_options || [], null, 2))}</pre>
      </section>
    `;
  }
  if (state.tab === "render") {
    const job = project.latest_render_job;
    editor.innerHTML = html`
      <section class="panel stack">
        <h2>Render Job</h2>
        <p class="meta">Render uses FFmpeg locally. Dark screen, static image, and video loop modes are supported.</p>
        <button class="btn" data-action="start-render">Render MP4</button>
        <div id="job-panel">${job ? jobHtml(job) : `<div class="empty">No render job yet.</div>`}</div>
      </section>
    `;
    if (job && (!["completed", "failed", "cancelled"].includes(job.status) || job.youtube_upload_status === "uploading")) startPolling(job.id);
  }
  if (state.tab === "quality") {
    const selected = new Set(project.quality_checklist || []);
    editor.innerHTML = html`
      <section class="panel">
        <h2>Quality Checklist</h2>
        <div class="checklist">
          ${checklist.map((item) => `<label><input type="checkbox" data-check="${escapeHtml(item)}" ${selected.has(item) ? "checked" : ""} /> ${escapeHtml(item)}</label>`).join("")}
        </div>
      </section>
    `;
  }
};

const jobHtml = (job) => html`
  <div class="layer">
    <div class="row">
      <span class="pill status-${job.status}">${job.status}</span>
      <strong>${escapeHtml(job.current_step)}</strong>
    </div>
    <div class="progress" style="--value:${job.progress_percent}%"><span></span></div>
    ${job.error_message ? `<p class="meta status-failed">${escapeHtml(job.error_message)}</p>` : ""}
    ${job.youtube_upload_status ? `<p class="meta">YouTube upload: ${escapeHtml(job.youtube_upload_status)}${job.youtube_video_id ? ` | <a href="https://www.youtube.com/watch?v=${escapeHtml(job.youtube_video_id)}" target="_blank" rel="noreferrer">Open video</a>` : ""}</p>` : ""}
    ${job.youtube_upload_error ? `<p class="meta status-failed">${escapeHtml(job.youtube_upload_error)}</p>` : ""}
    ${job.output_cleaned_at ? `<p class="meta">Generated output files were cleaned up after the retention window.</p>` : ""}
    <div class="row">
      ${job.output_video_path ? `<a class="btn" href="/api/render-jobs/${job.id}/download-video">Download MP4</a>` : ""}
      ${job.metadata_export_path ? `<a class="secondary" href="/api/render-jobs/${job.id}/download-metadata">Metadata</a>` : ""}
      ${job.log_path ? `<a class="ghost" href="/api/render-jobs/${job.id}/logs">Logs</a>` : ""}
    </div>
  </div>
`;

const loadAssets = async () => {
  state.assets = await api("/api/assets");
};

const renderAssets = async () => {
  state.view = "assets";
  setTop("Assets", `<button class="btn" data-action="upload-asset">Upload Asset</button>`);
  await loadAssets();
  app.innerHTML = html`
    <div class="grid">
      ${
        state.assets.length
          ? state.assets
              .map(
                (asset) => html`
                  <article class="asset">
                    <div class="row">
                      <span class="pill">${asset.asset_type}</span>
                      <span class="pill">${Math.round(asset.size_bytes / 1024)} KB</span>
                    </div>
                    <h3>${escapeHtml(asset.original_file_name)}</h3>
                    <p class="meta">${escapeHtml(asset.license_note || "No license note")}</p>
                    ${previewAsset(asset)}
                    <div class="row"><button class="danger" data-delete-asset="${asset.id}">Delete</button></div>
                  </article>
                `
              )
              .join("")
          : `<div class="empty">Upload audio, images, or video loops for projects.</div>`
      }
    </div>
  `;
};

const previewAsset = (asset) => {
  const url = `/api/assets/${asset.id}/file`;
  if (asset.asset_type === "audio") return `<audio controls src="${url}"></audio>`;
  if (asset.asset_type === "image") return `<img class="preview" src="${url}" alt="" />`;
  if (asset.asset_type === "video") return `<video controls src="${url}"></video>`;
  return "";
};

const selectedVisualAsset = () => {
  const id = document.querySelector("#visual-asset")?.value;
  return state.assets.find((asset) => asset.id === id);
};

const uploadAssetForm = () => {
  openModal(html`
    <h2>Upload Asset</h2>
    <label>File<input id="asset-file" type="file" /></label>
    <label>Source note<input id="asset-source" placeholder="Generated, self-recorded, purchased pack..." /></label>
    <label>License note<input id="asset-license" placeholder="Original, CC0, licensed, etc." /></label>
    <div class="row" style="margin-top:14px">
      <button class="btn" data-action="do-upload">Upload</button>
      <button class="secondary" value="close">Cancel</button>
    </div>
  `);
};

const renderPresets = async () => {
  state.view = "presets";
  setTop("Presets");
  state.presets = await api("/api/presets");
  app.innerHTML = html`
    <div class="grid">
      ${
        state.presets.length
          ? state.presets.map((preset) => `<article class="card"><h3>${escapeHtml(preset.name)}</h3><p class="meta">${escapeHtml(preset.description)}</p><button class="danger" data-delete-preset="${preset.id}">Delete</button></article>`).join("")
          : `<div class="empty">Save presets from a project editor after configuring your workflow.</div>`
      }
    </div>
  `;
};

const saveProject = async () => {
  const project = state.currentProject;
  const body = {};
  if (state.tab === "overview") {
    Object.assign(body, {
      name: document.querySelector("#edit-name").value,
      theme: document.querySelector("#edit-theme").value,
      niche: document.querySelector("#edit-niche").value,
      target_use_case: document.querySelector("#edit-use").value,
      language: document.querySelector("#edit-lang").value,
      duration_seconds: Number(document.querySelector("#edit-duration").value),
      description: document.querySelector("#edit-description").value,
    });
  }
  if (state.tab === "visual") {
    const asset = selectedVisualAsset();
    const mode = asset ? asset.asset_type : document.querySelector("#visual-mode").value;
    Object.assign(body, {
      visual_config: {
        mode,
        asset_id: asset?.id || null,
        resolution: document.querySelector("#visual-resolution").value,
        slow_zoom: document.querySelector("#visual-zoom").value === "true",
      },
    });
  }
  if (state.tab === "quality") {
    Object.assign(body, {
      quality_checklist: [...document.querySelectorAll("[data-check]:checked")].map((input) => input.dataset.check),
    });
  }
  state.currentProject = await api(`/api/projects/${project.id}`, { method: "PATCH", body: JSON.stringify(body) });
  await renderProjectEditor(project.id);
};

const saveMetadata = async () => {
  const metadata = {
    selected_title: document.querySelector("#meta-title").value,
    description: document.querySelector("#meta-description").value,
    tags: document.querySelector("#meta-tags").value.split(",").map((v) => v.trim()).filter(Boolean),
    hashtags: document.querySelector("#meta-hashtags").value.split(/\s+/).filter(Boolean),
    thumbnail_prompt: document.querySelector("#meta-thumb").value,
  };
  state.currentProject = await api(`/api/projects/${state.currentProject.id}/metadata`, { method: "PATCH", body: JSON.stringify(metadata) });
  drawEditorTab();
};

const addLayerForm = async () => {
  await loadAssets();
  const audioAssets = state.assets.filter((asset) => asset.asset_type === "audio");
  openModal(html`
    <h2>Add Audio Sample</h2>
    <label>Asset<select id="layer-asset">${audioAssets.map((asset) => `<option value="${asset.id}">${escapeHtml(asset.original_file_name)}</option>`)}</select></label>
    <label>Name<input id="layer-name" value="Rain layer" /></label>
    <label>Volume dB<input id="layer-volume" type="number" step="0.5" value="-6" /></label>
    <label>Playback<select id="layer-playback"><option value="continuous">Continuous loop</option><option value="sparse">Sparse events</option></select></label>
    <label data-event-setting style="display:none">Event count<input id="layer-event-count" type="number" min="0" max="100" step="1" value="3" /></label>
    <label data-event-setting style="display:none">Min event gap<input id="layer-event-gap" type="number" min="0" step="30" value="300" /></label>
    <label data-event-setting style="display:none">Events start after<input id="layer-event-start" type="number" min="0" step="30" value="0" /></label>
    <label data-event-setting style="display:none">Events end before<input id="layer-event-end" type="number" min="0" step="30" value="0" /></label>
    <label>Loop smoothing<select id="layer-smoothing"><option value="true">Yes</option><option value="false">No</option></select></label>
    <label>Overlap seconds<input id="layer-crossfade" type="number" min="0" max="30" step="0.5" value="2" /></label>
    <label>Trim start<input id="layer-trim-start" type="number" min="0" step="0.1" value="0" /></label>
    <label>Trim end<input id="layer-trim-end" type="number" min="0" step="0.1" value="0" /></label>
    <div class="row" style="margin-top:14px"><button class="btn" data-action="create-layer">Add</button></div>
  `);
};

const toggleNewLayerEventSettings = () => {
  const sparse = document.querySelector("#layer-playback")?.value === "sparse";
  document.querySelectorAll("[data-event-setting]").forEach((label) => {
    label.style.display = sparse ? "block" : "none";
  });
};

const startPolling = (jobId) => {
  clearInterval(state.poll);
  state.poll = setInterval(async () => {
    const job = await api(`/api/render-jobs/${jobId}`);
    const panel = document.querySelector("#job-panel");
    if (panel) panel.innerHTML = jobHtml(job);
    if (["failed", "cancelled"].includes(job.status) || (job.status === "completed" && job.youtube_upload_status !== "uploading")) {
      clearInterval(state.poll);
      state.currentProject = await api(`/api/projects/${state.currentProject.id}`);
    }
  }, 2500);
};

document.addEventListener("click", async (event) => {
  const target = event.target.closest("button, a");
  if (!target) return;
  const action = target.dataset.action;
  try {
    if (target.matches(".nav")) {
      document.querySelectorAll(".nav").forEach((n) => n.classList.remove("active"));
      target.classList.add("active");
      if (target.dataset.view === "projects") await renderProjects();
      if (target.dataset.view === "assets") await renderAssets();
      if (target.dataset.view === "presets") await renderPresets();
    }
    if (action === "new-project") newProjectForm();
    if (action === "create-project") {
      const project = await api("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          name: document.querySelector("#project-name").value,
          theme: document.querySelector("#project-theme").value,
          niche: document.querySelector("#project-niche").value,
          target_use_case: document.querySelector("#project-use").value,
          language: document.querySelector("#project-lang").value,
          duration_seconds: Number(document.querySelector("#project-duration").value),
        }),
      });
      closeModal();
      await renderProjectEditor(project.id);
    }
    if (target.dataset.openProject) await renderProjectEditor(target.dataset.openProject);
    if (action === "back-projects") await renderProjects();
    if (action === "save-project") await saveProject();
    if (target.dataset.tab) {
      state.tab = target.dataset.tab;
      await renderProjectEditor(state.currentProject.id);
    }
    if (target.dataset.duplicate) {
      await api(`/api/projects/${target.dataset.duplicate}/duplicate`, { method: "POST" });
      await renderProjects();
    }
    if (target.dataset.deleteProject && confirm("Delete this project?")) {
      await api(`/api/projects/${target.dataset.deleteProject}`, { method: "DELETE" });
      await renderProjects();
    }
    if (action === "upload-asset") uploadAssetForm();
    if (action === "do-upload") {
      const form = new FormData();
      form.append("file", document.querySelector("#asset-file").files[0]);
      form.append("source_note", document.querySelector("#asset-source").value);
      form.append("license_note", document.querySelector("#asset-license").value);
      await api("/api/assets/upload", { method: "POST", body: form });
      closeModal();
      await renderAssets();
    }
    if (target.dataset.deleteAsset && confirm("Delete this asset?")) {
      await api(`/api/assets/${target.dataset.deleteAsset}`, { method: "DELETE" });
      await renderAssets();
    }
    if (action === "add-layer") addLayerForm();
    if (action === "create-layer") {
      await api(`/api/projects/${state.currentProject.id}/audio-layers`, {
        method: "POST",
        body: JSON.stringify({
          asset_id: document.querySelector("#layer-asset").value,
          layer_type: "uploaded_sample",
          name: document.querySelector("#layer-name").value,
          volume_db: Number(document.querySelector("#layer-volume").value),
          playback_mode: document.querySelector("#layer-playback").value,
          event_count: Number(document.querySelector("#layer-event-count").value),
          event_min_gap_seconds: Number(document.querySelector("#layer-event-gap").value),
          event_start_after_seconds: Number(document.querySelector("#layer-event-start").value),
          event_end_before_seconds: Number(document.querySelector("#layer-event-end").value),
          loop_smoothing_enabled: document.querySelector("#layer-smoothing").value === "true",
          loop_crossfade_seconds: Number(document.querySelector("#layer-crossfade").value),
          trim_start_seconds: Number(document.querySelector("#layer-trim-start").value),
          trim_end_seconds: Number(document.querySelector("#layer-trim-end").value),
        }),
      });
      closeModal();
      await renderProjectEditor(state.currentProject.id);
    }
    if (action === "add-procedural") {
      await api(`/api/projects/${state.currentProject.id}/audio-layers`, {
        method: "POST",
        body: JSON.stringify({ layer_type: "procedural_noise", name: "Brown noise bed", volume_db: -14, effect_config: { noise_color: "brown" } }),
      });
      await renderProjectEditor(state.currentProject.id);
    }
    if (target.dataset.deleteLayer) {
      await api(`/api/audio-layers/${target.dataset.deleteLayer}`, { method: "DELETE" });
      await renderProjectEditor(state.currentProject.id);
    }
    if (action === "preview-audio") {
      const result = document.querySelector("#preview-result");
      result.innerHTML = `<p class="meta">Generating preview...</p>`;
      const data = await api(`/api/projects/${state.currentProject.id}/preview-audio`, {
        method: "POST",
        body: JSON.stringify({ preview_seconds: Number(document.querySelector("#preview-seconds").value) }),
      });
      result.innerHTML = `<audio controls src="${data.preview_url}?t=${Date.now()}"></audio>`;
    }
    if (action === "generate-metadata") {
      await api(`/api/projects/${state.currentProject.id}/generate-metadata`, {
        method: "POST",
        body: JSON.stringify({ provider: "template", audience: "global sleep audience", tone: "calm SEO-friendly" }),
      });
      await renderProjectEditor(state.currentProject.id);
    }
    if (action === "save-metadata") await saveMetadata();
    if (action === "start-render") {
      const confirmed = confirm("Render this video now? Long projects can take a while.");
      if (!confirmed) return;
      const job = await api(`/api/projects/${state.currentProject.id}/render`, {
        method: "POST",
        body: JSON.stringify({ confirm_quality_checklist: true }),
      });
      document.querySelector("#job-panel").innerHTML = jobHtml({ id: job.job_id, status: "queued", current_step: "Queued", progress_percent: 0 });
      startPolling(job.job_id);
    }
    if (target.dataset.deletePreset) {
      await api(`/api/presets/${target.dataset.deletePreset}`, { method: "DELETE" });
      await renderPresets();
    }
  } catch (error) {
    alert(error.message);
  }
});

document.addEventListener("change", async (event) => {
  const target = event.target;
  if (target.id === "visual-asset") {
    const asset = selectedVisualAsset();
    if (asset) document.querySelector("#visual-mode").value = asset.asset_type;
    return;
  }
  if (target.id === "visual-mode" && target.value === "dark") {
    document.querySelector("#visual-asset").value = "";
    return;
  }
  if (target.id === "layer-playback") {
    toggleNewLayerEventSettings();
    return;
  }
  if (!target.dataset.layerField) return;
  const [id, field] = target.dataset.layerField.split(":");
  const value = target.value;
  const numeric = ["volume_db", "start_offset_seconds", "fade_in_seconds", "fade_out_seconds", "loop_crossfade_seconds", "trim_start_seconds", "trim_end_seconds", "event_count", "event_min_gap_seconds", "event_start_after_seconds", "event_end_before_seconds"];
  const boolean = ["is_muted", "loop_smoothing_enabled"];
  await api(`/api/audio-layers/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ [field]: boolean.includes(field) ? value === "true" : numeric.includes(field) ? Number(value) : value }),
  });
});

document.addEventListener("input", (event) => {
  if (event.target.id === "search" || event.target.id === "status-filter") {
    const q = document.querySelector("#search").value.toLowerCase();
    const status = document.querySelector("#status-filter").value;
    drawProjectGrid(state.projects.filter((p) => (!q || `${p.name} ${p.theme}`.toLowerCase().includes(q)) && (!status || p.status === status)));
  }
});

loadHealth();
renderProjects();
