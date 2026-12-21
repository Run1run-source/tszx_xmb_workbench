// After deploying the real Streamlit app, paste its public URL here.
// Example: const WORKBENCH_URL = "https://your-app.streamlit.app";
const WORKBENCH_URL = "";

const toast = document.querySelector("#toast");
let toastTimer;

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("is-visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 5200);
}

function openWorkbench(event) {
  event.preventDefault();
  if (!WORKBENCH_URL.trim()) {
    showToast("静态首页已经部署好了。请先把 Streamlit 工作台部署到后端，再把网址填写到 script.js 的 WORKBENCH_URL 中。\n\nGitHub Pages 本身不能运行 Python。\n\n");
    return;
  }
  window.location.href = WORKBENCH_URL;
}

document.querySelectorAll("[data-backend-link]").forEach((link) => {
  link.addEventListener("click", openWorkbench);
});
document.querySelector("#year").textContent = new Date().getFullYear();
