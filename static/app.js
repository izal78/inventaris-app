/* Antarmuka Sistem Inventaris: login, peran admin dan staf, dan pemanggilan API dengan penanganan error. */
"use strict";

const TOKEN_KEY = "inv_token";
const ROLE_LABELS = { admin: "Admin", staff: "Staf" };

const state = {
  user: null,
  products: [],
  categories: [],
  editingId: null,
  stockProductId: null,
};

const $ = (sel) => document.querySelector(sel);
const rupiah = new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 });
const number = new Intl.NumberFormat("id-ID");

// ---------- Token dan API ----------

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

const getToken = () => localStorage.getItem(TOKEN_KEY);
const setToken = (token) => localStorage.setItem(TOKEN_KEY, token);
const clearToken = () => localStorage.removeItem(TOKEN_KEY);
const isAdmin = () => state.user?.role === "admin";

async function api(path, options = {}) {
  const headers = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch (networkError) {
    throw new ApiError("Tidak dapat terhubung ke server. Periksa koneksi Anda.", 0);
  }

  if (response.status === 204) return null;

  let body = null;
  try {
    body = await response.json();
  } catch (parseError) {
    if (!response.ok) throw new ApiError("Respons server tidak valid.", response.status);
  }

  if (!response.ok) {
    const message = body?.error?.message || "Terjadi kesalahan. Coba lagi.";
    // Token kedaluwarsa atau tidak valid: kembali ke layar login (kecuali saat mencoba login).
    if (response.status === 401 && !path.startsWith("/api/auth/login")) {
      sessionEnded(message);
    }
    throw new ApiError(message, response.status);
  }
  return body;
}

function sessionEnded(message) {
  if (!getToken()) return;
  clearToken();
  state.user = null;
  showLogin(message);
}

// ---------- Utilitas tampilan ----------

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[ch]);
}

function toast(message, type = "info") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

function showAlert(el, message) {
  el.textContent = message;
  el.hidden = false;
}

function hideAlert(el) {
  el.hidden = true;
  el.textContent = "";
}

// ---------- Layar login dan sesi ----------

function showLogin(message = "") {
  $("#app-view").hidden = true;
  $("#login-view").hidden = false;
  const alertEl = $("#login-error");
  if (message) showAlert(alertEl, message);
  else hideAlert(alertEl);
  $("#form-login").password.value = "";
}

function showApp() {
  $("#login-view").hidden = true;
  $("#app-view").hidden = false;
  $("#user-chip").textContent = `${state.user.username} · ${ROLE_LABELS[state.user.role] || state.user.role}`;
  // Tombol tulis hanya tampil untuk admin.
  document.querySelectorAll("[data-admin-only]").forEach((el) => {
    el.hidden = !isAdmin();
  });
}

$("#form-login").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const alertEl = $("#login-error");
  hideAlert(alertEl);

  const username = form.username.value.trim();
  const password = form.password.value;
  if (!username || !password) return showAlert(alertEl, "Username dan password wajib diisi.");

  const button = $("#btn-login");
  button.disabled = true;
  try {
    const body = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setToken(body.access_token);
    state.user = body.user;
    showApp();
    await refreshAll();
  } catch (error) {
    showAlert(alertEl, error.message);
  } finally {
    button.disabled = false;
  }
});

$("#btn-logout").addEventListener("click", () => {
  clearToken();
  state.user = null;
  state.products = [];
  showLogin("Anda sudah keluar.");
});

// ---------- Render data ----------

async function loadSummary() {
  const s = await api("/api/summary");
  $("#sum-products").textContent = number.format(s.total_products);
  $("#sum-stock").textContent = number.format(s.total_stock);
  $("#sum-value").textContent = rupiah.format(s.total_value);
  $("#sum-low").textContent = number.format(s.low_stock_count);
}

async function loadCategories() {
  const body = await api("/api/categories");
  state.categories = body.data;
  const current = $("#filter-category").value;
  $("#filter-category").innerHTML =
    '<option value="">Semua kategori</option>' +
    state.categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  $("#filter-category").value = state.categories.includes(current) ? current : "";
  $("#category-options").innerHTML = state.categories
    .map((c) => `<option value="${escapeHtml(c)}"></option>`).join("");
}

