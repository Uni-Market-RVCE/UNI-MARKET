
const API_BASE_URL = "http://localhost:8000";

// Check whether the Uni-Market backend is running
export async function checkBackend() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`);

    if (!response.ok) {
      throw new Error("Backend request failed");
    }

    const data = await response.json();

    return data;
  } catch (error) {
    console.error("Backend connection error:", error);
    throw error;
  }
}

// Get the welcome message from FastAPI
export async function getWelcomeMessage() {
  const response = await fetch(`${API_BASE_URL}/`);

  if (!response.ok) {
    throw new Error("Could not connect to Uni-Market API");
  }

  return await response.json();
}


export async function verifyProduct(filename, category) {
  const response = await fetch(
    "http://localhost:8000/verification/check",
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json"
      },

      body: JSON.stringify({
        filename,
        category
      })
    }
  );

  if (!response.ok) {
    throw new Error(
      "AI verification failed. Please try again."
    );
  }

  return await response.json();
}


export async function submitProduct(form, imageFile, currentUser) {
  if (!currentUser) {
    throw new Error("Please log in before submitting a product.");
  }

  // Get secure Firebase authentication token
  const token = await currentUser.getIdToken();

  // Prepare product information
  const productData = new FormData();

  productData.append("name", form.name.trim());
  productData.append("category", form.category);
  productData.append("price", form.price);
  productData.append("condition", form.condition);
  productData.append("description", form.description.trim());
  productData.append("file", imageFile);

  // Submit product to FastAPI
  const response = await fetch(
    "http://localhost:8000/products/submit",
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`
      },
      body: productData
    }
  );

  const result = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : "Product submission failed. Please check your details."
    );
  }

  return result;
}


async function adminRequest(
  endpoint,
  currentUser,
  options = {}
) {
  if (!currentUser) {
    throw new Error("Please log in first.");
  }

  const token = await currentUser.getIdToken();

  const response = await fetch(
    `http://localhost:8000${endpoint}`,
    {
      ...options,
      headers: {
        ...options.headers,
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json"
      }
    }
  );

  const result = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : "Administrator request failed."
    );
  }

  return result;
}


export function getAdminProfile(currentUser) {
  return adminRequest(
    "/admin/me",
    currentUser
  );
}


export function getAdminStats(currentUser) {
  return adminRequest(
    "/admin/stats",
    currentUser
  );
}


export function getAdminProducts(
  currentUser,
  status = "PENDING_REVIEW"
) {
  return adminRequest(
    `/admin/products?status=${encodeURIComponent(status)}`,
    currentUser
  );
}


export function reviewProduct(
  currentUser,
  productId,
  action,
  remarks
) {
  return adminRequest(
    `/admin/products/${encodeURIComponent(productId)}/review`,
    currentUser,
    {
      method: "PATCH",
      body: JSON.stringify({
        action,
        remarks
      })
    }
  );
}

// ADMINISTRATOR PAYMENT MANAGEMENT

export function getAdminPaymentSessions(
  currentUser,
  state = "ALL"
) {
  return adminRequest(
    `/admin/payments/sessions?state=${encodeURIComponent(state)}`,
    currentUser
  );
}


export function getAdminPaymentDetails(
  currentUser,
  productId
) {
  return adminRequest(
    `/admin/payments/sessions/${encodeURIComponent(productId)}`,
    currentUser
  );
}


export function reconcileAdminPayment(
  currentUser,
  productId
) {
  return adminRequest(
    `/admin/payments/sessions/${encodeURIComponent(productId)}/reconcile`,
    currentUser,
    {
      method: "POST"
    }
  );
}

// STUDENT TRANSACTION HISTORY

async function transactionRequest(path, currentUser) {

  if (!currentUser) {
    throw new Error("Please log in to continue.");
  }

  const token = await currentUser.getIdToken();

  const response = await fetch(
    `http://localhost:8000${path}`,
    {
      headers: {
        Authorization: `Bearer ${token}`
      }
    }
  );

  const data = await response.json();

  if (!response.ok) {

    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Unable to retrieve transactions."
    );

  }

  return data;
}


export function getMyPurchases(currentUser) {

  return transactionRequest(
    "/transactions/purchases",
    currentUser
  );
}


export function getMySales(currentUser) {

  return transactionRequest(
    "/transactions/sales",
    currentUser
  );
}


export function getPaymentReceipt(
  currentUser,
  orderId
) {

  return transactionRequest(
    `/transactions/receipt/${encodeURIComponent(orderId)}`,
    currentUser
  );
}