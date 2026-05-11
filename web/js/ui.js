// Shared UI utilities

function showToast(message, type = "info") {
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  toast.style.cssText = `
    position:fixed; bottom:24px; right:24px; padding:12px 20px;
    background:${type === "error" ? "#d93025" : "#1a73e8"};
    color:white; border-radius:8px; z-index:9999; font-size:14px;
    box-shadow:0 2px 8px rgba(0,0,0,.3); animation: fadein .3s;
  `;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

function formatDate(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("uk-UA", {
    day: "2-digit", month: "2-digit", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

function setLoading(el, loading) {
  if (loading) {
    el.dataset.originalText = el.textContent;
    el.disabled = true;
    el.textContent = "Завантаження...";
  } else {
    el.disabled = false;
    el.textContent = el.dataset.originalText || el.textContent;
  }
}

function renderTable(containerId, columns, rows) {
  const container = document.getElementById(containerId);
  if (!container) return;
  if (!rows || rows.length === 0) {
    container.innerHTML = "<p class='empty'>Немає даних</p>";
    return;
  }
  const thead = `<tr>${columns.map(c => `<th>${c.label}</th>`).join("")}</tr>`;
  const tbody = rows.map(row => {
    const cells = columns.map(c => {
      const val = typeof c.render === "function" ? c.render(row) : (row[c.key] ?? "—");
      return `<td>${val}</td>`;
    }).join("");
    return `<tr>${cells}</tr>`;
  }).join("");
  container.innerHTML = `<table><thead>${thead}</thead><tbody>${tbody}</tbody></table>`;
}

// Navigation highlight
document.addEventListener("DOMContentLoaded", () => {
  const links = document.querySelectorAll("nav a");
  const current = window.location.pathname;
  links.forEach(link => {
    if (link.getAttribute("href") === current) {
      link.classList.add("active");
    }
  });
});