async function loadProducts() {
  const params = new URLSearchParams();
  const search = $("#search").value.trim();
  const category = $("#filter-category").value;
  if (search) params.set("search", search);
  if (category) params.set("category", category);
  const body = await api(`/api/products?${params.toString()}`);
  state.products = body.data;
  renderTable();
}

function renderTable() {
  $("#loading").hidden = true;
  const admin = isAdmin();
  const rows = state.products.map((p) => `
    <tr>
      <td><span class="sku">${escapeHtml(p.sku)}</span></td>
      <td><span class="product-name">${escapeHtml(p.name)}</span></td>
      <td><span class="tag">${escapeHtml(p.category)}</span></td>
      <td class="num">${rupiah.format(p.price)}</td>
      <td class="num">${number.format(p.stock)}</td>
      <td>${p.is_low_stock
        ? '<span class="badge badge-low">Stok menipis</span>'
        : '<span class="badge badge-ok">Tersedia</span>'}</td>
      <td class="actions">
        <button class="btn btn-ghost btn-sm" data-action="stock" data-id="${p.id}" type="button">Stok</button>
        ${admin ? `
          <button class="btn btn-ghost btn-sm" data-action="history" data-id="${p.id}" type="button">Riwayat</button>
          <button class="btn btn-ghost btn-sm" data-action="edit" data-id="${p.id}" type="button">Ubah</button>
          <button class="btn btn-ghost btn-sm btn-danger-ghost" data-action="delete" data-id="${p.id}" type="button">Hapus</button>
        ` : ""}
      </td>
    </tr>`).join("");
  $("#product-rows").innerHTML = rows;
  $("#empty-state").hidden = state.products.length > 0;
}

async function refreshAll() {
  try {
    await Promise.all([loadSummary(), loadCategories(), loadProducts()]);
  } catch (error) {
    $("#loading").hidden = true;
    if (error.status !== 401) toast(error.message, "error");
  }
}

// ---------- Dialog produk (admin) ----------

function openProductDialog(product = null) {
  if (!isAdmin()) return toast("Hanya admin yang dapat mengubah data produk.", "error");
  const form = $("#form-product");
  form.reset();
  hideAlert($("#form-error"));
  state.editingId = product ? product.id : null;
  $("#dialog-title").textContent = product ? "Ubah Produk" : "Tambah Produk";
  if (product) {
    form.name.value = product.name;
    form.sku.value = product.sku;
    form.category.value = product.category;
    form.price.value = product.price;
    form.stock.value = product.stock;
    form.stock.disabled = true;
    form.stock.title = "Ubah stok lewat tombol Stok";
  } else {
    form.stock.disabled = false;
    form.stock.value = 0;
    form.category.value = "Umum";
  }
  $("#dialog-product").showModal();
  form.name.focus();
}

function validateProductForm(form) {
  if (!form.name.value.trim()) return "Nama produk wajib diisi.";
  if (!form.sku.value.trim()) return "Kode SKU wajib diisi.";
  if (!form.category.value.trim()) return "Kategori wajib diisi.";
  if (form.price.value === "" || Number(form.price.value) < 0) return "Harga wajib diisi dan tidak boleh negatif.";
  if (!form.stock.disabled && form.stock.value !== "" && Number(form.stock.value) < 0) {
    return "Stok tidak boleh negatif.";
  }
  return null;
}

