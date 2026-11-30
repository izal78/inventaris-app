/* Antarmuka Sistem Inventaris. Berkomunikasi dengan API lewat fetch dan menangani error. */
"use strict";

const state = { products: [], categories: [], editingId: null, stockProductId: null };

const $ = (sel) => document.querySelector(sel);
const rupiah = new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 });
const number = new Intl.NumberFormat("id-ID");

// ---------- Utilitas ----------

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      ...options,
    });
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
    throw new ApiError(message, response.status);
  }
  return body;
}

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

// ---------- Render ----------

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
        <button class="btn btn-ghost btn-sm" data-action="edit" data-id="${p.id}" type="button">Ubah</button>
        <button class="btn btn-ghost btn-sm btn-danger-ghost" data-action="delete" data-id="${p.id}" type="button">Hapus</button>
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
    toast(error.message, "error");
  }
}

// ---------- Dialog produk ----------

function openProductDialog(product = null) {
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
    form.stock.disabled = true; // stok diubah lewat dialog Stok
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

// ---------- Dialog stok ----------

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

// ---------- Aksi tabel ----------

$("#product-rows").addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const id = Number(button.dataset.id);
  const product = state.products.find((p) => p.id === id);
  if (!product) return;

  if (button.dataset.action === "edit") return openProductDialog(product);
  if (button.dataset.action === "stock") return openStockDialog(product);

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

// ---------- Dialog: tutup dan kontrol umum ----------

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

refreshAll();
