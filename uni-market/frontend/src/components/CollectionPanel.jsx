import { useEffect, useState } from "react";
import { lockerApi } from "../lockerApi";
import { lockerEnabled } from "../lockerFeatures";
import LockerControls from "./LockerControls";

export default function CollectionPanel({ currentUser }) {
  const [allocation, setAllocation] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!lockerEnabled || !currentUser?.uid) return;

    let active = true;
    let timer;

    async function refresh() {
      try {
        const result = await lockerApi.allocation();

        if (active) {
          setAllocation(result.allocation);
          setError("");
        }
      } catch (err) {
        if (active) {
          setAllocation(null);
          setError(err.message);
        }
      } finally {
        if (active) {
          timer = setTimeout(refresh, 3000);
        }
      }
    }

    refresh();

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [currentUser?.uid]);

  if (!lockerEnabled) return null;

  if (error) {
    return <p className="locker-error">{error}</p>;
  }

  if (
    !allocation ||
    allocation.role !== "BUYER" ||
    !allocation.productId ||
    ![
      "PAID_AWAITING_COLLECTION",
      "COLLECTION_PENDING",
      "REVIEW_REQUIRED"
    ].includes(allocation.status)
  ) {
    return null;
  }

  return (
    <section className="management-report">
      <h2>Product Collection</h2>

      <LockerControls
        product={{
          id: allocation.productId,
          availabilityStatus: "SOLD"
        }}
        currentUser={currentUser}
        role="BUYER"
      />
    </section>
  );
}
