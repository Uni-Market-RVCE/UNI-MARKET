
import {
  collection,
  getDocs,
  getDoc,
  query,
  where,
  doc
} from "firebase/firestore";

import { db, auth } from "./firebase";

// Products collection
const productsCollection = collection(db, "products");


// Get a student's anonymous profile
export async function getUserProfile(userId) {
  const userRef = doc(db, "users", userId);
  const userSnapshot = await getDoc(userRef);

  if (!userSnapshot.exists()) {
    return null;
  }

  return userSnapshot.data();
}


// Attach anonymous seller usernames
async function attachSellerUsernames(snapshot) {
  const products = await Promise.all(
    snapshot.docs.map(async (document) => {
      const product = {
        ...document.data(),
        id: document.id
      };

      let sellerUsername = "RVCE Student";

      if (product.sellerId) {
        try {
          const profile = await getUserProfile(
            product.sellerId
          );

          if (profile?.username) {
            sellerUsername = profile.username;
          }
        } catch (error) {
          console.error(
            "Seller username loading error:",
            error
          );
        }
      }

      return {
        ...product,
        sellerUsername
      };
    })
  );

  // Sort newest products first
  return products.sort((a, b) => {
    const first = a.createdAt?.toMillis?.() || 0;
    const second = b.createdAt?.toMillis?.() || 0;

    return second - first;
  });
}


// Get approved and available marketplace products
export async function getProducts() {
  const productsQuery = query(
    productsCollection,
    where("verificationStatus", "==", "APPROVED"),
    where("availabilityStatus", "==", "AVAILABLE")
  );

  const snapshot = await getDocs(productsQuery);

  return await attachSellerUsernames(snapshot);
}


// Get the current student's own listings
export async function getMyProducts() {
  const currentUser = auth.currentUser;

  if (!currentUser) {
    throw new Error("Please log in first.");
  }

  const productsQuery = query(
    productsCollection,
    where("sellerId", "==", currentUser.uid)
  );

  const snapshot = await getDocs(productsQuery);

  return await attachSellerUsernames(snapshot);
}


// Get products awaiting manual verification
// Administrator only
export async function getPendingProducts() {
  const currentUser = auth.currentUser;

  if (!currentUser) {
    throw new Error("Please log in first.");
  }

  const tokenResult = await currentUser.getIdTokenResult();

  if (tokenResult.claims.admin !== true) {
    throw new Error("Administrator access required.");
  }

  const productsQuery = query(
    productsCollection,
    where("verificationStatus", "==", "PENDING_REVIEW")
  );

  const snapshot = await getDocs(productsQuery);

  return await attachSellerUsernames(snapshot);
}


// Prevent direct frontend product creation
export async function addProduct() {
  throw new Error(
    "Product submissions must go through the secure backend."
  );
}


// Prevent direct frontend product deletion
export async function deleteProduct() {
  throw new Error(
    "Product deletion must go through the secure backend."
  );
}
