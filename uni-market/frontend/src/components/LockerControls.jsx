import PurchasePanel from "./PurchasePanel";
import LockerIssueReport from "./LockerIssueReport";
import { useEffect, useState, useRef } from "react";
import { lockerApi } from "../lockerApi";
import { hardwareMode, auth } from "../firebase";
import { lockerEnabled } from "../lockerFeatures";

export default function LockerControls(props) {
  if (!lockerEnabled || !props.currentUser?.emailVerified) {
    return null;
  }

  return (
    <LockerControlsContent
      key={`${props.currentUser.uid}:${props.product.id}:${props.role}`}
      {...props}
    />
  );
}

function LockerControlsContent({
  product,
  currentUser,
  role
}) {
  const [allocation, setAllocation] = useState(null);
  const [locker, setLocker] = useState(null);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [connectionError, setConnectionError] = useState("");
  const [message, setMessage] = useState("");
  const [checks, setChecks] = useState({});
  const actionBusy = useRef(false);
  const actionVersion = useRef(0);

  const productId = product.id;

  useEffect(() => {
    let active = true;
    let timer;

    async function poll() {
      const version = actionVersion.current;

      try {
        if (auth.currentUser?.uid !== currentUser.uid) {
          throw new Error("Authentication changed.");
        }

        if (!actionBusy.current) {
          const [status, result] = await Promise.all([
            lockerApi.status(),
            lockerApi.allocation()
          ]);

          if (
            active &&
            !actionBusy.current &&
            version === actionVersion.current
          ) {
            setLocker(status);
            setAllocation(result.allocation);
            setConnectionError("");
            setReady(true);
          }
        }
      } catch (err) {
        if (
          active &&
          !actionBusy.current &&
          version === actionVersion.current
        ) {
          setConnectionError(err.message);
          setReady(false);
        }
      } finally {
        if (active) {
          timer = setTimeout(poll, 3000);
        }
      }
    }

    poll();

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [currentUser.uid, productId]);

  const mine =
    allocation?.productId === productId &&
    allocation?.role === role;

  const status = mine ? allocation.status : null;
  const completed =
    mine && allocation.commandStatus === "COMPLETED";

  useEffect(() => {
    setChecks({});
  }, [status, completed]);

  async function run(action, successMessage) {
    if (actionBusy.current || !ready) return;

    if (auth.currentUser?.uid !== currentUser.uid) {
      setError("Please sign in again.");
      return;
    }

    actionBusy.current = true;
    actionVersion.current += 1;
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await action();
      setMessage(successMessage);
      setChecks({});

      const result = await lockerApi.allocation();
      setAllocation(result.allocation);
      setLocker(await lockerApi.status());
    } catch (err) {
      setError(err.message);
      setReady(false);
    } finally {
      actionBusy.current = false;
      setBusy(false);
    }
  }

  function check(name, label) {
    return (
      <label className="locker-check">
        <input
          type="checkbox"
          disabled={busy}
          checked={checks[name] === true}
          onChange={event => {
            const checked = event.target.checked;
            setChecks(previous => ({
              ...previous,
              [name]: checked
            }));
          }}
        />
        <span>{label}</span>
      </label>
    );
  }

  function button(label, action, disabled = false) {
    return (
      <button
        type="button"
        className="locker-action"
        disabled={busy || !ready || disabled}
        onClick={action}
      >
        {busy ? "Please wait..." : label}
      </button>
    );
  }

  const online = locker?.hardwareOnline === true;

  if (
    role === "SELLER" &&
    !mine &&
    (
      product.verificationStatus !== "APPROVED" ||
      product.availabilityStatus !== "AVAILABLE"
    )
  ) {
    return null;
  }

  return (
    <section className="locker-panel">
      <h3>Campus Locker</h3>

      <p className="locker-subtitle">
        LOCKER_01 · {({
          SIMULATION: "Simulation mode",
          PHYSICAL_TEST: "Physical test mode",
          PHYSICAL: "Physical mode",
          DISABLED: "Hardware disabled"
        })[locker?.mode] || "Checking mode..."}
      </p>

      <p>
        Gateway: {ready ? (
          online ? "Connected" : "Offline"
        ) : "Checking..."}
      </p>

      {status && (
        <p>
          Status: <strong>
            {status.replaceAll("_", " ")}
          </strong>
        </p>
      )}

      {mine && allocation.commandStatus && (
        <p>
          Command: {allocation.commandStatus}
        </p>
      )}

      {connectionError && (
        <p role="alert" className="locker-error">
          {connectionError}
        </p>
      )}

      {error && (
        <p role="alert" className="locker-error">
          {error}
        </p>
      )}

      {message && (
        <p role="status" className="locker-message">
          {message}
        </p>
      )}

      {role === "SELLER" && (
        <>
          {!mine && button(
            "Reserve Locker",
            () => run(
              () => lockerApi.reserve(productId),
              "Locker reserved."
            ),
            locker?.available !== true
          )}

          {status === "RESERVED_FOR_DEPOSIT" && (
            <>
              {check("present", "I am at the locker.")}

              {button(
                "Open Locker — Lock 1",
                () => run(
                  () => lockerApi.depositAccess(productId, true),
                  "Deposit command submitted."
                ),
                !online || !checks.present
              )}
            </>
          )}

          {status === "DEPOSIT_PENDING" && (
            completed ? (
              <>
                {check("itemDeposited", "Item deposited")}
                {check("ringSecured", "Security ring secured")}
                {check("lockerSecured", "Locker secured")}

                {button(
                  "Confirm Deposit",
                  () => run(
                    () => lockerApi.confirmDeposit(productId, checks),
                    "Deposit confirmation recorded."
                  ),
                  !checks.itemDeposited ||
                  !checks.ringSecured ||
                  !checks.lockerSecured
                )}
              </>
            ) : <p>Waiting for command completion...</p>
          )}

          {status === "OCCUPIED" && (
            <p className="locker-message">
              Deposit confirmed.
            </p>
          )}
        </>
      )}

      {role === "BUYER" && (
        <>
          {ready &&
            !mine &&
            locker?.status === "OCCUPIED" &&
            product.lockerId === "LOCKER_01" &&
            product.lockerStatus === "OCCUPIED" &&
            product.depositConfirmed === true &&
            product.verificationStatus === "APPROVED" &&
            product.availabilityStatus === "AVAILABLE" && (
            <>
              {check("present", "I am at the locker.")}

              {button(
                "Inspect Product — Lock 1",
                () => run(
                  () => lockerApi.inspectionAccess(productId, true),
                  "Inspection command submitted."
                ),
                !online ||
                !checks.present ||
                product.sellerId === currentUser.uid
              )}
            </>
          )}

          {status === "INSPECTION_PENDING" && (
            completed ? button(
              "Confirm Inspection",
              () => run(
                () => lockerApi.confirmInspection(
                  productId,
                  allocation.inspectionId
                ),
                "Inspection confirmed."
              ),
              !allocation.inspectionId
            ) : <p>Waiting for command completion...</p>
          )}

          {status === "INSPECTION_ACTIVE" && (
            <>
              <p className="locker-message">
                Inspection authorized.
              </p>

              {hardwareMode && (
                <p>Payment is disabled in emulator mode.</p>
              )}

              <LockerIssueReport
                disabled={busy || !ready || !allocation.inspectionId}
                onReport={(category, description) =>
                  run(
                    async () => {
                      await lockerApi.reportIssue(
                        productId,
                        allocation.inspectionId,
                        category,
                        description
                      );
                      window.alert(
                        "Issue reported. Administrator review required."
                      );
                    },
                    "Issue report submitted."
                  )
                }
              />

              {check("itemSecured", "Item secured")}
              {check("lockerSecured", "Locker secured")}

              {button(
                "Cancel Inspection",
                () => run(
                  () => lockerApi.cancelInspection(
                    productId,
                    allocation.inspectionId,
                    checks
                  ),
                  "Inspection cancelled."
                ),
                !checks.itemSecured ||
                !checks.lockerSecured ||
                !allocation.inspectionId
              )}
            </>
          )}

          {!hardwareMode &&
            allocation?.role === "BUYER" &&
            allocation?.productId === productId &&
            allocation?.inspectionId &&
            ["INSPECTION_ACTIVE", "PAYMENT_PENDING"].includes(status) && (
              <PurchasePanel
                product={product}
                currentUser={currentUser}
                inspectionId={allocation.inspectionId}
                requireInspection={true}
              />
            )}

          {status === "PAID_AWAITING_COLLECTION" && (
            <>
              {check("present", "I am at the locker.")}

              {button(
                "Unlock Product — Lock 2",
                () => run(
                  () => lockerApi.collectionAccess(productId, true),
                  "Collection command submitted."
                ),
                !online || !checks.present
              )}
            </>
          )}

          {status === "COLLECTION_PENDING" && (
            completed ? (
              <>
                {check("itemCollected", "Item collected")}
                {check("lockerSecured", "Locker secured")}

                {button(
                  "Confirm Collection",
                  () => run(
                    () => lockerApi.confirmCollection(productId, checks),
                    "Collection confirmation recorded."
                  ),
                  !checks.itemCollected ||
                  !checks.lockerSecured
                )}
              </>
            ) : <p>Waiting for command completion...</p>
          )}
        </>
      )}

      {status === "REVIEW_REQUIRED" && (
        <p className="locker-error">
          Administrator review required.
          Do not attempt another unlock.
        </p>
      )}
    </section>
  );
}
