const pdfInput = document.getElementById("pdf-input");
const documentsList = document.getElementById("documents-list");
const docCount = document.getElementById("doc-count");
const messages = document.getElementById("messages");
const chatForm = document.getElementById("chat-form");
const questionInput = document.getElementById("question");
const sendButton = document.getElementById("send-btn");
const welcome = document.getElementById("welcome");
const toast = document.getElementById("toast");
const uploadLimit = document.getElementById("upload-limit");

function notify(message) {
  toast.textContent = message;
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 3200);
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
async function loadDocuments() {
  const response = await fetch("/api/documents");
  const data = await response.json();
  docCount.textContent = data.documents.length;
  if (!data.documents.length) {
    documentsList.innerHTML = '<p class="muted">No documents uploaded yet.</p>';
    return;
  }
  documentsList.innerHTML = data.documents.map(doc => `
    <div class="document-item">
      <span class="file-icon">▤</span>
      <span class="file-name" title="${escapeHtml(doc.filename)}">${escapeHtml(doc.filename)}</span>
      <button class="delete-doc" data-id="${doc.id}" title="Delete document">×</button>
    </div>`).join("");
}
pdfInput.addEventListener("change", async () => {
  const file = pdfInput.files[0];
  if (!file) return;
  const formData = new FormData();
  formData.append("file", file);
  notify("Uploading and indexing PDF…");
  try {
    const response = await fetch("/api/documents", {method:"POST", body:formData});
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Upload failed.");
    notify(`Indexed ${data.chunks_created} text chunks.`);
    await loadDocuments();
  } catch (error) {
    notify(error.message);
  } finally {
    pdfInput.value = "";
  }
});
documentsList.addEventListener("click", async event => {
  const button = event.target.closest(".delete-doc");
  if (!button) return;
  if (!confirm("Delete this document and its indexed chunks?")) return;
  const response = await fetch(`/api/documents/${button.dataset.id}`, {method:"DELETE"});
  const data = await response.json();
  if (!response.ok) return notify(data.detail || "Delete failed.");
  notify("Document deleted.");
  await loadDocuments();
});
function addMessage(text, role, sources=[]) {
  const node = document.createElement("div");
  node.className = `message ${role}`;
  node.textContent = text;
  if (role === "assistant" && sources.length) {
    const sourceBox = document.createElement("div");
    sourceBox.className = "sources";
    sourceBox.innerHTML = '<div class="sources-title">SOURCES</div>' + sources.map(source =>
      `<div class="source"><b>${escapeHtml(source.filename)}</b> · Page ${source.page_number} · relevance ${source.score}<br>${escapeHtml(source.excerpt)}</div>`
    ).join("");
    node.appendChild(sourceBox);
  }
  messages.appendChild(node);
  node.scrollIntoView({behavior:"smooth", block:"nearest"});
}
async function askQuestion(question) {
  if (!question.trim()) return;
  welcome.style.display = "none";
  addMessage(question, "user");
  questionInput.value = "";
  sendButton.disabled = true;
  sendButton.textContent = "…";
  try {
    const response = await fetch("/api/chat", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({question})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Something went wrong.");
    addMessage(data.answer, "assistant", data.sources || []);
  } catch (error) {
    addMessage(`Error: ${error.message}`, "assistant");
  } finally {
    sendButton.disabled = false;
    sendButton.textContent = "↑";
  }
}
chatForm.addEventListener("submit", event => {
  event.preventDefault();
  askQuestion(questionInput.value);
});
document.querySelectorAll(".suggestion").forEach(button => {
  button.addEventListener("click", () => askQuestion(button.dataset.question));
});
questionInput.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});
async function syncConfig() {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) return;
    const data = await response.json();
    if (uploadLimit && data.max_file_size_mb) {
      uploadLimit.textContent = `Text-based PDF · Max ${data.max_file_size_mb} MB`;
    }
  } catch {
    // Ignore non-critical metadata sync errors.
  }
}
syncConfig();
loadDocuments().catch(() => notify("Could not load the document list."));
