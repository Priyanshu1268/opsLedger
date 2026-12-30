const API_BASE = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export async function fetchOrders() {
  const res = await fetch(`${API_BASE}/orders`);
  if (!res.ok) throw new Error("Failed to load orders");
  return res.json();
}

export async function fetchRefunds() {
  const res = await fetch(`${API_BASE}/refunds`);
  if (!res.ok) throw new Error("Failed to load refunds");
  return res.json();
}

export async function sendChat({ sessionId, message, chaosMode }) {
  const res = await fetch(`${API_BASE}/agent/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      chaos_mode: chaosMode,
    }),
  });
  if (!res.ok) throw new Error(`Backend error (${res.status})`);
  return res.json();
}

export async function confirmRefundApi({ orderId, amountPaise, idempotencyKey }) {
  const res = await fetch(`${API_BASE}/tools/refund-execute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      order_id: orderId,
      amount_paise: amountPaise,
      approval_confirmed: true,
      idempotency_key: idempotencyKey,
    }),
  });
  if (!res.ok) throw new Error(`Refund execution failed (${res.status})`);
  return res.json();
}