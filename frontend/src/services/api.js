import axios from "axios";

export const API_BASE = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 25000,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const msg =
      err?.response?.data?.detail ||
      err?.response?.data?.message ||
      err?.message ||
      "Unexpected API error";
    return Promise.reject(new Error(typeof msg === "string" ? msg : JSON.stringify(msg)));
  }
);

// Dashboard & Global Search
export const fetchDashboardStats = () => api.get("/api/dashboard/stats").then((r) => r.data);
export const globalSearch = (q) => api.get("/api/search", { params: { q } }).then((r) => r.data);
export const fetchHealth = () => api.get("/health").then((r) => r.data);

// Orders
export const fetchOrders = (params = {}) => api.get("/api/orders", { params }).then((r) => r.data);
export const fetchOrderDetail = (orderId) => api.get(`/api/orders/${encodeURIComponent(orderId)}`).then((r) => r.data);

// Customers
export const fetchCustomers = (params = {}) => api.get("/api/customers", { params }).then((r) => r.data);
export const fetchCustomerDetail = (customerId) => api.get(`/api/customers/${encodeURIComponent(customerId)}`).then((r) => r.data);
export const updateCustomerNotes = (customerId, customer_notes) =>
  api.patch(`/api/customers/${encodeURIComponent(customerId)}/notes`, { customer_notes }).then((r) => r.data);

// Shipments
export const fetchShipments = (params = {}) => api.get("/api/shipments", { params }).then((r) => r.data);

// Refunds
export const fetchRefunds = (params = {}) => api.get("/api/refunds", { params }).then((r) => r.data);

// Policies & RAG
export const fetchPolicies = (params = {}) => api.get("/api/policies", { params }).then((r) => r.data);
export const searchRag = (q, mode = "hybrid", top_k = 4) =>
  api.get("/api/rag/search", { params: { q, mode, top_k } }).then((r) => r.data);

// Conversations & AI Agent
export const fetchConversations = (params = {}) => api.get("/api/conversations", { params }).then((r) => r.data);
export const createConversation = (title = "New Support Conversation") =>
  api.post("/api/conversations", { title }).then((r) => r.data);
export const fetchConversation = (sessionId) => api.get(`/api/conversations/${encodeURIComponent(sessionId)}`).then((r) => r.data);
export const updateConversation = (sessionId, payload) =>
  api.patch(`/api/conversations/${encodeURIComponent(sessionId)}`, payload).then((r) => r.data);
export const clearConversationMessages = (sessionId) =>
  api.delete(`/api/conversations/${encodeURIComponent(sessionId)}/messages`).then((r) => r.data);
export const sendAgentChat = ({ session_id, message, chaos_mode }) =>
  api.post("/api/agent/chat", { session_id, message, chaos_mode }).then((r) => r.data);

// Approvals
export const fetchApprovals = (status = "") =>
  api.get("/api/approvals", { params: status ? { status } : {} }).then((r) => r.data);
export const decideApproval = (approvalId, payload) =>
  api.post(`/api/approvals/${encodeURIComponent(approvalId)}/decide`, payload).then((r) => r.data);

// Execution Traces
export const fetchTraces = (params = {}) => api.get("/api/traces", { params }).then((r) => r.data);

// Chaos Mode
export const fetchChaosStatus = () => api.get("/api/chaos/status").then((r) => r.data);
export const runChaosScenario = (scenario) => api.post("/api/chaos/run", { scenario }).then((r) => r.data);

// Evaluations
export const fetchEvaluations = () => api.get("/api/evaluations").then((r) => r.data);
export const runEvaluations = (suite = "mandatory_15") =>
  api.post("/api/evaluations/run", { suite }).then((r) => r.data);
export const runAblationStudy = (suite = "mandatory_15") =>
  api.post("/api/evaluations/ablation", { suite }).then((r) => r.data);

// Audit Logs
export const fetchAuditLogs = (params = {}) => api.get("/api/audit-logs", { params }).then((r) => r.data);

// Settings
export const fetchSettings = () => api.get("/api/settings").then((r) => r.data);
export const updateSettings = (payload) => api.patch("/api/settings", payload).then((r) => r.data);
