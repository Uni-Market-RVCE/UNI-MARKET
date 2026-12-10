import { auth, hardwareMode } from "./firebase";
import { API_BASE_URL } from "./config";

async function lockerRequest(path, body) {
  const user = auth.currentUser;

  if (!user || !user.emailVerified) {
    throw new Error("Verified student login required.");
  }

  if (hardwareMode) {
    const url = new URL(API_BASE_URL);

    if (
      url.protocol !== "http:" ||
      !["localhost", "127.0.0.1"].includes(url.hostname) ||
      url.port !== "8000"
    ) {
      throw new Error("Unsafe hardware development URL.");
    }

    const response = await fetch(
      `${API_BASE_URL}/development/status`,
      { redirect: "error", cache: "no-store" }
    );

    if (!response.ok) {
      throw new Error("Development environment unavailable.");
    }

    const status = await response.json();

    if (
      status.firebaseProject !== "demo-uni-market-hardware" ||
      status.environment !== "hardware-development" ||
      status.firebaseEmulator !== true ||
      status.paymentsEnabled !== false ||
      status.physicalActuationEnabled !== false ||
      status.hardwareIntegrationEnabled !== true
    ) {
      throw new Error("Unsafe backend environment.");
    }
  }

  const token = await user.getIdToken();

  if (auth.currentUser?.uid !== user.uid) {
    throw new Error("Authentication changed.");
  }

  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      method: body === undefined ? "GET" : "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json"
      },
      body: body === undefined
        ? undefined
        : JSON.stringify(body),
      cache: "no-store",
      redirect: "error"
    }
  );

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `Locker request failed (${response.status})`
    );
  }

  if (auth.currentUser?.uid !== user.uid) {
    throw new Error("Authentication changed.");
  }

  return data;
}

export const lockerApi = {
  status: () =>
    lockerRequest("/lockers/status"),

  allocation: () =>
    lockerRequest("/lockers/my-allocation"),

  reserve: productId =>
    lockerRequest("/lockers/reserve", {
      product_id: productId
    }),

  depositAccess: (productId, atLocker) =>
    lockerRequest("/lockers/deposit/access", {
      product_id: productId,
      at_locker: atLocker
    }),

  confirmDeposit: (productId, confirmations) =>
    lockerRequest("/lockers/deposit/confirm", {
      product_id: productId,
      item_deposited: confirmations.itemDeposited,
      ring_secured: confirmations.ringSecured,
      locker_secured: confirmations.lockerSecured
    }),

  inspectionAccess: (productId, atLocker) =>
    lockerRequest("/lockers/inspection/access", {
      product_id: productId,
      at_locker: atLocker
    }),

  confirmInspection: (productId, inspectionId) =>
    lockerRequest("/lockers/inspection/confirm", {
      product_id: productId,
      inspection_id: inspectionId
    }),

  cancelInspection: (productId, inspectionId, confirmations) =>
    lockerRequest("/lockers/inspection/cancel", {
      product_id: productId,
      inspection_id: inspectionId,
      item_secured: confirmations.itemSecured,
      locker_secured: confirmations.lockerSecured
    }),

  reportIssue: (productId, inspectionId, category, description) =>
    lockerRequest("/lockers/inspection/report", {
      product_id: productId,
      inspection_id: inspectionId,
      category,
      description
    }),

  collectionAccess: (productId, atLocker) =>
    lockerRequest("/lockers/collection/access", {
      product_id: productId,
      at_locker: atLocker
    }),

  confirmCollection: (productId, confirmations) =>
    lockerRequest("/lockers/collection/confirm", {
      product_id: productId,
      item_collected: confirmations.itemCollected,
      locker_secured: confirmations.lockerSecured
    }),

  issueReports: () =>
    lockerRequest("/admin/issue-reports")
};
