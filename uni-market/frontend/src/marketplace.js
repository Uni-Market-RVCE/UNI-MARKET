
import {
  collection,
  doc,
  query,
  where,
  onSnapshot,
  getDoc,
  runTransaction,
  serverTimestamp
} from "firebase/firestore";

import { db, auth } from "./firebase";


// ==========================================
// LIVE MARKETPLACE
// ==========================================

export function subscribeToMarketplace(
  onUpdate,
  onError
) {

  const productsQuery = query(

    collection(db, "products"),

    where(
      "verificationStatus",
      "==",
      "APPROVED"
    ),

    where(
      "availabilityStatus",
      "in",
      [
        "AVAILABLE",
        "PAYMENT_PENDING",
        "SOLD"
      ]
    )

  );

  const sellerCache = new Map();

  let active = true;
  let version = 0;

  const unsubscribe = onSnapshot(

    productsQuery,

    async (snapshot) => {

      const currentVersion = ++version;

      try {

        const products = await Promise.all(

          snapshot.docs.map(async (productDoc) => {

            const product = productDoc.data();

            let sellerUsername = "RVCE Student";

            if (product.sellerId) {

              try {

                if (!sellerCache.has(product.sellerId)) {

                  sellerCache.set(
                    product.sellerId,

                    getDoc(
                      doc(
                        db,
                        "users",
                        product.sellerId
                      )
                    ).then((profile) => {

                      return profile.exists()

                        ? profile.data().username
                          || "RVCE Student"

                        : "RVCE Student";

                    }).catch((error) => {

                      sellerCache.delete(product.sellerId);

                      throw error;

                    })
                  );

                }

                sellerUsername = await sellerCache.get(
                  product.sellerId
                );

              } catch {

                sellerUsername = "RVCE Student";

              }

            }

            return {
              ...product,
              id: productDoc.id,
              sellerUsername,
              seller: sellerUsername
            };

          })

        );

        products.sort((a, b) => {

          const first =
            a.createdAt?.toMillis?.() || 0;

          const second =
            b.createdAt?.toMillis?.() || 0;

          return second - first;

        });

        if (
          active &&
          currentVersion === version
        ) {

          onUpdate(products);

        }

      } catch (error) {

        if (
          active &&
          currentVersion === version
        ) {

          onError?.(error);

        }

      }

    },

    (error) => {

      if (active) {

        onError?.(error);

      }

    }

  );

  return () => {

    active = false;

    unsubscribe();

  };

}


// ==========================================
// PERSISTENT FAVOURITES
// ==========================================

export function subscribeToFavorites(
  userId,
  onUpdate,
  onError
) {

  if (
    !auth.currentUser ||
    auth.currentUser.uid !== userId
  ) {

    throw new Error("Authentication required.");

  }

  return onSnapshot(

    collection(
      db,
      "favorites",
      userId,
      "items"
    ),

    (snapshot) => {

      const favoriteIds = snapshot.docs.map(
        (favoriteDoc) => favoriteDoc.id
      );

      onUpdate(favoriteIds);

    },

    onError

  );

}


// ==========================================
// ADD OR REMOVE FAVOURITE
// ==========================================

export async function toggleProductFavorite(
  productId
) {

  const user = auth.currentUser;

  if (!user || !user.emailVerified) {

    throw new Error(
      "Please log in with your verified RVCE account."
    );

  }

  const favoriteRef = doc(
    db,
    "favorites",
    user.uid,
    "items",
    String(productId)
  );

  return runTransaction(
    db,

    async (transaction) => {

      const snapshot = await transaction.get(
        favoriteRef
      );

      if (snapshot.exists()) {

        transaction.delete(favoriteRef);

        return false;

      }

      transaction.set(
        favoriteRef,

        {
          productId: String(productId),
          createdAt: serverTimestamp()
        }

      );

      return true;

    }

  );

}