$("#form-product").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const alertEl = $("#form-error");
  hideAlert(alertEl);

  const problem = validateProductForm(form);
  if (problem) return showAlert(alertEl, problem);

  const payload = {
    name: form.name.value.trim(),
    sku: form.sku.value.trim(),
    category: form.category.value.trim(),
    price: Number(form.price.value),
  };
  if (!form.stock.disabled) payload.stock = Number(form.stock.value || 0);

  const saveBtn = $("#btn-save");
  saveBtn.disabled = true;
  try {
    if (state.editingId) {
      await api(`/api/products/${state.editingId}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Produk berhasil diperbarui.", "success");
    } else {
      await api("/api/products", { method: "POST", body: JSON.stringify(payload) });
      toast("Produk berhasil ditambahkan.", "success");
    }
    $("#dialog-product").close();
    await refreshAll();
  } catch (error) {
    showAlert(alertEl, error.message);
  } finally {
    saveBtn.disabled = false;
  }
});

// ---------- Dialog stok (semua peran) ----------

function openStockDialog(product) {
  state.stockProductId = product.id;
  $("#stock-product-name").textContent = `${product.name} (stok saat ini: ${number.format(product.stock)})`;
  const form = $("#form-stock");
  form.reset();
  hideAlert($("#stock-error"));
  $("#dialog-stock").showModal();
  form.quantity.focus();
}

$("#form-stock").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const alertEl = $("#stock-error");
  hideAlert(alertEl);

  const quantity = Number(form.quantity.value);
  if (!Number.isInteger(quantity) || quantity <= 0) {
    return showAlert(alertEl, "Jumlah harus bilangan bulat lebih dari 0.");
  }
  const change = form.direction.value === "in" ? quantity : -quantity;
  try {
    await api(`/api/products/${state.stockProductId}/stock`, {
      method: "POST",
      body: JSON.stringify({ change }),
    });
    toast("Stok berhasil diperbarui.", "success");
    $("#dialog-stock").close();
    await refreshAll();
  } catch (error) {
    showAlert(alertEl, error.message);
  }
});

// ---------- Dialog riwayat stok (admin) ----------

async function openHistoryDialog(product) {
  $("#history-product-name").textContent = `${product.name} (${product.sku})`;
  const rowsEl = $("#history-rows");
  rowsEl.innerHTML = "";
  $("#history-empty").hidden = true;
  $("#dialog-history").showModal();
  try {
    const body = await api(`/api/products/${product.id}/movements`);
    if (body.data.length === 0) {
      $("#history-empty").hidden = false;
      return;
    }
    rowsEl.innerHTML = body.data.map((m) => `
      <tr>
        <td>${escapeHtml(new Date(m.created_at).toLocaleString("id-ID"))}</td>
        <td>${escapeHtml(m.username)}</td>
        <td class="num ${m.change > 0 ? "delta-in" : "delta-out"}">${m.change > 0 ? "+" : ""}${number.format(m.change)}</td>
        <td class="num">${number.format(m.stock_after)}</td>
      </tr>`).join("");
  } catch (error) {
    $("#dialog-history").close();
    toast(error.message, "error");
  }
}

// ---------- Aksi tabel ----------

$("#product-rows").addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const id = Number(button.dataset.id);
  const product = state.products.find((p) => p.id === id);
  if (!product) return;

  if (button.dataset.action === "stock") return openStockDialog(product);
  if (button.dataset.action === "history") return openHistoryDialog(product);
  if (button.dataset.action === "edit") return openProductDialog(product);

  if (button.dataset.action === "delete") {
    if (!confirm(`Hapus produk "${product.name}"? Tindakan ini tidak dapat dibatalkan.`)) return;
    try {
      await api(`/api/products/${id}`, { method: "DELETE" });
      toast("Produk dihapus.", "success");
      await refreshAll();
    } catch (error) {
      toast(error.message, "error");
    }
  }
});

// ---------- Kontrol umum ----------

document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", () => btn.closest("dialog").close());
});

$("#btn-add").addEventListener("click", () => openProductDialog());
$("#btn-empty-add").addEventListener("click", () => openProductDialog());

let searchTimer;
$("#search").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadProducts().catch((e) => toast(e.message, "error")), 300);
});
$("#filter-category").addEventListener("change", () => {
  loadProducts().catch((e) => toast(e.message, "error"));
});

// ---------- Mulai ----------

async function start() {
  if (!getToken()) return showLogin();
  try {
    state.user = await api("/api/auth/me");
    showApp();
    await refreshAll();
  } catch (error) {
    if (error.status === 401) return; // sessionEnded sudah menampilkan layar login
    clearToken();
    showLogin(error.message);
  }
}

start();
